import json
import os
import re
import subprocess
import sys
from pathlib import Path

OLD_REPO = "github:Cody-W-Tucker/dev-templates"
NEW_REPO = "github:Cody-W-Tucker/kiwari"
OLD_SLUG = "Cody-W-Tucker/dev-templates"
NEW_SLUG = "Cody-W-Tucker/kiwari"
WORKFLOWS = Path(os.environ["KIWARI_WORKFLOWS"])
POINTER = Path(os.environ["KIWARI_AGENTS_POINTER"])
SKILLS = os.environ["KIWARI_TOOL_SKILLS"]
manual = []
root = None

RENAMES = {
    "playbook-lint": ("lint", "kiwari lint", "lint"),
    "playbook-turn-check": ("turn-check", "kiwari turn-check", "turn-check"),
    "playbook-tools": ("tools", "tools", "tools"),
    "playbook-harness": ("harness", "harness", "harness"),
    "playbook-open": ("kiwari", "kiwari open", "kiwari open"),
    "playbook-agents": ("kiwari", "kiwari agents", "kiwari agents"),
    "playbook-rules": ("kiwari", "kiwari rules", "kiwari rules"),
    "playbook-skills": ("kiwari", "kiwari skills", "kiwari skills"),
    "playbook-docs": ("kiwari", "kiwari docs", "kiwari docs"),
    "playbook-roots": ("kiwari", "kiwari roots", "kiwari roots"),
    "playbook-lsp": ("kiwari", "kiwari lsp", "kiwari lsp"),
}
BINARY_MAP = {f"/bin/{old}": f"/bin/{cols[2]}" for old, cols in RENAMES.items()}
PROJECT_COMMANDS = {
    "ship": "kata submit",
    "start": "kata start",
    "finish": "kata land",
    "status": "kata status",
    "check": "kiwari check",
    "protect": "kiwari protect",
}


def fail(message, code=1):
    sys.stderr.write(f"kiwari migrate: {message}\n")
    sys.exit(code)


def run(args, check=True, cwd=None, input_text=None):
    try:
        result = subprocess.run(args, cwd=cwd or root, text=True, input=input_text, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        fail(f"{' '.join(args)} timed out.")
    if check and result.returncode != 0:
        sys.stderr.write(result.stderr or result.stdout)
        sys.exit(result.returncode)
    return result


def note(path, line, message):
    manual.append((str(path), int(line), message))


def git_files(*patterns):
    args = ["git", "ls-files", "-z"]
    if patterns:
        args += ["--", *patterns]
    return [Path(name) for name in run(args).stdout.split("\0") if name]


def read_text(path):
    try:
        return path.read_text()
    except (UnicodeDecodeError, OSError):
        return None


def write_text(path, text):
    if read_text(path) != text:
        path.write_text(text)


def lex_nix(text):
    tokens = []
    i = 0
    n = len(text)
    line = 1
    depth = 0

    def add(kind, start, end, token_line, token_depth):
        tokens.append({"kind": kind, "text": text[start:end], "start": start, "end": end, "line": token_line, "depth": token_depth})

    while i < n:
        char = text[i]
        if char == "\n":
            line += 1
            i += 1
            continue
        if char in " \t\r":
            i += 1
            continue
        if char == "#":
            j = text.find("\n", i)
            j = n if j < 0 else j
            add("comment", i, j, line, depth)
            i = j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            add("comment", i, j, line, depth)
            line += text.count("\n", i, j)
            i = j
            continue
        if char == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            add("string", i, j, line, depth)
            line += text.count("\n", i, j)
            i = j
            continue
        if text.startswith("''", i):
            j = i + 2
            while j < n:
                if text.startswith("'''", j):
                    j += 3
                    continue
                if text.startswith("''", j):
                    j += 2
                    break
                j += 1
            add("string", i, j, line, depth)
            line += text.count("\n", i, j)
            i = j
            continue
        if char.isalpha() or char == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] in "_'-"):
                j += 1
            add("ident", i, j, line, depth)
            i = j
            continue
        if char.isdigit():
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] in "._"):
                j += 1
            add("number", i, j, line, depth)
            i = j
            continue
        if char in "{}[]();=.,:":
            token_depth = depth
            if char == "}":
                depth = max(0, depth - 1)
            add("symbol", i, i + 1, line, token_depth)
            if char == "{":
                depth += 1
            i += 1
            continue
        add("symbol", i, i + 1, line, depth)
        i += 1
    return tokens


