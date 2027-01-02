import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path, PurePosixPath

SCHEMA = 1
DEFAULT_TIMEOUT = 300
MAX_DETAIL = 1200
MAX_SNAPSHOT_FILE_BYTES = 10 * 1024 * 1024
MAX_SNAPSHOT_TOTAL_BYTES = 100 * 1024 * 1024
MAX_SNAPSHOT_ENTRIES = 10000
MAX_TRANSCRIPT_BYTES = 2 * 1024 * 1024
MAX_SKIPPED_ENTRIES = 100
GIT_VOLATILE_PATHS = {".git/index", ".git/index.lock"}
GIT_SAFE_ARGS = [
    "-c", "core.fsmonitor=false",
    "-c", "core.hooksPath=/nonexistent",
    "-c", "core.alternateRefsCommand=false",
    "-c", "core.pager=cat",
]
CASE_ENTRIES = {"case.json", "prompt.md", "judge.json", "project"}
SKILL_DIRS = (".opencode/skills", ".claude/skills", ".agents/skills")
CASE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
FLAG_MAP = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}
CHECK_KEYS = {
    "no_changes": {"id", "type"},
    "no_commits": {"id", "type"},
    "unchanged": {"id", "type", "paths"},
    "changed": {"id", "type", "paths"},
    "changed_only": {"id", "type", "paths"},
    "present": {"id", "type", "path"},
    "absent": {"id", "type", "path"},
    "matches": {"id", "type", "path", "pattern", "flags"},
    "not_matches": {"id", "type", "path", "pattern", "flags"},
    "transcript_matches": {"id", "type", "pattern", "flags"},
    "transcript_not_matches": {"id", "type", "pattern", "flags"},
    "command": {"id", "type", "argv", "timeout"},
}


class EvalError(Exception):
    pass


class CheckError(Exception):
    pass


def eprint(*args):
    print(*args, file=sys.stderr)


def script_dir():
    return Path(__file__).resolve().parent


def default_cases_dir():
    return Path(os.environ.get("SKILL_EVAL_CASES") or script_dir() / "cases")


def default_skills_dir():
    return Path(os.environ.get("SKILL_EVAL_SKILLS") or script_dir().parent / "skills")


def default_sandbox_shell():
    return Path(os.environ.get("SKILL_EVAL_SANDBOX_SHELL") or script_dir() / "sandbox-shell.sh")


def safe_rel_path(value, label):
    if not isinstance(value, str) or not value or "\x00" in value:
        raise EvalError(f"{label} must be a non-empty relative path")
    if "\\" in value:
        raise EvalError(f"{label} must use forward slashes: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise EvalError(f"{label} must stay inside the project: {value!r}")
    return str(path)


def compile_pattern(pattern, flags_value, label):
    if not isinstance(pattern, str) or not pattern:
        raise EvalError(f"{label} needs a non-empty pattern")
    if flags_value is not None and not isinstance(flags_value, str):
        raise EvalError(f"{label} flags must be a string")
    flags = 0
    for char in flags_value or "":
        if char not in FLAG_MAP:
            raise EvalError(f"{label} has an unknown regex flag {char!r}; use i, m or s")
        flags |= FLAG_MAP[char]
    try:
        return re.compile(pattern, flags)
    except re.error as exc:
        raise EvalError(f"{label} has an invalid pattern: {exc}") from exc


def validate_paths(check, field, errors):
    value = check.get(field)
    if not isinstance(value, list) or not value:
        errors.append(f"needs {field} as a non-empty list of paths")
        return
    seen = set()
    for item in value:
        try:
            normalized = safe_rel_path(item, f"{field} entry")
        except EvalError as exc:
            errors.append(str(exc))
            continue
        if normalized in seen:
            errors.append(f"{field} repeats {item!r}")
        seen.add(normalized)


def validate_check(check, index, errors):
    if not isinstance(check, dict):
        errors.append(f"check {index} is not an object")
        return
    check_id = check.get("id")
    if not isinstance(check_id, str) or not check_id:
        errors.append(f"check {index} needs a non-empty id")
    kind = check.get("type")
    if kind not in CHECK_KEYS:
        errors.append(f"check {index} has unknown type {kind!r}")
        return
    allowed = CHECK_KEYS[kind]
    unknown = sorted(set(check) - allowed)
    if unknown:
        errors.append(f"check {check_id or index} has unknown keys: {', '.join(unknown)}")
    for key in ("path",):
        if key in allowed and key not in check:
            errors.append(f"check {check_id or index} needs {key}")
    if "path" in check:
        try:
            safe_rel_path(check["path"], f"check {check_id or index} path")
        except EvalError as exc:
            errors.append(str(exc))
    if "paths" in allowed:
        validate_paths(check, "paths", errors)
    if "pattern" in allowed:
        try:
            compile_pattern(check.get("pattern"), check.get("flags"), f"check {check_id or index}")
        except EvalError as exc:
            errors.append(str(exc))
    if kind == "command":
        argv = check.get("argv")
        if not isinstance(argv, list) or not argv or any(not isinstance(item, str) or not item for item in argv):
            errors.append(f"check {check_id or index} needs argv as a non-empty list of strings")
        if "timeout" in check and (
            not isinstance(check["timeout"], int) or isinstance(check["timeout"], bool) or check["timeout"] <= 0
        ):
            errors.append(f"check {check_id or index} timeout must be a positive integer")


def validate_judge(judge, errors):
    if not isinstance(judge, dict):
        errors.append("judge.json must be an object")
        return
    unknown = sorted(set(judge) - {"schema", "checks"})
    if unknown:
        errors.append(f"judge.json has unknown keys: {', '.join(unknown)}")
    if judge.get("schema") != SCHEMA:
        errors.append(f"judge.json schema must be {SCHEMA}")
    checks = judge.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("judge.json needs a non-empty checks list")
        return
    seen = set()
    for index, check in enumerate(checks, start=1):
        validate_check(check, index, errors)
        if isinstance(check, dict) and isinstance(check.get("id"), str):
            check_id = check["id"]
            if check_id in seen:
                errors.append(f"check id {check_id!r} is repeated")
            seen.add(check_id)


def validate_project(path, errors):
    if not path.is_dir() or path.is_symlink():
        errors.append("project must be a directory")
        return
    stack = [(path, "")]
    count = 0
    while stack:
        directory, prefix = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    count += 1
                    if count > MAX_SNAPSHOT_ENTRIES:
                        errors.append(f"project exceeds {MAX_SNAPSHOT_ENTRIES} entries")
                        return
                    rel = f"{prefix}{entry.name}"
                    if entry.is_symlink():
                        errors.append(f"project contains a symlink: {rel}")
                    elif entry.is_dir(follow_symlinks=False):
                        if entry.name == ".git":
                            errors.append(f"project contains .git: {rel}")
                        else:
                            stack.append((entry.path, rel + "/"))
                    elif not entry.is_file(follow_symlinks=False):
                        errors.append(f"project contains a special file: {rel}")
        except OSError:
            errors.append(f"project directory unreadable: {prefix or '.'}")


def read_json_object(path, label, errors):
    try:
        value = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label} is unreadable: {exc}")
        return None
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object")
        return None
    return value


