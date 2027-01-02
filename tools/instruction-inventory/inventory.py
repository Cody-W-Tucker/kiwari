import errno
import hashlib
import json
import os
import posixpath
import re
import stat
import subprocess
import sys
import urllib.parse
from pathlib import Path

MAX_TEXT_BYTES = 16 * 1024 * 1024
DOC_EXTENSIONS = {".md", ".markdown", ".mdx", ".txt", ".rst", ".adoc"}
KNOWN_PATH_EXTENSIONS = {".md", ".markdown", ".mdx", ".yaml", ".yml"}
KNOWN_NAMES = {"AGENTS.md", "CLAUDE.md", "SKILL.md", "README.md", ".no-mistakes.yaml", ".no-mistakes.yml"}
ARTIFACT_KINDS = ["agents", "claude", "skill", "reference", "pipeline_prompt", "referenced_doc"]
EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".direnv",
    ".cache",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
}
COMMON_WORDS = {
    "agent",
    "agents",
    "claude",
    "docs",
    "reference",
    "references",
    "review",
    "skills",
    "test",
    "tests",
}
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
URL_RE = re.compile(r"\b(?:https?|ftp|mailto|file|tel|data):\S+", re.IGNORECASE)
LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(([^)\n]*)\)")
REF_DEF_RE = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*(\S+)")
CODE_SPAN_RE = re.compile(r"(`+)(.+?)\1")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
LINE_SUFFIX_RE = re.compile(r":\d+(?::\d+)?(?:-\d+)?$")
BARE_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./:-])((?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.(?:md|mdx|markdown|txt|rst|ya?ml|toml|json))(?::\d+(?:-\d+)?)?(?:#[A-Za-z0-9_.-]+)?(?![A-Za-z0-9_])"
)
INSTRUCTION_KEY_RE = re.compile(r"^\s*instructions\s*:")
FORBIDDEN_TOKEN_RE = re.compile(r'[<>*?{}\[\]$|"\'`;\\]')
MENTION_BOUNDARY_LEFT = r"(?<![A-Za-z0-9_/-])"
MENTION_BOUNDARY_RIGHT = r"(?![A-Za-z0-9_/-])"

USAGE = """Usage: kiwari instruction-inventory [--format json|text] [--root PATH] [PATH]

Inventory the agent instruction artifacts in a Git repository without writing
or executing anything in it. Output is deterministic, repository-relative JSON
by default; --format text prints a compact human summary.

Reported artifact kinds:
  agents            AGENTS.md files
  claude            CLAUDE.md files
  skill             SKILL.md files
  reference         files under a skill directory or a references/ directory
  pipeline_prompt   instructions fields in .no-mistakes.yaml files
  referenced_doc    documentation files referenced by instruction artifacts

JSON fields:
  artifacts         id, path, location, kind, bytes, size, lines, sha256, metadata
  relationships     from, to, kind (references, contains, symlink, mentions_skill), line, raw, target
  duplicates        identical-content groups with hash, bytes, locations, paths, kinds
  broken_refs       from, path, line, reference, target, reason
  skipped           paths not read for safety or size, with reason
  errors            YAML or frontmatter parse errors
  summary           counts, bytes, and per-kind totals

References are resolved only inside the repository. Broken links are
unresolved Markdown links and reference definitions; inline code and bare path
mentions map relationships when they exist. Symlinks leaving the repository
are skipped and reported; no command or script from the repository is run.
"""


def usage_error(message):
    raise ValueError(message)


def parse_args(argv):
    fmt = "json"
    root_arg = None
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            return {"help": True, "format": fmt, "root": root_arg}
        if arg == "--json":
            fmt = "json"
        elif arg == "--text":
            fmt = "text"
        elif arg == "--format":
            index += 1
            if index >= len(argv):
                usage_error("--format needs json or text")
            fmt = argv[index]
            if fmt not in ("json", "text"):
                usage_error(f"unknown format {fmt}; use json or text")
        elif arg.startswith("--format="):
            fmt = arg.split("=", 1)[1]
            if fmt not in ("json", "text"):
                usage_error(f"unknown format {fmt}; use json or text")
        elif arg == "--root":
            index += 1
            if index >= len(argv):
                usage_error("--root needs a directory")
            if root_arg is not None:
                usage_error("only one repository path may be given")
            root_arg = argv[index]
        elif arg.startswith("--root="):
            if root_arg is not None:
                usage_error("only one repository path may be given")
            root_arg = arg.split("=", 1)[1]
        elif arg.startswith("-"):
            usage_error(f"unknown option {arg}")
        else:
            if root_arg is not None:
                usage_error("only one repository path may be given")
            root_arg = arg
        index += 1
    return {"help": False, "format": fmt, "root": root_arg}


def find_repo_root(start):
    current = Path(start).resolve()
    if not current.is_dir():
        raise ValueError(f"{start} is not a directory")
    for candidate in [current, *current.parents]:
        if os.path.lexists(candidate / ".git"):
            return candidate
    return current


def resolve_inside(root_real, path):
    try:
        real = os.path.realpath(path, strict=True)
    except RuntimeError:
        return None, "loop"
    except OSError as error:
        if error.errno == errno.ELOOP:
            return None, "loop"
        if error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None, "missing"
        return None, "unreadable"
    try:
        if os.path.commonpath([root_real, real]) != root_real:
            return None, "outside"
    except ValueError:
        return None, "outside"
    rel = os.path.relpath(real, root_real)
    if rel != os.curdir and any(part in EXCLUDED_DIRS for part in rel.split(os.sep)):
        return None, "excluded"
    return real, None


def match_error_reason(error):
    if error == "excluded":
        return "excluded"
    if error == "outside":
        return "outside_repo"
    if error == "loop":
        return "symlink_loop"
    if error == "unreadable":
        return "unreadable"
    return "missing"


def scan_tree(root_real, skipped):
    found = []
    skipped_keys = set()

    def record_skip(rel, reason, target=None):
        key = (rel, reason)
        if key in skipped_keys:
            return
        skipped_keys.add(key)
        item = {"path": rel, "reason": reason}
        if target is not None:
            item["symlink_target"] = target
        skipped.append(item)

    def walk(abs_dir, rel_dir, ancestors):
        try:
            entries = sorted(os.scandir(abs_dir), key=lambda entry: entry.name)
        except OSError:
            record_skip(rel_dir, "unreadable_directory")
            return
        for entry in entries:
            name = entry.name
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            abs_path = os.path.join(abs_dir, name)
            try:
                is_link = entry.is_symlink()
            except OSError:
                record_skip(rel, "unreadable")
                continue
            if is_link:
                try:
                    target_raw = os.readlink(abs_path)
                except OSError:
                    target_raw = None
                real, error = resolve_inside(root_real, abs_path)
                if error is not None:
                    record_skip(rel, f"symlink_{match_error_reason(error)}", target_raw)
                    continue
                try:
                    mode = os.stat(real).st_mode
                except OSError:
                    record_skip(rel, "symlink_unreadable", target_raw)
                    continue
                if stat.S_ISDIR(mode):
                    if name in EXCLUDED_DIRS:
                        continue
                    if real in ancestors:
                        record_skip(rel, "symlink_cycle", target_raw)
                        continue
                    walk(abs_path, rel, ancestors | {real})
                    continue
                if stat.S_ISREG(mode):
                    found.append({"rel": rel, "abs": abs_path, "real": real, "symlink_target": target_raw})
                    continue
                record_skip(rel, "not_a_file", target_raw)
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if name in EXCLUDED_DIRS:
                        continue
                    real, error = resolve_inside(root_real, abs_path)
                    if error is not None:
                        record_skip(rel, match_error_reason(error))
                        continue
                    if real in ancestors:
                        record_skip(rel, "symlink_cycle")
                        continue
                    walk(abs_path, rel, ancestors | {real})
                    continue
                if entry.is_file(follow_symlinks=False):
                    found.append({"rel": rel, "abs": abs_path, "real": abs_path, "symlink_target": None})
                    continue
            except OSError:
                record_skip(rel, "unreadable")
                continue

    walk(root_real, ".", frozenset({root_real}))
    found.sort(key=lambda item: item["rel"])
    return found


def read_file_safe(real_path):
    try:
        info = os.stat(real_path)
    except OSError:
        return None, "unreadable"
    if not stat.S_ISREG(info.st_mode):
        return None, "not_a_file"
    result = {"bytes": info.st_size}
    if info.st_size <= MAX_TEXT_BYTES:
        try:
            with open(real_path, "rb") as handle:
                data = handle.read()
        except OSError:
            return None, "unreadable"
        result["bytes"] = len(data)
        result["sha256"] = hashlib.sha256(data).hexdigest()
        result["text"] = data.decode("utf-8", errors="replace")
        result["lines"] = len(result["text"].splitlines())
        return result, None
    digest = hashlib.sha256()
    breaks = 0
    last_byte = None
    prev_ended_cr = False
    try:
        with open(real_path, "rb") as handle:
            while True:
                chunk = handle.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
                breaks += chunk.count(b"\n") + chunk.count(b"\r") - chunk.count(b"\r\n")
                if prev_ended_cr and chunk.startswith(b"\n"):
                    breaks -= 1
                prev_ended_cr = chunk.endswith(b"\r")
                last_byte = chunk[-1:]
    except OSError:
        return None, "unreadable"
    result["sha256"] = digest.hexdigest()
    result["text"] = None
    if result["bytes"] == 0 or last_byte in (b"\n", b"\r"):
        result["lines"] = breaks
    else:
        result["lines"] = breaks + 1
    return result, None


def yq_binary():
    return os.environ.get("KIWARI_YQ") or "yq"


def parse_yaml(text):
    try:
        completed = subprocess.run(
            [yq_binary(), "--header-preprocess=false", "-o=json", "."],
            input=text.encode("utf-8"),
            capture_output=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return None, str(error)
    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", errors="replace").strip()
        return None, message or "YAML parse failed"
    try:
        return json.loads(completed.stdout.decode("utf-8", errors="replace")), None
    except json.JSONDecodeError as error:
        return None, str(error)


def split_frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, 0, None
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        return None, len(lines), "unclosed frontmatter"
    return "\n".join(lines[1:end]), end + 1, None


def parse_skill_frontmatter(text):
    header, skip_through, split_error = split_frontmatter(text)
    if split_error is not None:
        return {}, skip_through, split_error
    if header is None:
        return {}, skip_through, None
    parsed, error = parse_yaml(header)
    if error is not None:
        return {}, skip_through, error
    if not isinstance(parsed, dict):
        return {}, skip_through, "frontmatter is not a mapping"
    metadata = {}
    if isinstance(parsed.get("name"), str):
        metadata["skill_name"] = parsed["name"]
    if isinstance(parsed.get("description"), str):
        metadata["description"] = parsed["description"]
    if isinstance(parsed.get("disable-model-invocation"), bool):
        metadata["disable_model_invocation"] = parsed["disable-model-invocation"]
        metadata["model_invocable"] = not parsed["disable-model-invocation"]
    return metadata, skip_through, None


def is_doc_like(rel):
    _, extension = posixpath.splitext(posixpath.basename(rel))
    return extension.lower() in DOC_EXTENSIONS


def to_rel(path, root_real):
    return os.path.relpath(path, root_real).replace(os.sep, "/")


def common_artifact_fields(rel, kind, meta):
    return {
        "id": rel,
        "path": rel,
        "location": rel,
        "kind": kind,
        "directory": posixpath.dirname(rel) or ".",
        "bytes": meta["bytes"],
        "size": meta["bytes"],
        "lines": meta["lines"],
        "sha256": meta["sha256"],
    }


def build_file_artifact(entry, kind, root_real):
    meta, error = read_file_safe(entry["real"])
    if error is not None:
        return None, None, error
    artifact = common_artifact_fields(entry["rel"], kind, meta)
    if entry["symlink_target"] is not None:
        artifact["symlink_target"] = entry["symlink_target"]
        resolved = to_rel(entry["real"], root_real)
        if resolved != entry["rel"]:
            artifact["resolved_path"] = resolved
    return artifact, meta, None


def create_referenced_artifact(rel, root_real):
    abs_path = os.path.join(root_real, *rel.split("/"))
    real, error = resolve_inside(root_real, abs_path)
    if error is not None:
        return None, match_error_reason(error), None
    meta, read_error = read_file_safe(real)
    if read_error is not None:
        return None, match_error_reason(read_error), None
    artifact = common_artifact_fields(rel, "referenced_doc", meta)
    if os.path.islink(abs_path):
        try:
            raw_target = os.readlink(abs_path)
        except OSError:
            raw_target = None
        if raw_target is not None:
            artifact["symlink_target"] = raw_target
        resolved = to_rel(real, root_real)
        if resolved != rel:
            artifact["resolved_path"] = resolved
    return artifact, None, ("too_large" if meta["text"] is None else None)


def locate_instruction(lines, content_index):
    for index in range(content_index, -1, -1):
        if INSTRUCTION_KEY_RE.match(lines[index]):
            rest = lines[index].split(":", 1)[1].strip() if ":" in lines[index] else ""
            if rest.startswith(("|", ">")) or not rest:
                return index + 1, index + 2
            return index + 1, index + 1
    return content_index + 1, content_index + 1


def collect_pipeline_prompts(rel, raw_text):
    parsed, error = parse_yaml(raw_text)
    if error is not None:
        return [], [{"path": rel, "message": error}]
    prompts = []

    def walk(value, parts, scope):
        if isinstance(value, dict):
            current_scope = value.get("path") if isinstance(value.get("path"), str) else scope
            for key, child in value.items():
                if key == "instructions" and isinstance(child, str):
                    pointer = ".".join(parts + [str(key)])
                    prompts.append(
                        {
                            "pointer": pointer,
                            "text": child,
                            "scope": current_scope,
                            "step": parts[0] if parts else None,
                        }
                    )
                else:
                    walk(child, parts + [str(key)], current_scope)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                if parts:
                    next_parts = parts[:-1] + [f"{parts[-1]}[{index}]"]
                else:
                    next_parts = [f"[{index}]"]
                walk(item, next_parts, scope)

    walk(parsed, [], None)
    lines = raw_text.splitlines()
    cursor = 0
    located = []
    for prompt in prompts:
        text_lines = prompt["text"].splitlines()
        first_line = next((line.strip() for line in text_lines if line.strip()), "")
        key_line = None
        content_line = None
        if first_line:
            for index in range(cursor, len(lines)):
                if first_line in lines[index]:
                    key_line, content_line = locate_instruction(lines, index)
                    cursor = index + 1
                    break
            if key_line is None:
                for index in range(0, len(lines)):
                    if first_line in lines[index]:
                        key_line, content_line = locate_instruction(lines, index)
                        cursor = index + 1
                        break
        if key_line is None:
            key_line, content_line = locate_instruction(lines, max(cursor - 1, 0))
        prompt["line"] = key_line
        prompt["content_line"] = content_line
        located.append(prompt)
    return located, []


def clean_link_dest(raw):
    value = raw.strip()
    if not value:
        return ""
    if value.startswith("<"):
        end = value.find(">")
        if end == -1:
            return ""
        value = value[1:end].strip()
    elif " " in value or "\t" in value:
        value = value.split()[0]
    if not value:
        return ""
    if value.startswith("#") or value.startswith("//"):
        return ""
    if SCHEME_RE.match(value):
        return ""
    if FORBIDDEN_TOKEN_RE.search(value):
        return ""
    return value


def strip_token_suffix(token):
    value = token.strip()
    if value.startswith("<") and value.endswith(">"):
        value = value[1:-1]
    value = value.split("#", 1)[0]
    value = value.split("?", 1)[0]
    value = LINE_SUFFIX_RE.sub("", value)
    return value


def looks_like_path(token, inline):
    if not token or len(token) > 300:
        return False
    if any(ch.isspace() for ch in token):
        return False
    lowered = token.lower()
    if lowered.startswith(("~", "http:", "https:", "mailto:", "file:", "ftp:", "tel:", "data:")):
        return False
    if "://" in token or token.startswith(("#", "//")):
        return False
    if FORBIDDEN_TOKEN_RE.search(token):
        return False
    if "@" in token:
        return False
    if token in (".", "..", "/"):
        return False
    path_part = strip_token_suffix(token)
    if not path_part or path_part in (".", "..", "/"):
        return False
    if path_part.startswith(("//", "~")):
        return False
    base = posixpath.basename(path_part.rstrip("/"))
    extension = posixpath.splitext(base)[1].lower()
    if path_part.startswith("/"):
        return extension in KNOWN_PATH_EXTENSIONS or base in KNOWN_NAMES
    if extension in KNOWN_PATH_EXTENSIONS or base in KNOWN_NAMES:
        return True
    if path_part.endswith("/"):
        return inline or "/" in path_part.rstrip("/")
    if path_part.startswith(("./", "../")):
        return inline
    if inline and "/" in path_part:
        return True
    return False


def extract_references(text, skip_through=0):
    refs = []
    seen = set()
    lines = text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0

    def add(line_no, raw, style):
        raw = raw.strip()
        if not raw:
            return
        key = (line_no, raw, style)
        if key in seen:
            return
        seen.add(key)
        refs.append({"line": line_no, "raw": raw, "style": style})

    for index, raw_line in enumerate(lines, 1):
        if index <= skip_through:
            continue
        line = raw_line.rstrip("\r")
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            info = fence.group(2).strip()
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not info:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue
        if in_fence:
            continue
        spans = []

        def mask_code(match):
            spans.append(match.group(2))
            return " " * len(match.group(0))

        masked = CODE_SPAN_RE.sub(mask_code, line)
        for match in LINK_RE.finditer(masked):
            if match.group(1) == "!":
                continue
            destination = clean_link_dest(match.group(3))
            if destination:
                add(index, destination, "link")
        remaining = LINK_RE.sub(lambda match: " " * len(match.group(0)), masked)
        definition = REF_DEF_RE.match(remaining)
        if definition:
            destination = clean_link_dest(definition.group(2))
            if destination:
                add(index, destination, "definition")
            remaining = " " * len(remaining)
        for span in spans:
            token = span.strip()
            if looks_like_path(token, True):
                add(index, token, "code")
        remaining = URL_RE.sub(lambda match: " " * len(match.group(0)), remaining)
        for match in BARE_PATH_RE.finditer(remaining):
            token = match.group(1)
            if "/" in token and looks_like_path(token, False):
                add(index, token, "bare")
    return refs


def resolve_reference(root_real, source_rel, raw, style, skill_dir=None):
    value = raw.strip()
    if value.startswith("<") and value.endswith(">"):
        value = value[1:-1]
    if not value or value.startswith(("#", "//")) or "://" in value:
        return None, "external", None
    if SCHEME_RE.match(value):
        return None, "external", None
    target = urllib.parse.unquote(value)
    target = target.split("#", 1)[0].split("?", 1)[0]
    target = LINE_SUFFIX_RE.sub("", target).strip()
    if not target:
        return None, "external", None
    source_dir = posixpath.dirname(source_rel) or "."
    if target.startswith("/"):
        candidates = [posixpath.normpath(target.lstrip("/"))]
    else:
        relative_candidate = posixpath.normpath(posixpath.join(source_dir, target))
        root_candidate = posixpath.normpath(target)
        if target.startswith(("./", "../")):
            candidates = [relative_candidate]
        elif relative_candidate == root_candidate:
            candidates = [relative_candidate]
        else:
            candidates = [relative_candidate, root_candidate]
        if skill_dir:
            reference_candidate = posixpath.normpath(
                posixpath.join(skill_dir, "references", target)
            )
            if reference_candidate not in candidates and "/" not in target:
                candidates.append(reference_candidate)
    chosen = None
    for candidate in candidates:
        if candidate in ("", "."):
            continue
        if candidate == ".." or candidate.startswith("../"):
            return candidate, "outside_repo", None
        abs_path = os.path.join(root_real, *candidate.split("/"))
        if os.path.lexists(abs_path):
            chosen = (candidate, abs_path)
            break
    if chosen is None:
        primary = candidates[0] if candidates else target
        if primary == ".." or primary.startswith("../"):
            return primary, "outside_repo", None
        return primary, "missing", None
    candidate, abs_path = chosen
    real, error = resolve_inside(root_real, abs_path)
    if error is not None:
        return candidate, match_error_reason(error), None
    if os.path.isdir(real):
        return candidate, "directory", real
    if os.path.isfile(real):
        return candidate, "file", real
    return candidate, "missing", None


def extract_project_mentions(text, skill_names, skip_through):
    found = {}
    lines = text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    compiled = {}
    for skill_id, names in skill_names:
        compiled[skill_id] = [
            (name, re.compile(MENTION_BOUNDARY_LEFT + re.escape(name) + MENTION_BOUNDARY_RIGHT))
            for name in names
        ]
    for index, raw_line in enumerate(lines, 1):
        if index <= skip_through:
            continue
        line = raw_line.rstrip("\r")
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            info = fence.group(2).strip()
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not info:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue
        if in_fence:
            continue
        for skill_id, patterns in compiled.items():
            if skill_id in found:
                continue
            for name, pattern in patterns:
                if pattern.search(line):
                    found[skill_id] = (index, name)
                    break
    return found


def build_inventory(root):
    root_real = os.path.realpath(root)
    skipped = []
    errors = []
    entries = scan_tree(root_real, skipped)
    artifact_map = {}
    artifact_text = {}
    artifact_skip = {}
    pipeline_files = []
    skill_dirs = []
    for entry in entries:
        if posixpath.basename(entry["rel"]) == "SKILL.md":
            skill_dirs.append(posixpath.dirname(entry["rel"]) or ".")
    skill_dirs = sorted(set(skill_dirs), key=lambda item: (-len(item), item))

    def owning_skill(rel):
        for directory in skill_dirs:
            if directory == ".":
                if rel.startswith("references/"):
                    return directory
            elif rel.startswith(directory + "/"):
                return directory
        return None

    for entry in entries:
        rel = entry["rel"]
        base = posixpath.basename(rel)
        kind = None
        if base == "AGENTS.md":
            kind = "agents"
        elif base == "CLAUDE.md":
            kind = "claude"
        elif base == "SKILL.md":
            kind = "skill"
        elif base in (".no-mistakes.yaml", ".no-mistakes.yml"):
            pipeline_files.append(entry)
            continue
        else:
            owner = owning_skill(rel)
            parts = rel.split("/")[:-1]
            if owner is not None and ("references" in parts or is_doc_like(rel)):
                kind = "reference"
            elif "references" in parts and is_doc_like(rel):
                kind = "reference"
        if kind is None:
            continue
        artifact, meta, error = build_file_artifact(entry, kind, root_real)
        if artifact is None:
            skipped.append({"path": rel, "reason": error})
            continue
        if meta["text"] is None:
            skipped.append({"path": rel, "reason": "too_large"})
        artifact_text[artifact["id"]] = meta["text"]
        artifact_skip[artifact["id"]] = 0
        if kind == "skill" and meta["text"] is not None:
            metadata, skip_through, frontmatter_error = parse_skill_frontmatter(meta["text"])
            artifact_skip[artifact["id"]] = skip_through
            if frontmatter_error is not None:
                errors.append({"path": rel, "line": 1, "message": frontmatter_error})
            directory_name = posixpath.basename(posixpath.dirname(rel)) if posixpath.dirname(rel) else ""
            skill_name = metadata.get("skill_name") or directory_name
            if skill_name:
                artifact["name"] = skill_name
            if "description" in metadata:
                artifact["description"] = metadata["description"]
            if "disable_model_invocation" in metadata:
                artifact["disable_model_invocation"] = metadata["disable_model_invocation"]
            if "model_invocable" in metadata:
                artifact["model_invocable"] = metadata["model_invocable"]
        elif kind == "reference":
            owner = owning_skill(rel)
            if owner is not None:
                skill_path = "SKILL.md" if owner == "." else f"{owner}/SKILL.md"
                artifact["skill"] = skill_path
        artifact_map[artifact["id"]] = artifact

    for entry in pipeline_files:
        rel = entry["rel"]
        meta, error = read_file_safe(entry["real"])
        if error is not None or meta["text"] is None:
            skipped.append({"path": rel, "reason": error or "too_large"})
            continue
        prompts, prompt_errors = collect_pipeline_prompts(rel, meta["text"])
        errors.extend(prompt_errors)
        for prompt in prompts:
            text = prompt["text"]
            encoded = text.encode("utf-8")
            prompt_id = f"{rel}#{prompt['pointer']}"
            artifact = {
                "id": prompt_id,
                "path": rel,
                "location": prompt_id,
                "kind": "pipeline_prompt",
                "directory": posixpath.dirname(rel) or ".",
                "pointer": prompt["pointer"],
                "step": prompt["step"],
                "bytes": len(encoded),
                "size": len(encoded),
                "lines": len(text.splitlines()),
                "sha256": hashlib.sha256(encoded).hexdigest(),
                "line": prompt["line"],
                "content_line": prompt["content_line"],
            }
            if prompt["scope"] is not None:
                artifact["scope"] = prompt["scope"]
            if entry["symlink_target"] is not None:
                artifact["symlink_target"] = entry["symlink_target"]
                resolved = to_rel(entry["real"], root_real)
                if resolved != rel:
                    artifact["resolved_path"] = resolved
            artifact_map[prompt_id] = artifact
            artifact_text[prompt_id] = text
            artifact_skip[prompt_id] = 0

    relationships = []
    broken_refs = []
    source_ids = sorted(artifact_map.keys())
    for source_id in source_ids:
        source = artifact_map[source_id]
        if source["kind"] not in ("agents", "claude", "skill", "reference", "pipeline_prompt"):
            continue
        text = artifact_text.get(source_id)
        if not text:
            continue
        skip_through = artifact_skip.get(source_id, 0)
        base_line = source.get("content_line") if source["kind"] == "pipeline_prompt" else None
        skill_dir = None
        if source["kind"] == "skill":
            skill_dir = posixpath.dirname(source["path"]) or "."
        elif source["kind"] == "reference" and source.get("skill"):
            skill_dir = posixpath.dirname(source["skill"]) or "."
        refs = extract_references(text, skip_through)
        for ref in refs:
            if source["kind"] == "pipeline_prompt":
                actual_line = (base_line or 1) + ref["line"] - 1
            else:
                actual_line = ref["line"]
            candidate, state, real = resolve_reference(
                root_real, source["path"], ref["raw"], ref["style"], skill_dir
            )
            if state == "external":
                continue
            if state == "directory":
                relationships.append(
                    {
                        "from": source_id,
                        "to": candidate,
                        "kind": "references",
                        "line": actual_line,
                        "raw": ref["raw"],
                        "target": candidate,
                        "target_kind": "directory",
                        "artifact": False,
                    }
                )
                if source["kind"] == "pipeline_prompt":
                    relationships[-1]["prompt_line"] = ref["line"]
                continue
            if state == "file":
                target_id = None
                if candidate in artifact_map:
                    target_id = candidate
                else:
                    real_rel = to_rel(real, root_real)
                    if real_rel in artifact_map:
                        target_id = real_rel
                    elif is_doc_like(candidate):
                        new_artifact, create_error, skipped_reason = create_referenced_artifact(candidate, root_real)
                        if new_artifact is not None:
                            artifact_map[new_artifact["id"]] = new_artifact
                            target_id = new_artifact["id"]
                            if skipped_reason is not None:
                                skipped.append({"path": candidate, "reason": skipped_reason})
                        else:
                            if ref["style"] in ("link", "definition"):
                                broken_refs.append(
                                    {
                                        "from": source_id,
                                        "path": source["path"],
                                        "line": actual_line,
                                        "reference": ref["raw"],
                                        "target": candidate,
                                        "reason": create_error,
                                    }
                                )
                                if source["kind"] == "pipeline_prompt":
                                    broken_refs[-1]["prompt_line"] = ref["line"]
                            continue
                if target_id is None:
                    target_id = candidate
                    target_is_artifact = False
                else:
                    target_is_artifact = target_id in artifact_map
                edge = {
                    "from": source_id,
                    "to": target_id,
                    "kind": "references",
                    "line": actual_line,
                    "raw": ref["raw"],
                    "target": candidate,
                    "target_kind": "file",
                    "artifact": target_is_artifact,
                }
                if source["kind"] == "pipeline_prompt":
                    edge["prompt_line"] = ref["line"]
                relationships.append(edge)
                continue
            if ref["style"] not in ("link", "definition"):
                continue
            broken = {
                "from": source_id,
                "path": source["path"],
                "line": actual_line,
                "reference": ref["raw"],
                "target": candidate,
                "reason": state,
            }
            if source["kind"] == "pipeline_prompt":
                broken["prompt_line"] = ref["line"]
            broken_refs.append(broken)

    for artifact_id in sorted(artifact_map.keys()):
        artifact = artifact_map[artifact_id]
        if artifact["kind"] == "reference" and "skill" in artifact:
            skill_id = artifact["skill"]
            if skill_id in artifact_map:
                relationships.append(
                    {
                        "from": skill_id,
                        "to": artifact_id,
                        "kind": "contains",
                        "line": None,
                        "raw": None,
                        "target": artifact["path"],
                        "target_kind": "file",
                        "artifact": True,
                    }
                )
        if "symlink_target" in artifact and "resolved_path" in artifact:
            resolved = artifact["resolved_path"]
            if resolved in artifact_map:
                relationships.append(
                    {
                        "from": artifact_id,
                        "to": resolved,
                        "kind": "symlink",
                        "line": None,
                        "raw": artifact["symlink_target"],
                        "target": resolved,
                        "target_kind": "file",
                        "artifact": True,
                    }
                )

    skill_names = []
    for artifact_id in sorted(artifact_map.keys()):
        artifact = artifact_map[artifact_id]
        if artifact["kind"] != "skill":
            continue
        names = set()
        directory_name = posixpath.basename(artifact["directory"]) if artifact["directory"] != "." else ""
        if directory_name:
            names.add(directory_name)
        if artifact.get("name"):
            names.add(artifact["name"])
        filtered = sorted(
            name for name in names if len(name) >= 4 and name not in COMMON_WORDS
        )
        if filtered:
            skill_names.append((artifact_id, filtered))
    connected = {(edge["from"], edge["to"]) for edge in relationships if edge["kind"] == "references"}
    for source_id in source_ids:
        source = artifact_map[source_id]
        if source["kind"] not in ("agents", "claude", "skill", "reference", "pipeline_prompt"):
            continue
        text = artifact_text.get(source_id)
        if not text or not skill_names:
            continue
        found = extract_project_mentions(text, skill_names, artifact_skip.get(source_id, 0))
        for skill_id, (mention_line, mention_name) in found.items():
            if skill_id == source_id or (source_id, skill_id) in connected:
                continue
            if source["kind"] == "pipeline_prompt":
                actual_line = (source.get("content_line") or 1) + mention_line - 1
            else:
                actual_line = mention_line
            edge = {
                "from": source_id,
                "to": skill_id,
                "kind": "mentions_skill",
                "line": actual_line,
                "raw": mention_name,
                "target": artifact_map[skill_id]["path"],
                "target_kind": "file",
                "artifact": True,
            }
            if source["kind"] == "pipeline_prompt":
                edge["prompt_line"] = mention_line
            relationships.append(edge)

    unique_edges = {}
    for edge in relationships:
        key = (
            edge["from"],
            edge["kind"],
            edge["to"],
            -1 if edge["line"] is None else edge["line"],
            "" if edge["raw"] is None else edge["raw"],
        )
        if key not in unique_edges:
            unique_edges[key] = edge
    relationships = sorted(
        unique_edges.values(),
        key=lambda edge: (
            edge["from"],
            -1 if edge["line"] is None else edge["line"],
            edge["kind"],
            edge["to"],
            "" if edge["raw"] is None else edge["raw"],
        ),
    )
    broken_refs.sort(
        key=lambda item: (
            item["from"],
            item["line"],
            item.get("reference", ""),
            item.get("target", ""),
            item.get("reason", ""),
        )
    )
    skipped.sort(key=lambda item: (item["path"], item["reason"]))
    errors.sort(key=lambda item: (item["path"], item.get("line", 0), item["message"]))

    grouped = {}
    for artifact in artifact_map.values():
        digest = artifact.get("sha256")
        if not digest:
            continue
        grouped.setdefault(digest, []).append(artifact)
    duplicates = []
    for digest, items in grouped.items():
        if len(items) < 2:
            continue
        locations = sorted(item["id"] for item in items)
        paths = sorted({item.get("path", "") for item in items})
        kinds = sorted({item["kind"] for item in items})
        duplicates.append(
            {
                "hash": digest,
                "sha256": digest,
                "bytes": items[0]["bytes"],
                "locations": locations,
                "paths": paths,
                "kinds": kinds,
                "symlinks": sorted(
                    item["id"] for item in items if item.get("symlink_target") is not None
                ),
            }
        )
    duplicates.sort(key=lambda group: (group["locations"][0], group["hash"]))

    artifacts = sorted(artifact_map.values(), key=lambda item: item["id"])
    by_kind = {kind: 0 for kind in ARTIFACT_KINDS}
    for artifact in artifacts:
        by_kind[artifact["kind"]] = by_kind.get(artifact["kind"], 0) + 1
    total_bytes = sum(artifact["bytes"] for artifact in artifacts)
    summary = {
        "artifacts": len(artifacts),
        "bytes": total_bytes,
        "total_bytes": total_bytes,
        "by_kind": by_kind,
        "relationships": len(relationships),
        "duplicates": len(duplicates),
        "duplicate_groups": len(duplicates),
        "broken_refs": len(broken_refs),
        "skipped": len(skipped),
        "errors": len(errors),
    }
    return {
        "schema": "kiwari.instruction-inventory.v1",
        "version": 1,
        "root": ".",
        "git_repository": os.path.lexists(os.path.join(root_real, ".git")),
        "artifacts": artifacts,
        "relationships": relationships,
        "duplicates": duplicates,
        "broken_refs": broken_refs,
        "skipped": skipped,
        "errors": errors,
        "summary": summary,
    }


def render_text(data):
    lines = ["Instruction inventory", ""]
    summary = data["summary"]
    lines.append(f"Artifacts: {summary['artifacts']} ({summary['bytes']} bytes)")
    for kind in ARTIFACT_KINDS:
        items = [item for item in data["artifacts"] if item["kind"] == kind]
        if not items:
            continue
        lines.append("")
        lines.append(f"{kind} ({len(items)}):")
        for item in items:
            size = item["bytes"]
            location = item["location"]
            details = []
            if item.get("line") is not None and kind == "pipeline_prompt":
                details.append(f"line {item['line']}")
            if item.get("description") and kind == "skill":
                details.append(item["description"])
            suffix = f"  ({'; '.join(details)})" if details else ""
            lines.append(f"  {size:7d}  {location}{suffix}")
    if data["duplicates"]:
        lines.append("")
        lines.append(f"Duplicates ({len(data['duplicates'])}):")
        for group in data["duplicates"]:
            lines.append(f"  {group['bytes']} bytes: {', '.join(group['locations'])}")
    if data["broken_refs"]:
        lines.append("")
        lines.append(f"Broken refs ({len(data['broken_refs'])}):")
        for item in data["broken_refs"]:
            lines.append(
                f"  {item['path']}:{item['line']} {item['reference']} -> {item['target']} ({item['reason']})"
            )
    if data["skipped"]:
        lines.append("")
        lines.append(f"Skipped ({len(data['skipped'])}):")
        for item in data["skipped"]:
            lines.append(f"  {item['path']} ({item['reason']})")
    if data["errors"]:
        lines.append("")
        lines.append(f"Errors ({len(data['errors'])}):")
        for item in data["errors"]:
            line = f":{item['line']}" if item.get("line") else ""
            lines.append(f"  {item['path']}{line} {item['message']}")
    return "\n".join(lines) + "\n"


def main(argv):
    try:
        options = parse_args(argv)
        if options["help"]:
            print(USAGE, end="")
            return 0
        target = options["root"] or os.getcwd()
        root = find_repo_root(target)
    except ValueError as error:
        print(f"kiwari instruction-inventory: {error}", file=sys.stderr)
        print(USAGE, end="", file=sys.stderr)
        return 2
    data = build_inventory(str(root))
    if options["format"] == "text":
        sys.stdout.write(render_text(data))
    else:
        sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