def apply_edits(text, edits):
    for start, end, replacement in sorted(edits, key=lambda item: item[0], reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


def replace_code_tokens(text, mapping):
    edits = [
        (token["start"], token["end"], mapping[token["text"]])
        for token in lex_nix(text)
        if token["kind"] == "ident" and token["text"] in mapping
    ]
    return apply_edits(text, edits)


def replace_strings(text, replacer):
    edits = []
    for token in lex_nix(text):
        if token["kind"] == "string":
            new = replacer(token["text"])
            if new != token["text"]:
                edits.append((token["start"], token["end"], new))
    return apply_edits(text, edits)


def string_value(raw):
    if raw.startswith('"') and raw.endswith('"'):
        return raw[1:-1]
    if raw.startswith("''") and raw.endswith("''"):
        return raw[2:-2]
    return raw


def is_old_repo_url(value):
    return re.match(r"^github:Cody-W-Tucker/(?:dev-templates|kiwari)(?:$|[/?])", value) is not None


def replace_repo_url(value):
    return re.sub(r"^github:Cody-W-Tucker/(?:dev-templates|kiwari)", NEW_REPO, value, count=1)


def hash_replacement(match):
    repo, tool = match.group(1), match.group(2)
    new_repo = NEW_REPO if repo.startswith("github:") else "kiwari"
    if tool in ("playbook-tools", "playbook-harness"):
        separator = " --" if match.group(0).endswith("--") else ""
        return f"{new_repo}#{RENAMES[tool][0]}{separator}"
    cols = RENAMES.get(tool)
    if cols is None:
        return match.group(0)
    command = cols[1]
    suffix = command.removeprefix("kiwari ")
    return f"{new_repo} -- {suffix}"


def replace_hash_commands(text):
    text = re.sub(
        r"(github:Cody-W-Tucker/dev-templates|playbook)#(playbook-[a-z0-9-]+)(?:\s+--(?=\s|$))?",
        hash_replacement,
        text,
    )
    text = re.sub(
        r"\b(github:Cody-W-Tucker/dev-templates|playbook)#(<[A-Za-z0-9_-]+>)",
        lambda m: (NEW_REPO if m.group(1).startswith("github:") else "kiwari") + " -- " + m.group(2),
        text,
    )
    return text


def replace_project_commands(text):
    return re.sub(
        r"\bproject\s+(" + "|".join(sorted(PROJECT_COMMANDS, key=len, reverse=True)) + r")\b",
        lambda m: PROJECT_COMMANDS[m.group(1)],
        text,
    )


def replace_nix_string_commands(raw):
    for old, cols in RENAMES.items():
        raw = re.sub(rf"(?<=\.){re.escape(old)}\b", cols[0], raw)
    raw = re.sub(r"(packages\.(?:\$\{[^}]+\}|[A-Za-z0-9_-]+)\.)project\b", r"\1kiwari", raw)
    return replace_commands(raw)


def replace_commands(text):
    text = replace_hash_commands(text)
    for old, cols in RENAMES.items():
        text = re.sub(rf"(?<![#<])\b{re.escape(old)}\b", cols[1], text)
    return replace_project_commands(text)


def transform_flake(text, path):
    tokens = [token for token in lex_nix(text) if token["kind"] != "comment"]
    if not tokens:
        return text, False, "none"
    top_open = next((i for i, t in enumerate(tokens) if t["kind"] == "symbol" and t["text"] == "{" and t["depth"] == 0), None)
    if top_open is None:
        return text, False, "none"
    inputs_block = None
    for index, token in enumerate(tokens):
        if (
            token["kind"] == "ident" and token["text"] == "inputs" and token["depth"] == 1 and index + 2 < len(tokens)
            and tokens[index + 1]["text"] == "=" and tokens[index + 2]["text"] == "{"
        ):
            close = index + 3
            while close < len(tokens) and not (tokens[close]["text"] == "}" and tokens[close]["depth"] == 2):
                close += 1
            inputs_block = (index + 2, close)
            break
    bindings = []

    def add_bindings(start, end, depth, prefixed):
        cursor = start
        for index in range(start, end + 1):
            token = tokens[index]
            if token["kind"] == "symbol" and token["text"] == ";" and token["depth"] == depth:
                indices = list(range(cursor, index + 1))
                eq = next((pos for pos in indices if tokens[pos]["text"] == "="), None)
                if eq is not None:
                    path_indices = [pos for pos in indices if pos < eq]
                    name_index = None
                    if prefixed:
                        if (
                            len(path_indices) >= 3 and tokens[path_indices[0]]["text"] == "inputs"
                            and tokens[path_indices[1]]["text"] == "." and tokens[path_indices[2]]["kind"] == "ident"
                        ):
                            name_index = path_indices[2]
                    elif path_indices and tokens[path_indices[0]]["kind"] == "ident":
                        name_index = path_indices[0]
                    if name_index is not None:
                        bindings.append({"name": tokens[name_index]["text"], "name_index": name_index, "indices": indices})
                cursor = index + 1

    if inputs_block is not None:
        add_bindings(inputs_block[0] + 1, inputs_block[1] - 1, 2, False)
    add_bindings(top_open + 1, len(tokens) - 1, 1, True)

    def old_url_edits(binding, mark_changed):
        changed = False
        for index in binding["indices"]:
            token = tokens[index]
            if token["kind"] != "string":
                continue
            value = string_value(token["text"])
            if not is_old_repo_url(value):
                continue
            new_value = replace_repo_url(value)
            if new_value != value:
                changed = True
                raw = token["text"]
                replacement = '"' + new_value + '"' if raw.startswith('"') else replace_repo_url(raw)
                edits.append((token["start"], token["end"], replacement))
        return changed

    edits = []
    changed = False
    state = "none"
    playbook_bindings = [b for b in bindings if b["name"] == "playbook"]
    kiwari_bindings = [b for b in bindings if b["name"] == "kiwari"]
    already_kiwari = any(
        tokens[i]["kind"] == "string" and is_old_repo_url(string_value(tokens[i]["text"]))
        for b in kiwari_bindings for i in b["indices"]
    )
    if playbook_bindings and kiwari_bindings:
        state = "foreign"
        note(path, tokens[playbook_bindings[0]["name_index"]]["line"], "flake declares both playbook and kiwari inputs; remove one input and rerun migrate")
    elif playbook_bindings:
        if any(old_url_edits(b, True) or any(tokens[i]["kind"] == "string" and is_old_repo_url(string_value(tokens[i]["text"])) for i in b["indices"]) for b in playbook_bindings):
            changed = True
            state = "kiwari"
            for b in playbook_bindings:
                token = tokens[b["name_index"]]
                edits.append((token["start"], token["end"], "kiwari"))
        else:
            state = "foreign"
            note(path, tokens[playbook_bindings[0]["name_index"]]["line"], "input playbook is not from dev-templates; left unchanged")
    else:
        for b in kiwari_bindings:
            if old_url_edits(b, True):
                changed = True
        if already_kiwari:
            state = "kiwari"
    rename_bare = changed or (already_kiwari and not playbook_bindings)
    name_indices = {b["name_index"] for b in playbook_bindings}
    other_indices = {i for b in bindings if b["name"] not in ("playbook", "kiwari") for i in b["indices"]}
    for b in bindings:
        if b["name"] in ("playbook", "kiwari"):
            continue
        for index in b["indices"]:
            token = tokens[index]
            if token["kind"] == "string" and is_old_repo_url(string_value(token["text"])):
                note(path, token["line"], f"input {b['name']} uses dev-templates; left unchanged")
    for index, token in enumerate(tokens):
        if token["kind"] != "ident" or token["text"] != "playbook":
            continue
        if index in name_indices:
            continue
        is_nested_follow = (
            index + 2 < len(tokens) and tokens[index + 1]["text"] == "."
            and tokens[index + 2]["kind"] == "ident" and tokens[index + 2]["text"] == "follows"
        )
        if index in other_indices or is_nested_follow:
            lines = text.splitlines()
            line_text = lines[token["line"] - 1].strip() if token["line"] - 1 < len(lines) else ""
            note(path, token["line"], f"check input follow left side: {line_text}")
            continue
        if rename_bare:
            edits.append((token["start"], token["end"], "kiwari"))
    new_text = apply_edits(text, edits)
    if rename_bare:
        new_text = re.sub(r'(\bfollows\s*=\s*)"playbook((?:/[^"]*)?)"', r'\1"kiwari\2"', new_text)

        def flake_strings(raw):
            raw = re.sub(r"\binputs\.playbook\b", "inputs.kiwari", raw)
            return re.sub(r"\bplaybook\.(packages|lib|nixosModules|homeManagerModules|turnCheck|workaround[A-Za-z]*)\b", r"kiwari.\1", raw)

        new_text = replace_strings(new_text, flake_strings)
    return new_text, changed, state


def transform_nix(text, is_flake, rewrite_input=True):
    if not rewrite_input:
        return text
    text = re.sub(r"\bprograms\.playbook\b", "programs.kiwari", text)
    text = re.sub(r"\bplaybook\.needs\b", "kintsugi.needs", text)
    for option in ("workarounds", "today", "interactiveContext"):
        text = re.sub(rf"\bplaybook\.{option}\b", f"kiwari.{option}", text)
    if rewrite_input:
        text = re.sub(r"\binputs\.playbook\b", "inputs.kiwari", text)
    text = text.replace("home.packages.project", "home.packages.kiwari")
    if not is_flake and rewrite_input:
        text = re.sub(r"(?m)^(\s*)playbook\s*=\s*\{", r"\1kiwari = {", text)
        text = re.sub(r"\bplaybook\.", "kiwari.", text)
    for old, new in BINARY_MAP.items():
        text = text.replace(old, new)
    if is_flake and rewrite_input:
        text = re.sub(r"inherit\s*\(((?:self\.)?inputs\.kiwari\.packages\.[^)]+)\)\s*project\s*;", r"project = \1.kiwari;", text)
        text = re.sub(r"(inherit\s*\([^)]*\)\s*[^;]*?)\bproject\b", r"\1kiwari", text)
        text = re.sub(r"(?m)^(\s*)project(\s*)$", r"\1kiwari\2", text)
        text = re.sub(r"(with\s+[^\s;\[]+;\s*\[[^\]]*?)\bproject\b", r"\1kiwari", text)
    text = re.sub(r"(packages\.(?:\$\{[^}]+\}|[A-Za-z0-9_-]+)\.)(?:prettier|nixperf)\b", r"\1tools", text)
    text = re.sub(r"(packages\.(?:\$\{[^}]+\}|[A-Za-z0-9_-]+)\.)project\b", r"\1kiwari", text)
    code_map = {old: cols[0] for old, cols in RENAMES.items()}
    if not is_flake and rewrite_input:
        code_map["playbook"] = "kiwari"
    text = replace_code_tokens(text, code_map)
    return replace_strings(text, replace_nix_string_commands)


def replace_agents_section(text):
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if re.match(r"^## Playbook\s*$", line.rstrip("\n"))), None)
    if start is None:
        return text
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^## ", lines[i])), len(lines))
    pointer = POINTER.read_text()
    if pointer and not pointer.endswith("\n"):
        pointer += "\n"
    if end < len(lines) and not pointer.endswith("\n\n"):
        pointer += "\n"
    return "".join(lines[:start]) + pointer + "".join(lines[end:])