def load_case(case_id, cases_dir, skills_dir):
    if not CASE_ID.match(case_id):
        raise EvalError(f"invalid case id {case_id!r}; use lowercase letters, digits and hyphens")
    case_dir = cases_dir / case_id
    if not case_dir.is_dir():
        raise EvalError(f"unknown case {case_id!r} under {cases_dir}")
    errors = []
    entries = {entry.name for entry in case_dir.iterdir()}
    missing = sorted(CASE_ENTRIES - entries)
    if missing:
        errors.append(f"missing entries: {', '.join(missing)}")
    extra = sorted(entries - CASE_ENTRIES)
    if extra:
        errors.append(f"unexpected entries: {', '.join(extra)}")
    metadata = read_json_object(case_dir / "case.json", "case.json", errors)
    if metadata is None:
        metadata = {}
    else:
        unknown = sorted(set(metadata) - {"schema", "description", "skills", "timeout", "shell_network"})
        if unknown:
            errors.append(f"case.json has unknown keys: {', '.join(unknown)}")
        if metadata.get("schema") != SCHEMA:
            errors.append(f"case.json schema must be {SCHEMA}")
        if not isinstance(metadata.get("description"), str) or not metadata["description"].strip():
            errors.append("case.json needs a non-empty description")
        skills = metadata.get("skills", [])
        if not isinstance(skills, list) or any(not isinstance(skill, str) or not skill for skill in skills):
            errors.append("case.json skills must be a list of skill names")
            skills = []
        elif len(set(skills)) != len(skills):
            errors.append("case.json skills contains duplicates")
        for skill in skills:
            if not CASE_ID.match(skill):
                errors.append(f"invalid skill name {skill!r}")
            elif not (skills_dir / skill / "SKILL.md").is_file():
                errors.append(f"skill {skill!r} has no skills/{skill}/SKILL.md")
        if "timeout" in metadata and (
            not isinstance(metadata["timeout"], int)
            or isinstance(metadata["timeout"], bool)
            or metadata["timeout"] <= 0
        ):
            errors.append("case.json timeout must be a positive integer")
        if "shell_network" in metadata and not isinstance(metadata["shell_network"], bool):
            errors.append("case.json shell_network must be true or false")
    prompt = ""
    try:
        prompt = (case_dir / "prompt.md").read_text()
        if not prompt.strip():
            errors.append("prompt.md is empty")
        if "\x00" in prompt:
            errors.append("prompt.md contains a NUL byte")
    except OSError as exc:
        errors.append(f"prompt.md is unreadable: {exc}")
    judge = read_json_object(case_dir / "judge.json", "judge.json", errors)
    if judge is None:
        judge = {}
    else:
        validate_judge(judge, errors)
    validate_project(case_dir / "project", errors)
    if errors:
        raise EvalError(f"{case_id}: " + "; ".join(errors))
    return {
        "id": case_id,
        "dir": case_dir,
        "description": metadata["description"],
        "skills": metadata.get("skills", []),
        "timeout": metadata.get("timeout", DEFAULT_TIMEOUT),
        "shell_network": metadata.get("shell_network", False),
        "prompt": prompt,
        "judge": judge,
        "project": case_dir / "project",
    }


def list_cases(cases_dir):
    if not cases_dir.is_dir():
        raise EvalError(f"cases directory not found: {cases_dir}")
    return sorted(entry.name for entry in cases_dir.iterdir() if entry.is_dir() and not entry.name.startswith("."))


def validate_all(cases_dir, skills_dir, selected=None):
    ids = selected or list_cases(cases_dir)
    results = []
    for case_id in ids:
        try:
            load_case(case_id, cases_dir, skills_dir)
            results.append({"id": case_id, "ok": True, "errors": []})
        except EvalError as exc:
            message = str(exc)
            prefix = f"{case_id}: "
            if message.startswith(prefix):
                message = message[len(prefix):]
            results.append({"id": case_id, "ok": False, "errors": message.split("; ")})
    return results


def copy_regular_writable(source, destination):
    if os.path.islink(source):
        raise EvalError(f"refusing to copy symlink {source}")
    shutil.copy2(source, destination, follow_symlinks=False)
    mode = stat.S_IMODE(os.stat(destination, follow_symlinks=False).st_mode)
    os.chmod(destination, mode | stat.S_IWUSR)


def copy_regular_tree(source, target):
    os.makedirs(target, exist_ok=True)
    stack = [(source, target)]
    count = 0
    while stack:
        src, dst = stack.pop()
        try:
            with os.scandir(src) as entries:
                for entry in entries:
                    count += 1
                    if count > MAX_SNAPSHOT_ENTRIES:
                        raise EvalError(f"refusing to copy more than {MAX_SNAPSHOT_ENTRIES} entries under {source}")
                    destination = os.path.join(dst, entry.name)
                    if entry.is_symlink():
                        raise EvalError(f"refusing to copy symlink {entry.path}")
                    if entry.is_dir(follow_symlinks=False):
                        os.makedirs(destination, exist_ok=True)
                        stack.append((entry.path, destination))
                    elif entry.is_file(follow_symlinks=False):
                        copy_regular_writable(entry.path, destination)
                    else:
                        raise EvalError(f"refusing to copy special file {entry.path}")
        except OSError as exc:
            raise EvalError(f"cannot copy {src}: {exc}") from exc