def transform_package_json(text, path):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        note(path, 1, "package.json is not valid JSON; left unchanged")
        return text
    if not isinstance(data, dict):
        note(path, 1, "package.json is not a JSON object; left unchanged")
        return text
    scripts = data.get("scripts")
    if not isinstance(scripts, dict):
        return text
    changed = {}
    originals = {}
    for key, value in scripts.items():
        if isinstance(value, str):
            new = replace_commands(value)
            if new != value:
                changed[key] = new
                originals[key] = value
    if not changed:
        return text
    spans = _script_value_spans(text)
    if spans is None:
        note(path, 1, "package.json scripts could not be edited safely in place; left unchanged")
        return text
    edits = []
    seen = set()
    for key, start, end in spans:
        if key not in changed:
            continue
        if key in seen:
            note(path, 1, "package.json scripts could not be edited safely in place; left unchanged")
            return text
        seen.add(key)
        try:
            raw_value = json.loads(text[start:end])
        except json.JSONDecodeError:
            note(path, 1, "package.json scripts could not be edited safely in place; left unchanged")
            return text
        if raw_value != originals[key]:
            note(path, 1, "package.json scripts could not be edited safely in place; left unchanged")
            return text
        edits.append((start, end, json.dumps(changed[key], ensure_ascii=False)))
    if seen != set(changed):
        note(path, 1, "package.json scripts could not be edited safely in place; left unchanged")
        return text
    return apply_edits(text, edits)


def _json_string_end(text, start):
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == '"':
            return i + 1
        i += 1
    return None


def _skip_json_value(text, i):
    if text[i] == '"':
        return _json_string_end(text, i)
    if text[i] in "{[":
        depth = 0
        while i < len(text):
            char = text[i]
            if char == '"':
                end = _json_string_end(text, i)
                if end is None:
                    return None
                i = end
                continue
            if char in "{[":
                depth += 1
            elif char in "}]":
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        return None
    while i < len(text) and text[i] not in ",}] \t\r\n":
        i += 1
    return i


def _script_value_spans(text):
    def skip_ws(i):
        while i < len(text) and text[i] in " \t\r\n":
            i += 1
        return i

    i = 0
    while i < len(text):
        if text[i] != '"':
            i += 1
            continue
        end = _json_string_end(text, i)
        if end is None:
            return None
        try:
            key = json.loads(text[i:end])
        except json.JSONDecodeError:
            return None
        j = skip_ws(end)
        if key == "scripts" and j < len(text) and text[j] == ":":
            j = skip_ws(j + 1)
            if j >= len(text) or text[j] != "{":
                return None
            i = j + 1
            break
        i = end
    else:
        return None
    spans = []
    while True:
        i = skip_ws(i)
        while i < len(text) and text[i] == ",":
            i = skip_ws(i + 1)
        if i >= len(text):
            return None
        if text[i] == "}":
            return spans
        if text[i] != '"':
            return None
        kend = _json_string_end(text, i)
        if kend is None:
            return None
        try:
            key = json.loads(text[i:kend])
        except json.JSONDecodeError:
            return None
        j = skip_ws(kend)
        if j >= len(text) or text[j] != ":":
            return None
        j = skip_ws(j + 1)
        if j >= len(text):
            return None
        if text[j] == '"':
            vend = _json_string_end(text, j)
            if vend is None:
                return None
            spans.append((key, j, vend))
        else:
            vend = _skip_json_value(text, j)
            if vend is None:
                return None
        i = vend