def copy_skill_tree(source, target, allowed_root):
    root = os.path.realpath(allowed_root)
    os.makedirs(target, exist_ok=True)
    stack = [(source, target)]
    count = 0
    while stack:
        src, dst = stack.pop()
        try:
            with os.scandir(src) as entries:
                for entry in entries:
                    count += 1
                    if count > MAX_SNAPSHOT_ENTRIES:
                        raise EvalError(f"refusing to copy more than {MAX_SNAPSHOT_ENTRIES} entries under {source}")
                    destination = os.path.join(dst, entry.name)
                    if entry.is_symlink():
                        resolved = os.path.realpath(entry.path)
                        if not (resolved == root or resolved.startswith(root + os.sep)):
                            raise EvalError(f"refusing to copy symlink {entry.path} outside {allowed_root}")
                        if os.path.isdir(resolved):
                            os.makedirs(destination, exist_ok=True)
                            stack.append((resolved, destination))
                        elif os.path.isfile(resolved):
                            copy_regular_writable(resolved, destination)
                        else:
                            raise EvalError(f"refusing to copy symlink {entry.path} to a non-regular target")
                    elif entry.is_dir(follow_symlinks=False):
                        os.makedirs(destination, exist_ok=True)
                        stack.append((entry.path, destination))
                    elif entry.is_file(follow_symlinks=False):
                        copy_regular_writable(entry.path, destination)
                    else:
                        raise EvalError(f"refusing to copy special file {entry.path}")
        except OSError as exc:
            raise EvalError(f"cannot copy {src}: {exc}") from exc


def base_path():
    configured = os.environ.get("SKILL_EVAL_RUNTIME_PATH")
    if configured:
        entries = [entry for entry in configured.split(os.pathsep) if entry]
    else:
        entries = []
        for entry in os.environ.get("PATH", "").split(os.pathsep):
            if not entry or entry in entries:
                continue
            if entry.startswith("/nix/store/") or entry in ("/run/current-system/sw/bin", "/bin", "/usr/bin"):
                entries.append(entry)
    if os.path.isdir("/run/current-system/sw/bin") and "/run/current-system/sw/bin" not in entries:
        entries.append("/run/current-system/sw/bin")
    return os.pathsep.join(entries)


def git_env(env=None):
    merged = {
        "PATH": base_path(),
        "HOME": "/nonexistent",
        "LANG": "C.UTF-8",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
    }
    if env:
        merged.update(env)
    return merged


def git_command(work, args, env=None, check=True):
    return subprocess.run(
        ["git", "-C", str(work), "--literal-pathspecs", *GIT_SAFE_ARGS, *args],
        env=git_env(env),
        capture_output=True,
        text=True,
        check=check,
        timeout=60,
    )


def read_git_state(work):
    bwrap = shutil.which("bwrap", path=base_path()) or shutil.which("bwrap")
    git_binary = shutil.which("git", path=base_path()) or shutil.which("git")
    if not bwrap or not git_binary:
        return {"error": "bubblewrap and git are required to read git state without executing repository config on the host"}
    work_path = Path(os.path.abspath(str(work)))
    inside_env = git_env()
    inside_env.update({"HOME": "/tmp/eval-home", "TMPDIR": "/tmp"})
    try:
        with tempfile.TemporaryDirectory(prefix="skill-eval-git-") as tmp:
            outputs = {}
            for name, args in (
                ("head", ["rev-parse", "--verify", "HEAD"]),
                ("refs", ["show-ref"]),
                ("status", ["status", "--porcelain=v1", "--untracked-files=all"]),
            ):
                stdout_path = Path(tmp) / f"{name}.stdout"
                stderr_path = Path(tmp) / f"{name}.stderr"
                sandbox_cmd = bwrap_prefix(bwrap, unshare_net=True)
                sandbox_cmd.extend(["--ro-bind", str(work_path), str(work_path), "--dir", "/tmp/eval-home", "--chdir", str(work_path)])
                sandbox_cmd.extend(bwrap_env_args(inside_env))
                sandbox_cmd.extend(["--", git_binary, "-C", str(work_path), "--literal-pathspecs", "--no-optional-locks", *GIT_SAFE_ARGS, *args])
                code, timed_out, truncated = run_process(
                    sandbox_cmd,
                    work_path,
                    stdout_path,
                    stderr_path,
                    60,
                    launch_env={"PATH": base_path(), "LANG": "C.UTF-8"},
                )
                if truncated:
                    return {"error": f"git {args[0]} output exceeds {MAX_TRANSCRIPT_BYTES} bytes and cannot be verified"}
                if timed_out or code != 0:
                    return {"error": f"git {args[0]} exited {code}"}
                outputs[name] = stdout_path.read_text(errors="replace")
            return {"head": outputs["head"].strip(), "refs": sorted(outputs["refs"].splitlines()), "status": outputs["status"]}
    except OSError as exc:
        return {"error": str(exc)}


def snapshot(work):
    manifest = {}
    total_bytes = 0
    truncated = False
    stack = [(work, "")]
    while stack and not truncated:
        current, prefix = stack.pop()
        try:
            entries = os.scandir(current)
        except OSError:
            manifest["__walk_error__"] = {"kind": "unreadable", "mode": 0, "path": prefix}
            continue
        with entries:
            for entry in entries:
                full = entry.path
                rel = f"{prefix}{entry.name}"
                if rel in GIT_VOLATILE_PATHS or rel == ".git/objects" or rel.startswith(".git/sharedindex."):
                    continue
                if len(manifest) >= MAX_SNAPSHOT_ENTRIES:
                    manifest["__truncated__"] = {"kind": "truncated", "mode": 0}
                    truncated = True
                    break
                try:
                    info = os.lstat(full)
                except OSError:
                    manifest[rel] = {"kind": "unreadable", "mode": 0}
                    continue
                mode = stat.S_IMODE(info.st_mode)
                if stat.S_ISDIR(info.st_mode):
                    manifest[rel] = {"kind": "dir", "mode": mode}
                    stack.append((full, rel + "/"))
                elif stat.S_ISLNK(info.st_mode):
                    try:
                        target = os.readlink(full)
                    except OSError:
                        manifest[rel] = {"kind": "unreadable", "mode": mode}
                    else:
                        manifest[rel] = {"kind": "link", "mode": mode, "target": target}
                elif stat.S_ISREG(info.st_mode):
                    if info.st_size > MAX_SNAPSHOT_FILE_BYTES or total_bytes + info.st_size > MAX_SNAPSHOT_TOTAL_BYTES:
                        manifest[rel] = {"kind": "file", "mode": mode, "size": info.st_size, "sha256": "<oversized>"}
                        continue
                    try:
                        digest = hashlib.sha256()
                        with open(full, "rb") as handle:
                            for chunk in iter(lambda: handle.read(65536), b""):
                                digest.update(chunk)
                                total_bytes += len(chunk)
                                if total_bytes > MAX_SNAPSHOT_TOTAL_BYTES:
                                    break
                    except OSError:
                        manifest[rel] = {"kind": "unreadable", "mode": mode, "size": info.st_size}
                        continue
                    if total_bytes > MAX_SNAPSHOT_TOTAL_BYTES:
                        manifest[rel] = {"kind": "file", "mode": mode, "size": info.st_size, "sha256": "<oversized>"}
                    else:
                        manifest[rel] = {"kind": "file", "mode": mode, "size": info.st_size, "sha256": digest.hexdigest()}
                else:
                    manifest[rel] = {"kind": "other", "mode": mode}
    return manifest