def is_shell_script(path, text):
    if path.suffix in (".sh", ".bash"):
        return True
    first = text.splitlines()[0] if text.splitlines() else ""
    return first.startswith("#!") and ("sh" in first or "bash" in first)


def verify_exception():
    protection = root / "checks/protection.yml"
    if not protection.is_file():
        return False
    result = run(["yq", "-o=json", ".", str(protection)], check=False)
    if result.returncode != 0:
        return bool(re.search(r"(?m)^\s+verify\s*:", read_text(protection) or ""))
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and isinstance(data.get("exceptions"), dict) and "verify" in data["exceptions"]


def workflow_uses(name):
    return re.compile(rf"uses:\s*Cody-W-Tucker/dev-templates/\.github/workflows/{name}\.yml@[0-9a-fA-F]{{40}}")


def recognized_workflow(text):
    result = run(["yq", "--header-preprocess=false", "-o=json", ".", "-"], check=False, input_text=text)
    if result.returncode != 0:
        return None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or set(data) - {"name", "on", "permissions", "jobs"}:
        return None
    on = data.get("on")
    if not isinstance(on, dict) or set(on) - {"pull_request", "push"}:
        return None
    for config in on.values():
        if config is not None and (not isinstance(config, dict) or set(config) - {"types", "branches"}):
            return None
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or set(jobs) - {"pr-gate", "verify"} or "pr-gate" not in jobs:
        return None
    pr_gate = jobs["pr-gate"]
    if not isinstance(pr_gate, dict) or set(pr_gate) - {"name", "if", "uses", "permissions"}:
        return None
    if not isinstance(pr_gate.get("uses"), str) or not workflow_uses("pr-gate").search(f"uses: {pr_gate['uses']}"):
        return None
    if "verify" in jobs:
        verify = jobs["verify"]
        if not isinstance(verify, dict) or set(verify) - {"name", "if", "uses", "permissions", "concurrency"}:
            return None
        if not isinstance(verify.get("uses"), str) or not workflow_uses("verify").search(f"uses: {verify['uses']}"):
            return None
    elif not verify_exception():
        return None
    template = workflow_template_data()
    if template is None or not workflow_matches(data, template):
        return None
    return "verify" not in jobs


def workflow_template_data():
    text = (WORKFLOWS / "pr-workflow.yml").read_text().replace("__SHA__", "0" * 40)
    result = run(["yq", "--header-preprocess=false", "-o=json", ".", "-"], check=False, input_text=text)
    if result.returncode != 0:
        return None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def normalize_workflow_value(value):
    if isinstance(value, str):
        value = value.replace("Playbook PR gate", "Kiwari PR gate")
        value = value.replace("Playbook CI", "Kiwari CI")
        value = value.replace("Playbook PR", "Kiwari PR")
        value = value.replace("playbook-verify-", "kiwari-verify-")
        value = value.replace(OLD_SLUG, NEW_SLUG)
        return re.sub(r"[0-9a-fA-F]{40}", "0" * 40, value)
    if isinstance(value, list):
        return [normalize_workflow_value(item) for item in value]
    if isinstance(value, dict):
        return {key: normalize_workflow_value(item) for key, item in value.items()}
    return value


def workflow_matches(old, template):
    if isinstance(old, dict) and isinstance(template, dict):
        return all(key in template and workflow_matches(item, template[key]) for key, item in old.items())
    return normalize_workflow_value(old) == normalize_workflow_value(template)


def compute_workflow_plan(sha, record):
    workflows = root / ".github/workflows"
    old_pr = workflows / "playbook-pr.yml"
    new_pr = workflows / "kiwari-pr.yml"
    writes = {}
    renames = []
    if old_pr.exists() and new_pr.exists():
        if record:
            note(old_pr, 1, "both .github/workflows/playbook-pr.yml and kiwari-pr.yml exist; merge them by hand")
    elif old_pr.exists():
        text = read_text(old_pr)
        if text is None:
            if record:
                note(old_pr, 1, "workflow could not be read; left unchanged")
        else:
            recognized = recognized_workflow(text)
            renames.append((old_pr, new_pr))
            if recognized is not None:
                writes[new_pr] = render_workflow(sha, recognized)
            else:
                writes[new_pr] = fallback_workflow(text, sha)
                if record:
                    note(new_pr, 1, "workflow differs from a generated caller; only names and addresses were replaced")
    if workflows.is_dir():
        for path in sorted(workflows.glob("*.yml")) + sorted(workflows.glob("*.yaml")):
            if renames and path in (old_pr, new_pr):
                continue
            text = read_text(path)
            if not text or (OLD_SLUG not in text and NEW_SLUG not in text):
                continue
            updated = text.replace(OLD_SLUG, NEW_SLUG)
            updated = re.sub(r"(Cody-W-Tucker/kiwari/\.github/workflows/[^@\s]+@)[0-9a-fA-F]{40}", rf"\g<1>{sha}", updated)
            if "kiwari/.github/workflows/protection.yml" in updated:
                updated = re.sub(r"(?m)^(\s*revision:\s*)[0-9a-fA-F]{40}\s*$", rf"\g<1>{sha}", updated)
            if updated != text:
                writes[path] = updated
    return writes, renames


def render_workflow(sha, drop_verify):
    text = (WORKFLOWS / "pr-workflow.yml").read_text().replace("__SHA__", sha)
    if not drop_verify:
        return text
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if re.match(r"^  verify:\s*$", line)), None)
    if start is None:
        return text
    end = next(
        (i for i in range(start + 1, len(lines)) if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[i]) or re.match(r"^[^ \t\n]", lines[i])),
        len(lines),
    )
    return "".join(lines[:start] + lines[end:])