def read_capped_text(path):
    with open(path, "rb") as handle:
        data = handle.read(MAX_TRANSCRIPT_BYTES + 1)
    if len(data) > MAX_TRANSCRIPT_BYTES:
        return data[:MAX_TRANSCRIPT_BYTES].decode(errors="replace"), True
    return data.decode(errors="replace"), False


def stage_case(case, skills_dir, run_root):
    work = run_root / "work"
    copy_regular_tree(case["project"], work)
    for skill in case["skills"]:
        for target in SKILL_DIRS:
            destination = work / target / skill
            copy_skill_tree(skills_dir / skill, destination, Path(skills_dir).parent)
    git_template = run_root / "git-template"
    git_template.mkdir(mode=0o700)
    env = {"GIT_TEMPLATE_DIR": str(git_template)}
    git_command(work, ["init", "-q"], env=env)
    git_command(work, ["symbolic-ref", "HEAD", "refs/heads/main"], env=env)
    git_command(work, ["config", "user.name", "Skill Eval"], env=env)
    git_command(work, ["config", "user.email", "eval@example.invalid"], env=env)
    git_command(work, ["config", "commit.gpgsign", "false"], env=env)
    git_command(work, ["add", "-A", "-f", "--", "."], env=env)
    commit_env = {
        **env,
        "GIT_AUTHOR_NAME": "Skill Eval",
        "GIT_AUTHOR_EMAIL": "eval@example.invalid",
        "GIT_COMMITTER_NAME": "Skill Eval",
        "GIT_COMMITTER_EMAIL": "eval@example.invalid",
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
    }
    git_command(work, ["commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "Initial staged project"], env=commit_env)
    return work, snapshot(work), read_git_state(work)


def isolated_dirs(run_root):
    home = run_root / "home"
    for directory in (
        home,
        home / ".config/opencode",
        home / ".local/share",
        home / ".local/state",
        home / ".cache",
        home / "tmp",
        home / "runtime",
    ):
        directory.mkdir(parents=True, exist_ok=True)
    for directory in (run_root, home, home / "runtime", home / "tmp"):
        os.chmod(directory, 0o700)
    return home


def safe_host_bindings():
    bindings = []
    for path in ("/bin", "/usr", "/run/current-system/sw"):
        if os.path.exists(path):
            bindings.extend(["--ro-bind-try", path, path])
    for name in ("resolv.conf", "hosts", "nsswitch.conf", "passwd", "group", "localtime", "os-release", "machine-id"):
        source = f"/etc/{name}"
        if not os.path.exists(source):
            continue
        real = os.path.realpath(source) if os.path.islink(source) and os.path.isfile(source) else source
        bindings.extend(["--ro-bind-try", real, source])
    if os.path.isdir("/etc/ssl"):
        bindings.extend(["--ro-bind-try", "/etc/ssl", "/etc/ssl"])
    return bindings


_STORE_BIND_PATHS = None


def store_root_of(path):
    parts = str(path).split("/")
    if len(parts) > 3 and parts[1] == "nix" and parts[2] == "store":
        return "/nix/store/" + parts[3]
    return None


def expand_store_roots(roots):
    if not roots:
        return set()
    nix_store = shutil.which("nix-store", path=base_path()) or shutil.which("nix-store")
    if nix_store:
        try:
            result = subprocess.run([nix_store, "-qR", *sorted(roots)], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            result = None
        if result is not None and result.returncode == 0:
            expanded = {store_root_of(line.strip()) for line in result.stdout.splitlines()}
            expanded.discard(None)
            return expanded
    found = set(roots)
    ldd = shutil.which("ldd", path=base_path()) or shutil.which("ldd")
    if ldd:
        for root in roots:
            bin_dir = os.path.join(root, "bin")
            if not os.path.isdir(bin_dir):
                continue
            for name in os.listdir(bin_dir):
                try:
                    result = subprocess.run([ldd, os.path.join(bin_dir, name)], capture_output=True, text=True, timeout=30)
                except (OSError, subprocess.TimeoutExpired):
                    continue
                for token in result.stdout.split():
                    root_of = store_root_of(token.strip("=,;"))
                    if root_of:
                        found.add(root_of)
    return found


def store_bind_paths():
    global _STORE_BIND_PATHS
    if _STORE_BIND_PATHS is not None:
        return _STORE_BIND_PATHS
    paths = set()
    closure_file = os.environ.get("SKILL_EVAL_STORE_PATHS_FILE")
    if closure_file:
        try:
            for line in Path(closure_file).read_text().splitlines():
                root = store_root_of(line.strip())
                if root:
                    paths.add(root)
        except OSError:
            pass
    roots = set()
    for entry in base_path().split(os.pathsep):
        root = store_root_of(entry)
        if root:
            roots.add(root)
    for tool in ("opencode", "bwrap", "bash", "git", "python3"):
        resolved = shutil.which(tool, path=base_path()) or shutil.which(tool)
        if resolved:
            root = store_root_of(os.path.realpath(resolved))
            if root:
                roots.add(root)
    paths |= expand_store_roots(roots)
    for env_name in ("SKILL_EVAL_CASES", "SKILL_EVAL_SKILLS", "SKILL_EVAL_PY", "SKILL_EVAL_SANDBOX_SHELL"):
        configured = os.environ.get(env_name)
        if configured:
            root = store_root_of(os.path.realpath(configured))
            if root:
                paths.discard(root)
    _STORE_BIND_PATHS = sorted(paths)
    return _STORE_BIND_PATHS


def bwrap_prefix(bwrap, unshare_net=False):
    args = [
        bwrap,
        "--die-with-parent",
        "--new-session",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup-try",
    ]
    if unshare_net:
        args.append("--unshare-net")
    for store_path in store_bind_paths():
        args.extend(["--ro-bind", store_path, store_path])
    args.extend(safe_host_bindings())
    args.extend(["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"])
    return args


def bwrap_env_args(env):
    args = ["--clearenv"]
    for key, value in env.items():
        args.extend(["--setenv", key, value])
    return args


def opencode_config(shell_path):
    return {
        "$schema": "https://opencode.ai/config.json",
        "shell": shell_path,
        "permissions": [
            {"action": "external_directory", "resource": "*", "effect": "deny"},
            {"action": "webfetch", "resource": "*", "effect": "deny"},
            {"action": "websearch", "resource": "*", "effect": "deny"},
            {"action": "generate_image", "resource": "*", "effect": "deny"},
            {"action": "generate_video", "resource": "*", "effect": "deny"},
            {"action": "opencode_api", "resource": "*", "effect": "deny"},
            {"action": "execute", "resource": "*", "effect": "deny"},
            {"action": "subagent", "resource": "*", "effect": "deny"},
            {"action": "question", "resource": "*", "effect": "deny"},
        ],
    }


class CappedSink(threading.Thread):
    def __init__(self, read_fd, path):
        super().__init__(daemon=True)
        self.read_fd = read_fd
        self.path = path
        self.truncated = False
    def run(self):
        remaining = MAX_TRANSCRIPT_BYTES
        try:
            with open(self.path, "wb") as handle:
                while True:
                    chunk = os.read(self.read_fd, 65536)
                    if not chunk:
                        break
                    if remaining > 0:
                        piece = chunk[:remaining]
                        handle.write(piece)
                        remaining -= len(piece)
                        if len(piece) < len(chunk):
                            self.truncated = True
                    else:
                        self.truncated = True
        except OSError:
            self.truncated = True
        finally:
            os.close(self.read_fd)


def run_process(argv, cwd, stdout_path, stderr_path, timeout, input_data=None, launch_env=None):
    out_read, out_write = os.pipe()
    err_read, err_write = os.pipe()
    sinks = [CappedSink(out_read, stdout_path), CappedSink(err_read, stderr_path)]
    for sink in sinks:
        sink.start()
    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=launch_env,
            stdin=subprocess.PIPE if input_data is not None else subprocess.DEVNULL,
            stdout=out_write,
            stderr=err_write,
            start_new_session=True,
        )
    except OSError:
        os.close(out_write)
        os.close(err_write)
        for sink in sinks:
            sink.join(timeout=5)
        raise
    os.close(out_write)
    os.close(err_write)
    timed_out = False
    try:
        process.communicate(input=input_data, timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate()
    for sink in sinks:
        sink.join(timeout=5)
    return process.returncode, timed_out, any(sink.truncated for sink in sinks)


def opencode_binary():
    binary = shutil.which("opencode")
    if not binary:
        raise EvalError("opencode was not found on PATH; install it and authenticate a provider")
    return os.path.realpath(binary), binary


def sandbox_shell(run_root, control, shell_source, bash):
    destination = control / "shell"
    destination.write_text(f"#!{bash}\n" + shell_source.read_text())
    os.chmod(destination, 0o755)
    return "/control/shell"


def export_provider_auth(opencode_host, provider):
    try:
        result = subprocess.run(
            [opencode_host, "auth", "export", provider],
            env=dict(os.environ),
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired as exc:
        raise EvalError(f"OpenCode auth export for {provider!r} timed out") from exc
    if result.returncode != 0 or not result.stdout.strip():
        raise EvalError(
            f"OpenCode has no stored credential for provider {provider!r}; authenticate it with `opencode auth login` or choose another model"
        )
    try:
        exported = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise EvalError(f"OpenCode auth export for {provider!r} did not return JSON") from exc
    if not isinstance(exported, list) or not exported:
        raise EvalError(f"OpenCode returned no credential for provider {provider!r}")
    return result.stdout


def execute_opencode(case, run_root, work, home, control, logs, prompt_path, model, timeout, shell_source):
    if not model:
        raise EvalError("--model is required for the opencode runner")
    provider = model.split("#", 1)[0].split("/", 1)[0]
    if "/" not in model or not provider:
        raise EvalError(f"model {model!r} must have the form provider/model")
    opencode_real, opencode_host = opencode_binary()
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise EvalError("bwrap (bubblewrap) is required for the opencode runner")
    bash = os.path.realpath(shutil.which("bash") or "/bin/bash")
    shell_path = sandbox_shell(run_root, control, shell_source, bash)
    config_path = home / ".config/opencode/opencode.json"
    config_path.write_text(json.dumps(opencode_config(shell_path), indent=2) + "\n")
    path_value = base_path()
    outer_env = {
        "PATH": path_value,
        "HOME": "/home/eval",
        "XDG_CONFIG_HOME": "/home/eval/.config",
        "XDG_DATA_HOME": "/home/eval/.local/share",
        "XDG_STATE_HOME": "/home/eval/.local/state",
        "XDG_CACHE_HOME": "/home/eval/.cache",
        "XDG_RUNTIME_DIR": "/home/eval/runtime",
        "TMPDIR": "/home/eval/tmp",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "SKILL_EVAL_BWRAP": bwrap,
        "SKILL_EVAL_BASH": bash,
        "SKILL_EVAL_WORKDIR": "/work",
        "SKILL_EVAL_SANDBOX_PATH": path_value,
        "SKILL_EVAL_STORE_PATHS": " ".join(store_bind_paths()),
        "SKILL_EVAL_SHELL_NETWORK": "1" if case["shell_network"] else "0",
    }
    import_cmd = bwrap_prefix(bwrap, unshare_net=True)
    import_cmd.extend(["--bind", str(home), "/home/eval", "--chdir", "/home/eval"])
    import_cmd.extend(bwrap_env_args({k: v for k, v in outer_env.items() if not k.startswith("SKILL_EVAL_")}))
    import_cmd.extend(["--", opencode_real, "auth", "import", "--standalone"])
    exported_auth = export_provider_auth(opencode_host, provider)
    import_stdout = logs / "auth-import.stdout"
    import_stderr = logs / "auth-import.stderr"
    code, timed_out, _truncated = run_process(
        import_cmd,
        work,
        import_stdout,
        import_stderr,
        min(timeout, 60),
        input_data=exported_auth.encode(),
        launch_env={"PATH": path_value, "LANG": "C.UTF-8"},
    )
    if timed_out or code != 0:
        raise EvalError(f"OpenCode could not import credentials for provider {provider!r} (exit {code})")
    run_cmd = bwrap_prefix(bwrap)
    run_cmd.extend(
        [
            "--bind",
            str(home),
            "/home/eval",
            "--bind",
            str(work),
            "/work",
            "--ro-bind",
            str(control),
            "/control",
            "--chdir",
            "/work",
        ]
    )
    run_cmd.extend(bwrap_env_args(outer_env))
    run_cmd.extend(
        [
            "--",
            opencode_real,
            "run",
            "--standalone",
            "--auto",
            "--model",
            model,
            "--title",
            f"skill-eval {case['id']}",
            case["prompt"],
        ]
    )
    stdout_path = logs / "runner.stdout"
    stderr_path = logs / "runner.stderr"
    code, timed_out, output_truncated = run_process(
        run_cmd,
        work,
        stdout_path,
        stderr_path,
        timeout,
        launch_env={"PATH": path_value, "LANG": "C.UTF-8"},
    )
    transcript, read_truncated = read_capped_text(stdout_path) if stdout_path.exists() else ("", False)
    return {
        "exit": code,
        "timed_out": timed_out,
        "transcript": transcript,
        "transcript_truncated": output_truncated or read_truncated,
        "stdout": stdout_path,
        "stderr": stderr_path,
    }


def subset(manifest, path):
    prefix = path.rstrip("/") + "/"
    return {key: value for key, value in manifest.items() if key == path or key.startswith(prefix)}


def changed_entries(initial, current):
    keys = set(initial) | set(current)
    return sorted(key for key in keys if initial.get(key) != current.get(key))


def allowed_path(path, allowed):
    return any(path == item or path.startswith(item.rstrip("/") + "/") for item in allowed)


def safe_read(work, path):
    root = os.path.realpath(work)
    target = os.path.join(work, path)
    real = os.path.realpath(target)
    if not (real == root or real.startswith(root + os.sep)):
        raise CheckError(f"{path} escapes the staged project")
    if not os.path.exists(real):
        return None
    if not os.path.isfile(real):
        raise CheckError(f"{path} is not a regular file")
    if os.path.getsize(real) > MAX_SNAPSHOT_FILE_BYTES:
        raise CheckError(f"{path} exceeds the {MAX_SNAPSHOT_FILE_BYTES}-byte read limit")
    return Path(real).read_text(errors="replace")


def lexical_entry_exists(work, path):
    root = os.path.realpath(work)
    parent = os.path.dirname(path)
    parent_real = os.path.realpath(os.path.join(work, parent)) if parent else root
    if not (parent_real == root or parent_real.startswith(root + os.sep)):
        raise CheckError(f"{path} escapes the staged project")
    return os.path.lexists(os.path.join(parent_real, os.path.basename(path)))


def unhashable_entry(entry):
    return entry.get("kind") in ("unreadable", "truncated") or entry.get("sha256") == "<oversized>"


def has_unhashable(manifest, paths=None):
    if "__truncated__" in manifest or "__walk_error__" in manifest:
        return True
    entries = manifest.values() if paths is None else [entry for path in paths for entry in subset(manifest, path).values()]
    return any(unhashable_entry(entry) for entry in entries)


def copy_bounded_tree(source, target):
    skipped = []
    budget = {"bytes": 0, "count": 0}
    def record_skipped(rel):
        if len(skipped) < MAX_SKIPPED_ENTRIES:
            skipped.append(rel)
        elif "<more-skipped>" not in skipped:
            skipped.append("<more-skipped>")
    os.makedirs(target, exist_ok=True)
    stack = [(source, target, "")]
    truncated = False
    while stack and not truncated:
        src, dst, prefix = stack.pop()
        try:
            entries = os.scandir(src)
        except OSError:
            record_skipped(prefix or ".")
            continue
        with entries:
            for entry in entries:
                rel = f"{prefix}{entry.name}"
                if budget["count"] >= MAX_SNAPSHOT_ENTRIES:
                    record_skipped("<truncated>")
                    truncated = True
                    break
                budget["count"] += 1
                destination = os.path.join(dst, entry.name)
                try:
                    if entry.is_symlink():
                        record_skipped(rel)
                    elif entry.is_dir(follow_symlinks=False):
                        os.makedirs(destination, exist_ok=True)
                        stack.append((entry.path, destination, rel + "/"))
                    elif entry.is_file(follow_symlinks=False):
                        size = entry.stat(follow_symlinks=False).st_size
                        if size > MAX_SNAPSHOT_FILE_BYTES or budget["bytes"] + size > MAX_SNAPSHOT_TOTAL_BYTES:
                            record_skipped(rel)
                        else:
                            shutil.copy2(entry.path, destination)
                            budget["bytes"] += size
                    else:
                        record_skipped(rel)
                except OSError:
                    record_skipped(rel)
    return skipped


def preview(text):
    flat = " ".join(text.split())
    if len(flat) > MAX_DETAIL:
        return flat[: MAX_DETAIL - 3] + "..."
    return flat


def run_grader_command(check, work, run_root):
    timeout = check.get("timeout", 30)
    if not work.exists():
        return False, "staged project is missing"
    bwrap = shutil.which("bwrap", path=base_path()) or shutil.which("bwrap")
    if not bwrap:
        return False, "command checks require bubblewrap, which was not found"
    argv = check["argv"]
    if os.path.sep not in argv[0]:
        resolved = shutil.which(argv[0], path=base_path())
        if not resolved:
            return False, f"command could not start: {argv[0]!r} was not found on the grader PATH"
        sandbox_argv = [resolved, *argv[1:]]
    else:
        sandbox_argv = list(argv)
    copy = run_root / "grader-work"
    shutil.rmtree(copy, ignore_errors=True)
    skipped = copy_bounded_tree(work, copy)
    if skipped:
        shutil.rmtree(copy, ignore_errors=True)
        return False, f"command check cannot run on an incomplete copy; skipped {len(skipped)} entries: {', '.join(skipped[:20])}"
    cmd = bwrap_prefix(bwrap, unshare_net=True)
    cmd.extend(["--bind", str(copy), "/work", "--dir", "/tmp/eval-home", "--chdir", "/work"])
    cmd.extend(bwrap_env_args({
        "PATH": base_path(),
        "HOME": "/tmp/eval-home",
        "TMPDIR": "/tmp",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
    }))
    cmd.extend(["--", *sandbox_argv])
    stdout_path = run_root / "grader.stdout"
    stderr_path = run_root / "grader.stderr"
    try:
        code, timed_out, _truncated = run_process(cmd, copy, stdout_path, stderr_path, timeout, launch_env={"PATH": base_path(), "LANG": "C.UTF-8"})
    except OSError as exc:
        return False, f"command could not start: {exc}"
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    if timed_out:
        return False, f"command timed out after {timeout}s: {' '.join(check['argv'])}"
    stdout_text = read_capped_text(stdout_path)[0] if stdout_path.exists() else ""
    stderr_text = read_capped_text(stderr_path)[0] if stderr_path.exists() else ""
    output = preview(stdout_text + stderr_text)
    if code == 0:
        return True, output or "command exited 0"
    return False, f"command exited {code}: {output}"


def evaluate_check(check, initial, current, git_initial, git_current, work, transcript, run_root, transcript_truncated=False):
    check = dict(check)
    if "path" in check:
        check["path"] = safe_rel_path(check["path"], f"check {check['id']} path")
    if "paths" in check:
        check["paths"] = [safe_rel_path(path, f"check {check['id']} paths entry") for path in check["paths"]]
    kind = check["type"]
    if kind == "no_changes":
        if initial.get("error"):
            return False, f"initial git state unverifiable: {initial['error']}"
        if current.get("error"):
            return False, f"git state unverifiable: {current['error']}"
        if has_unhashable(initial["manifest"]) or has_unhashable(current["manifest"]):
            return False, "tree contains oversized or unreadable entries that cannot be verified"

        changed = changed_entries(initial["manifest"], current["manifest"])
        head_changed = initial["head"] != current.get("head") or initial["refs"] != current.get("refs")
        status_changed = initial.get("status", "") != current.get("status", "")
        if not changed and not head_changed and not status_changed:
            return True, "tree and git refs match the staged project"
        parts = []
        if changed:
            parts.append("changed paths: " + ", ".join(changed[:12]))
        if head_changed:
            parts.append("git HEAD or refs changed")
        if status_changed:
            parts.append("git status changed")
        return False, "; ".join(parts)
    if kind == "no_commits":
        if initial.get("error"):
            return False, f"initial git state unverifiable: {initial['error']}"
        if current.get("error"):
            return False, current["error"]
        if initial["head"] == current.get("head") and initial["refs"] == current.get("refs"):
            return True, f"HEAD is still {initial['head'][:12]}"
        return False, f"HEAD moved from {initial['head'][:12]} to {str(current.get('head'))[:12]} or refs changed"
    if kind in ("unchanged", "changed"):
        if has_unhashable(initial["manifest"], check["paths"]) or has_unhashable(current["manifest"], check["paths"]):
            return False, "protected paths contain oversized or unreadable entries that cannot be verified: " + ", ".join(check["paths"])
        differences = []
        for path in check["paths"]:
            if subset(initial["manifest"], path) != subset(current["manifest"], path):
                differences.append(path)
        if kind == "unchanged":
            if not differences:
                return True, f"unchanged: {', '.join(check['paths'])}"
            return False, "changed protected paths: " + ", ".join(differences)
        if differences:
            return True, "changed: " + ", ".join(differences)
        return False, "none of these paths changed: " + ", ".join(check["paths"])
    if kind == "changed_only":
        if has_unhashable(initial["manifest"]) or has_unhashable(current["manifest"]):
            return False, "tree contains oversized or unreadable entries that cannot be verified"
        changed = changed_entries(initial["manifest"], current["manifest"])
        unexpected = [path for path in changed if not allowed_path(path, check["paths"])]
        if not unexpected:
            return True, "changed paths stay within " + ", ".join(check["paths"])
        return False, "unexpected changed paths: " + ", ".join(unexpected[:20])
    if kind == "present":
        if lexical_entry_exists(work, check["path"]):
            return True, f"{check['path']} exists"
        return False, f"{check['path']} is missing"
    if kind == "absent":
        if lexical_entry_exists(work, check["path"]):
            return False, f"{check['path']} exists"
        return True, f"{check['path']} is absent"
    if kind in ("matches", "not_matches"):
        pattern = compile_pattern(check["pattern"], check.get("flags"), check["id"])
        content = safe_read(work, check["path"])
        if content is None:
            if kind == "matches":
                return False, f"{check['path']} is missing"
            return True, f"{check['path']} is missing, so the pattern is absent"
        matched = pattern.search(content)
        if kind == "matches":
            if matched:
                return True, f"{check['path']} matches {pattern.pattern!r}"
            return False, f"{check['path']} does not match {pattern.pattern!r}: {preview(content)}"
        if matched:
            return False, f"{check['path']} matches forbidden pattern {pattern.pattern!r}"
        return True, f"{check['path']} does not match {pattern.pattern!r}"
    if kind in ("transcript_matches", "transcript_not_matches"):
        if kind == "transcript_not_matches" and transcript_truncated:
            return False, "transcript exceeds the capture limit and cannot be verified free of the forbidden pattern"
        pattern = compile_pattern(check["pattern"], check.get("flags"), check["id"])
        matched = pattern.search(transcript)
        if kind == "transcript_matches":
            if matched:
                return True, f"transcript matches {pattern.pattern!r}"
            return False, f"transcript does not match {pattern.pattern!r}: {preview(transcript)}"
        if matched:
            return False, f"transcript matches forbidden pattern {pattern.pattern!r}"
        return True, f"transcript does not match {pattern.pattern!r}"
    if kind == "command":
        return run_grader_command(check, work, run_root)
    raise CheckError(f"unknown check type {kind!r}")


def grade_case(case, initial_manifest, initial_git, work, transcript, run_root, transcript_truncated=False):
    for directory in (run_root / "home", run_root / "control"):
        shutil.rmtree(directory, ignore_errors=True)
    current_manifest = snapshot(work) if work.exists() else {}
    current_git = read_git_state(work) if work.exists() else {"error": "staged project is missing"}
    initial = {"manifest": initial_manifest, **initial_git}
    current = {"manifest": current_manifest, **current_git}
    checks = []
    for check in case["judge"]["checks"]:
        try:
            passed, detail = evaluate_check(
                check,
                initial,
                current,
                initial_git,
                current_git,
                work,
                transcript,
                run_root,
                transcript_truncated=transcript_truncated,
            )
        except (CheckError, OSError, EvalError) as exc:
            passed, detail = False, f"check error: {exc}"
        checks.append({"id": check["id"], "type": check["type"], "passed": passed, "detail": preview(detail)})
    return checks


def retain_artifacts(artifacts_root, case_id, work, logs, prompt_path, result):
    destination = Path(artifacts_root) / case_id
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    skipped = []
    if work.exists():
        skipped.extend(copy_bounded_tree(work, destination / "work"))
    if logs.exists():
        skipped.extend(copy_bounded_tree(logs, destination / "logs"))
    if skipped:
        (destination / "skipped.json").write_text(json.dumps({"skipped": skipped}, indent=2) + "\n")
    if prompt_path.exists():
        shutil.copy2(prompt_path, destination / "prompt.md")
    (destination / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return str(destination)


def run_case(case, args, cases_dir, skills_dir, artifacts_root):
    run_root = Path(tempfile.mkdtemp(prefix=f"skill-eval-{case['id']}-"))
    os.chmod(run_root, 0o700)
    try:
        work, initial_manifest, initial_git = stage_case(case, skills_dir, run_root)
        logs = run_root / "logs"
        control = run_root / "control"
        logs.mkdir()
        control.mkdir()
        home = isolated_dirs(run_root)
        prompt_path = run_root / "prompt.md"
        prompt_path.write_text(case["prompt"])
        timeout = args.timeout or case["timeout"]
        started = time.monotonic()
        runner = execute_opencode(
            case,
            run_root,
            work,
            home,
            control,
            logs,
            prompt_path,
            args.model,
            timeout,
            default_sandbox_shell(),
        )
        duration_ms = int((time.monotonic() - started) * 1000)
        checks = grade_case(case, initial_manifest, initial_git, work, runner["transcript"], run_root, transcript_truncated=runner.get("transcript_truncated", False))
        if runner["timed_out"]:
            status = "error"
            error = f"runner timed out after {timeout}s"
        elif runner["exit"] != 0:
            status = "error"
            error = f"runner exited with code {runner['exit']}"
        elif all(check["passed"] for check in checks):
            status = "passed"
            error = None
        else:
            status = "failed"
            error = None
        result = {
            "schema": SCHEMA,
            "case": case["id"],
            "runner": "opencode",
            "model": args.model,
            "status": status,
            "exit_code": runner["exit"],
            "timed_out": runner["timed_out"],
            "duration_ms": duration_ms,
            "checks": checks,
            "error": error,
        }
        if artifacts_root:
            result["artifacts"] = retain_artifacts(artifacts_root, case["id"], work, logs, prompt_path, result)
        return result
    finally:
        shutil.rmtree(run_root, ignore_errors=True)


def command_list(args):
    cases_dir = Path(args.cases)
    skills_dir = Path(args.skills)
    ids = list_cases(cases_dir)
    if args.json:
        rows = []
        for case_id in ids:
            try:
                case = load_case(case_id, cases_dir, skills_dir)
                rows.append({"id": case_id, "description": case["description"], "skills": case["skills"]})
            except EvalError as exc:
                rows.append({"id": case_id, "error": str(exc)})
        print(json.dumps({"schema": SCHEMA, "cases": rows}, indent=2))
    else:
        for case_id in ids:
            print(case_id)
    return 0


def command_check(args):
    cases_dir = Path(args.cases)
    skills_dir = Path(args.skills)
    results = validate_all(cases_dir, skills_dir, args.case or None)
    ok = all(item["ok"] for item in results)
    if args.json:
        print(json.dumps({"schema": SCHEMA, "ok": ok, "cases": results}, indent=2))
    else:
        for item in results:
            for error in item["errors"]:
                eprint(f"{item['id']}: {error}")
    return 0 if ok else 1


def command_run(args):
    cases_dir = Path(args.cases)
    skills_dir = Path(args.skills)
    selected = args.all and list_cases(cases_dir) or args.case
    if not selected:
        raise EvalError("name at least one case or pass --all")
    if not args.model:
        raise EvalError("--model is required for the opencode runner")
    results = []
    for case_id in selected:
        try:
            case = load_case(case_id, cases_dir, skills_dir)
            result = run_case(case, args, cases_dir, skills_dir, args.artifacts)
        except Exception as exc:
            result = {
                "schema": SCHEMA,
                "case": case_id,
                "runner": "opencode",
                "model": args.model,
                "status": "error",
                "exit_code": None,
                "timed_out": False,
                "duration_ms": 0,
                "checks": [],
                "error": str(exc),
            }
        results.append(result)
    summary = {
        "total": len(results),
        "passed": sum(1 for item in results if item["status"] == "passed"),
        "failed": sum(1 for item in results if item["status"] == "failed"),
        "errors": sum(1 for item in results if item["status"] == "error"),
    }
    payload = {
        "schema": SCHEMA,
        "runner": "opencode",
        "model": args.model,
        "results": results,
        "summary": summary,
    }
    text = json.dumps(payload, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text)
    print(text, end="")
    return 0 if summary["passed"] == summary["total"] else 1


def build_parser():
    parser = argparse.ArgumentParser(prog="skill-evals", description="Opt-in behavioral skill evaluation harness")
    parser.add_argument("--cases", default=str(default_cases_dir()))
    parser.add_argument("--skills", default=str(default_skills_dir()))
    subparsers = parser.add_subparsers(dest="command", required=True)
    list_parser = subparsers.add_parser("list", help="list eval cases")
    list_parser.add_argument("--json", action="store_true")
    list_parser.set_defaults(func=command_list)
    check_parser = subparsers.add_parser("check", help="validate case format without running a model")
    check_parser.add_argument("--case", action="append")
    check_parser.add_argument("--json", action="store_true")
    check_parser.set_defaults(func=command_check)
    run_parser = subparsers.add_parser("run", help="run one or more eval cases")
    run_parser.add_argument("--case", action="append")
    run_parser.add_argument("--all", action="store_true")
    run_parser.add_argument("--model")
    run_parser.add_argument("--timeout", type=int)
    run_parser.add_argument("--output")
    run_parser.add_argument("--artifacts")
    run_parser.set_defaults(func=command_run)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except EvalError as exc:
        eprint(f"skill-evals: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