def fallback_workflow(text, sha):
    text = re.sub(r"\bPlaybook PR gate\b", "Kiwari PR gate", text)
    text = re.sub(r"\bPlaybook CI\b", "Kiwari CI", text)
    text = re.sub(r"\bPlaybook PR\b", "Kiwari PR", text)
    text = text.replace("playbook-verify-", "kiwari-verify-")
    text = text.replace(OLD_SLUG, NEW_SLUG)
    return re.sub(r"(Cody-W-Tucker/kiwari/\.github/workflows/[^@\s]+@)[0-9a-fA-F]{40}", rf"\g<1>{sha}", text)


def locked_sha():
    lock = root / "flake.lock"
    lock_text = read_text(lock)
    if lock_text is None:
        return ""
    try:
        data = json.loads(lock_text)
        nodes = data.get("nodes", {})
        root_node = nodes.get(str(data.get("root", "root")), {})
        target = root_node.get("inputs", {}).get("kiwari")
        node = nodes
        if isinstance(target, list):
            for part in target:
                node = node.get(part, {}) if isinstance(node, dict) else {}
        elif isinstance(target, str):
            node = nodes.get(target, {})
        else:
            node = {}
        return node.get("locked", {}).get("rev", "") if isinstance(node, dict) else ""
    except (json.JSONDecodeError, KeyError, TypeError):
        return ""


OLD_COMMAND_RE = re.compile(
    r"/bin/project\b|#project\b|\bproject\s+(?:--\s+)?(?:init|new|eval|check|protect|start|stack|sprint|ship|status|finish|remove|guide|[A-Za-z0-9_-]+-workflow)\b"
)


def scan_remaining_mentions():
    items = []
    for path in git_files():
        if path.is_symlink() or not path.is_file():
            continue
        text = read_text(path)
        if not text:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if OLD_SLUG in line or re.search(r"playbook", line, re.IGNORECASE) or OLD_COMMAND_RE.search(line):
                items.append((str(path), number, line.strip()))
    return items


def report(outcome):
    migrated = outcome == "migrated"
    if outcome == "foreign":
        print("Left unchanged: the playbook input is not from Kiwari.")
    elif migrated:
        print("Migrated the mechanical Kiwari rename. Changes are left staged in the working tree.")
    elif manual:
        print("Automatic migration is complete; no changes were written. Manual work remains below.")
    else:
        print("Already moved to Kiwari; nothing to migrate.")
    if manual:
        print("\nManual work:")
        for path, line, message in sorted(manual):
            print(f"  {path}:{line}: {message}")
    elif migrated:
        print("\nManual work: none.")
    remaining = scan_remaining_mentions()
    if remaining:
        print("\nRemaining playbook mentions:")
        for path, line, text in remaining:
            print(f"  {path}:{line}: {text}")
    else:
        print("\nRemaining playbook mentions: none.")
    if migrated:
        print(
            "\nNext steps:\n"
            "1. Review the changes and the manual items above, then commit them.\n"
            "2. Submit with `kata submit \"<what changed>\"` and let the No Mistakes pipeline run.\n"
            "3. Once the new checks have passed on the PR head, run `kiwari protect --apply` once (add `--team` for a team repository) so protection requires the new check names.\n"
            "4. Land the PR with `kata land` on that same head."
        )


def main():
    global root
    if len(sys.argv) > 1:
        if len(sys.argv) == 2 and sys.argv[1] in ("--help", "-h"):
            print("Usage: kiwari migrate")
            return 0
        fail("kiwari migrate takes no arguments.", 2)
    try:
        probe = subprocess.run(["git", "rev-parse", "--show-toplevel"], text=True, capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        fail("git rev-parse timed out.")
    if probe.returncode != 0:
        fail("run it inside the project's Git repository.", 2)
    root = Path(probe.stdout.strip())
    os.chdir(root)

    planned = {}
    renames = []

    def plan(path, new_text):
        if read_text(path) != new_text:
            planned[path] = new_text

    flake = root / "flake.nix"
    input_changed = False
    input_state = "none"
    flake_text = read_text(flake) if flake.is_file() else None
    if flake_text is not None:
        flake_text, input_changed, input_state = transform_flake(flake_text, flake)
    if input_state == "foreign":
        report("foreign")
        return 0
    for path in git_files("*.nix"):
        if path.is_symlink() or not path.is_file():
            continue
        text = read_text(path)
        if text is None:
            continue
        is_flake = path.resolve() == flake.resolve()
        if is_flake and flake_text is not None:
            text = flake_text
        plan(path, transform_nix(text, is_flake, input_state != "foreign"))

    old_checks = root / "checks/playbook.yml"
    new_checks = root / "checks/kiwari.yml"
    if old_checks.exists() and new_checks.exists():
        note(old_checks, 1, "both checks/playbook.yml and checks/kiwari.yml exist; merge them by hand")
    elif old_checks.exists():
        checks_text = read_text(old_checks)
        if checks_text is None:
            note(old_checks, 1, "checks file could not be read; left unchanged")
        else:
            renames.append((old_checks, new_checks))
            plan(new_checks, re.sub(r"(?m)^(\s+)playbook:", r"\1kiwari:", checks_text))
    elif new_checks.exists():
        checks_text = read_text(new_checks)
        if checks_text is None:
            note(new_checks, 1, "checks file could not be read; left unchanged")
        else:
            plan(new_checks, re.sub(r"(?m)^(\s+)playbook:", r"\1kiwari:", checks_text))

    tracked = git_files()
    for path in tracked:
        if path.is_symlink() or not path.is_file():
            continue
        text = read_text(path)
        if text is None:
            continue
        if path.name in ("AGENTS.md", "CLAUDE.md"):
            plan(path, replace_commands(replace_agents_section(text)))
        elif str(path) in (".no-mistakes.yaml", ".ratchet/checks.yaml"):
            plan(path, replace_commands(text).replace("checks/playbook.yml", "checks/kiwari.yml"))
        elif path.suffix == ".nix":
            continue
        elif is_shell_script(path, text):
            plan(path, replace_commands(text))
    package_json = root / "package.json"
    if package_json.is_file() and not package_json.is_symlink():
        package_text = read_text(package_json)
        if package_text is None:
            note(package_json, 1, "package.json could not be read; left unchanged")
        else:
            plan(package_json, transform_package_json(package_text, package_json))

    workflows = root / ".github/workflows"
    old_pr = workflows / "playbook-pr.yml"
    new_pr = workflows / "kiwari-pr.yml"
    workflow_writes = {}
    workflow_renames = []
    planned_sha = locked_sha()
    if planned_sha:
        workflow_writes, workflow_renames = compute_workflow_plan(planned_sha, not input_changed)
    elif workflows.is_dir():
        for path in sorted(workflows.glob("*.yml")) + sorted(workflows.glob("*.yaml")):
            text = read_text(path)
            if text and (OLD_SLUG in text or NEW_SLUG in text):
                if not input_changed:
                    note(path, 1, "no locked kiwari revision found; update workflow pins by hand")
    if not planned and not renames and not workflow_writes and not workflow_renames:
        report("already")
        return 0

    if run(["git", "status", "--porcelain"]).stdout.strip():
        fail("the working tree is not clean; commit or stash changes first.")

    for old_path, new_path in renames:
        run(["git", "mv", str(old_path), str(new_path)])
    for path, new_text in planned.items():
        write_text(path, new_text)
    if input_changed:
        print("Updated flake.nix Kiwari input.")
        result = run(["nix", "flake", "lock"], check=False)
        if result.returncode != 0:
            note(flake, 1, "nix flake lock failed; update the new kiwari input by hand")
            sys.stderr.write(result.stderr or result.stdout)

    sha = locked_sha()
    if input_changed and sha:
        workflow_writes, workflow_renames = compute_workflow_plan(sha, True)
    elif not sha and input_changed and workflows.is_dir():
        for path in sorted(workflows.glob("*.yml")) + sorted(workflows.glob("*.yaml")):
            text = read_text(path)
            if text and (OLD_SLUG in text or NEW_SLUG in text):
                note(path, 1, "no locked kiwari revision found; update workflow pins by hand")
    for old_path, new_path in workflow_renames:
        run(["git", "mv", str(old_path), str(new_path)])
    for path, new_text in workflow_writes.items():
        write_text(path, new_text)

    result = run([SKILLS], check=False)
    if result.returncode != 0:
        note(root, 1, "skills relink failed; relink skills by hand")
        sys.stderr.write(result.stderr or result.stdout)
    run(["git", "add", "-A"])
    report("migrated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
