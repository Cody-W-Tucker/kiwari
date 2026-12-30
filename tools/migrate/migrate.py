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


def fail(message, code=1):
    sys.stderr.write(f"kiwari migrate: {message}\n")
    sys.exit(code)


def run(args, check=True, cwd=None, input_text=None):
    try:
        result = subprocess.run(
            args,
            cwd=cwd or root,
            text=True,
            input=input_text,
            capture_output=True,
            timeout=300,
        )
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
    out = run(args).stdout
    return [Path(name) for name in out.split("\0") if name]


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
        tokens.append(
            {
                "kind": kind,
                "text": text[start:end],
                "start": start,
                "end": end,
                "line": token_line,
                "depth": token_depth,
            }
        )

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
    edits = sorted(edits, key=lambda item: item[0], reverse=True)
    for start, end, replacement in edits:
        text = text[:start] + replacement + text[end:]
    return text


def replace_code_tokens(text, mapping):
    edits = []
    for token in lex_nix(text):
        if token["kind"] == "ident" and token["text"] in mapping:
            edits.append((token["start"], token["end"], mapping[token["text"]]))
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
    return (
        re.match(r"^github:Cody-W-Tucker/(?:dev-templates|kiwari)(?:$|[/?])", value)
        is not None
    )


def replace_repo_url(value):
    return re.sub(
        r"^github:Cody-W-Tucker/(?:dev-templates|kiwari)",
        NEW_REPO,
        value,
        count=1,
    )


def transform_flake(path):
    text = path.read_text()
    tokens = [token for token in lex_nix(text) if token["kind"] != "comment"]
    if not tokens:
        return text, False, False, "none"
    top_open = next(
        (
            index
            for index, token in enumerate(tokens)
            if token["kind"] == "symbol" and token["text"] == "{" and token["depth"] == 0
        ),
        None,
    )
    if top_open is None:
        return text, False, False, "none"
    inputs_block = None
    for index, token in enumerate(tokens):
        if (
            token["kind"] == "ident"
            and token["text"] == "inputs"
            and token["depth"] == 1
            and index + 2 < len(tokens)
            and tokens[index + 1]["kind"] == "symbol"
            and tokens[index + 1]["text"] == "="
            and tokens[index + 2]["kind"] == "symbol"
            and tokens[index + 2]["text"] == "{"
        ):
            close = index + 3
            while close < len(tokens) and not (
                tokens[close]["kind"] == "symbol"
                and tokens[close]["text"] == "}"
                and tokens[close]["depth"] == 2
            ):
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
                eq = next(
                    (
                        pos
                        for pos in indices
                        if tokens[pos]["kind"] == "symbol" and tokens[pos]["text"] == "="
                    ),
                    None,
                )
                if eq is not None:
                    path_indices = [pos for pos in indices if pos < eq]
                    name_index = None
                    if prefixed:
                        if (
                            len(path_indices) >= 3
                            and tokens[path_indices[0]]["kind"] == "ident"
                            and tokens[path_indices[0]]["text"] == "inputs"
                            and tokens[path_indices[1]]["text"] == "."
                            and tokens[path_indices[2]]["kind"] == "ident"
                        ):
                            name_index = path_indices[2]
                    elif path_indices and tokens[path_indices[0]]["kind"] == "ident":
                        name_index = path_indices[0]
                    if name_index is not None:
                        bindings.append(
                            {
                                "name": tokens[name_index]["text"],
                                "name_index": name_index,
                                "indices": indices,
                            }
                        )
                cursor = index + 1

    if inputs_block is not None:
        add_bindings(inputs_block[0] + 1, inputs_block[1] - 1, 2, False)
    add_bindings(top_open + 1, len(tokens) - 1, 1, True)

    playbook_bindings = [binding for binding in bindings if binding["name"] == "playbook"]
    migrated = False
    input_state = "none"
    edits = []
    playbook_name_indices = {binding["name_index"] for binding in playbook_bindings}
    other_input_indices = set()
    for binding in bindings:
        if binding["name"] != "playbook":
            other_input_indices.update(binding["indices"])
    if playbook_bindings:
        urls = []
        for binding in playbook_bindings:
            for index in binding["indices"]:
                token = tokens[index]
                if token["kind"] == "string":
                    urls.append((index, string_value(token["text"])))
        old_urls = [(index, value) for index, value in urls if is_old_repo_url(value)]
        if old_urls:
            migrated = True
            input_state = "kiwari"
            for index, value in old_urls:
                token = tokens[index]
                raw = token["text"]
                if raw.startswith('"'):
                    new_raw = '"' + replace_repo_url(value) + '"'
                else:
                    new_raw = replace_repo_url(raw)
                edits.append((token["start"], token["end"], new_raw))
        else:
            input_state = "foreign"
            token = tokens[playbook_bindings[0]["name_index"]]
            note(path, token["line"], "input playbook is not from dev-templates; left unchanged")

    kiwari_bindings = [binding for binding in bindings if binding["name"] == "kiwari"]
    already_kiwari = False
    for binding in kiwari_bindings:
        for index in binding["indices"]:
            token = tokens[index]
            if token["kind"] == "string" and is_old_repo_url(string_value(token["text"])):
                already_kiwari = True
                value = string_value(token["text"])
                new_value = replace_repo_url(value)
                if new_value != value:
                    migrated = True
                    raw = token["text"]
                    if raw.startswith('"'):
                        edits.append((token["start"], token["end"], '"' + new_value + '"'))
                    else:
                        edits.append((token["start"], token["end"], replace_repo_url(raw)))
    if already_kiwari and not playbook_bindings:
        input_state = "kiwari"
    rename_bare = migrated or already_kiwari

    for binding in bindings:
        if binding["name"] in ("playbook", "kiwari"):
            continue
        for index in binding["indices"]:
            token = tokens[index]
            if token["kind"] == "string" and is_old_repo_url(string_value(token["text"])):
                note(path, token["line"], f"input {binding['name']} uses dev-templates; left unchanged")

    protected = set()
    for index, token in enumerate(tokens):
        if token["kind"] != "ident" or token["text"] != "playbook":
            continue
        if index in playbook_name_indices:
            if migrated:
                edits.append((token["start"], token["end"], "kiwari"))
            continue
        is_nested_follow = (
            index + 2 < len(tokens)
            and tokens[index + 1]["kind"] == "symbol"
            and tokens[index + 1]["text"] == "."
            and tokens[index + 2]["kind"] == "ident"
            and tokens[index + 2]["text"] == "follows"
        )
        if index in other_input_indices or is_nested_follow:
            protected.add(index)
            lines = text.splitlines()
            line_text = lines[token["line"] - 1].strip() if token["line"] - 1 < len(lines) else ""
            note(path, token["line"], f"check input follow left side: {line_text}")
            continue
        if rename_bare:
            edits.append((token["start"], token["end"], "kiwari"))

    text = apply_edits(text, edits)
    if rename_bare:
        text = re.sub(r'(\bfollows\s*=\s*)"playbook((?:/[^"]*)?)"', r'\1"kiwari\2"', text)

        def flake_strings(raw):
            raw = re.sub(r"\binputs\.playbook\b", "inputs.kiwari", raw)
            raw = re.sub(
                r"\bplaybook\.(packages|lib|nixosModules|homeManagerModules|turnCheck|workaround[A-Za-z]*)\b",
                r"kiwari.\1",
                raw,
            )
            return raw

        text = replace_strings(text, flake_strings)
    return text, migrated, migrated, input_state


NIX_CODE_PACKAGE_MAP = {
    "playbook-lint": "lint",
    "playbook-turn-check": "turn-check",
    "playbook-tools": "tools",
    "playbook-harness": "harness",
    "playbook-open": "kiwari",
    "playbook-agents": "kiwari",
    "playbook-rules": "kiwari",
    "playbook-skills": "kiwari",
    "playbook-docs": "kiwari",
    "playbook-roots": "kiwari",
    "playbook-lsp": "kiwari",
    "playbook-fit": "kiwari",
    "playbook-doctor": "kiwari",
    "playbook-comments": "kiwari",
    "playbook-integrations": "kiwari",
    "playbook-inventory": "kiwari",
    "playbook-lessons": "kiwari",
}

BINARY_MAP = {
    "/bin/playbook-lint": "/bin/lint",
    "/bin/playbook-turn-check": "/bin/turn-check",
    "/bin/playbook-open": "/bin/kiwari open",
    "/bin/playbook-agents": "/bin/kiwari agents",
    "/bin/playbook-rules": "/bin/kiwari rules",
    "/bin/playbook-skills": "/bin/kiwari skills",
    "/bin/playbook-docs": "/bin/kiwari docs",
    "/bin/playbook-roots": "/bin/kiwari roots",
    "/bin/playbook-lsp": "/bin/kiwari lsp",
    "/bin/playbook-fit": "/bin/kiwari fit",
    "/bin/playbook-doctor": "/bin/kiwari doctor",
    "/bin/playbook-comments": "/bin/kiwari comments",
    "/bin/playbook-integrations": "/bin/kiwari integrations",
    "/bin/playbook-inventory": "/bin/kiwari inventory",
    "/bin/playbook-lessons": "/bin/kiwari lessons",
    "/bin/project": "/bin/kiwari",
}

PROJECT_COMMANDS = {
    "ship": "kata submit",
    "start": "kata start",
    "finish": "kata land",
    "remove": "kata remove",
    "sprint": "kata epic",
    "status": "kata status",
    "guide": "kata guide",
    "stack": "kata stack",
    "check": "kiwari check",
    "eval": "kiwari eval",
    "init": "kiwari init",
    "new": "kiwari new",
    "protect": "kiwari protect",
    "pr-workflow": "kiwari pr-workflow",
    "audit-workflow": "kiwari audit-workflow",
    "update-workflow": "kiwari update-workflow",
    "docs-workflow": "kiwari docs-workflow",
}

TOOL_NAMES = {
    "playbook-agents": "agents",
    "playbook-rules": "rules",
    "playbook-skills": "skills",
    "playbook-docs": "docs",
    "playbook-roots": "roots",
    "playbook-lint": "lint",
    "playbook-turn-check": "turn-check",
    "playbook-open": "open",
    "playbook-lsp": "lsp",
    "playbook-fit": "fit",
    "playbook-doctor": "doctor",
    "playbook-comments": "comments",
    "playbook-integrations": "integrations",
    "playbook-inventory": "inventory",
    "playbook-lessons": "lessons",
    "project": "",
}


def replace_project_commands(text):
    def replace(match):
        command = match.group(1)
        return PROJECT_COMMANDS[command]

    return re.sub(
        r"\bproject\s+(" + "|".join(sorted(PROJECT_COMMANDS, key=len, reverse=True)) + r")\b",
        replace,
        text,
    )


def replace_hash_commands(text):
    text = re.sub(
        r"(github:Cody-W-Tucker/dev-templates|playbook)#(playbook-[a-z0-9-]+|project)(?:\s+--(?=\s|$))?",
        replace_hash,
        text,
    )
    text = re.sub(
        r"\b(github:Cody-W-Tucker/dev-templates|playbook)#(<[A-Za-z0-9_-]+>)",
        lambda m: ("github:Cody-W-Tucker/kiwari" if m.group(1).startswith("github:") else "kiwari")
        + " -- "
        + m.group(2),
        text,
    )
    return text


def replace_hash(match):
    repo = match.group(1)
    tool = match.group(2)
    new_repo = "github:Cody-W-Tucker/kiwari" if repo.startswith("github:") else "kiwari"
    if tool in ("playbook-tools", "playbook-harness"):
        separator = " --" if match.group(0).endswith("--") else ""
        return f"{new_repo}#{NIX_CODE_PACKAGE_MAP[tool]}{separator}"
    mapped = TOOL_NAMES.get(tool)
    if mapped is None:
        return match.group(0)
    if tool == "project":
        return f"{new_repo} --"
    return f"{new_repo} -- {mapped}"


def replace_nix_commands(text):
    text = replace_hash_commands(text)
    text = text.replace("playbook-lint", "lint")
    text = text.replace("playbook-turn-check", "turn-check")
    text = text.replace("playbook-tools", "tools")
    text = text.replace("playbook-harness", "harness")
    for old, tool in TOOL_NAMES.items():
        if old in ("playbook-lint", "playbook-turn-check", "playbook-tools", "project"):
            continue
        text = re.sub(rf"\b{re.escape(old)}\b", f"kiwari {tool}", text)
    text = replace_project_commands(text)
    return text


def replace_user_commands(text):
    text = replace_hash_commands(text)
    for old, tool in TOOL_NAMES.items():
        if old == "project":
            continue
        text = re.sub(rf"\b{re.escape(old)}\b", f"kiwari {tool}", text)
    text = replace_project_commands(text)
    return text


def transform_nix(text, is_flake, rewrite_input=True):
    text = re.sub(r"\bprograms\.playbook\b", "programs.kiwari", text)
    text = re.sub(r"\bplaybook\.needs\b", "kintsugi.needs", text)
    text = re.sub(r"\bplaybook\.workarounds\b", "kiwari.workarounds", text)
    text = re.sub(r"\bplaybook\.today\b", "kiwari.today", text)
    text = re.sub(r"\bplaybook\.interactiveContext\b", "kiwari.interactiveContext", text)
    if rewrite_input:
        text = re.sub(r"\binputs\.playbook\b", "inputs.kiwari", text)
    text = text.replace("home.packages.project", "home.packages.kiwari")
    if not is_flake and rewrite_input:
        text = re.sub(r"(?m)^(\s*)playbook\s*=\s*\{", r"\1kiwari = {", text)
        text = re.sub(r"\bplaybook\.", "kiwari.", text)
    for old, new in BINARY_MAP.items():
        text = text.replace(old, new)
    text = re.sub(r"(?<=\.)playbook-lint\b", "lint", text)
    text = re.sub(r"(?<=\.)playbook-turn-check\b", "turn-check", text)
    text = re.sub(r"(?<=\.)playbook-tools\b", "tools", text)
    text = re.sub(r"(?<=\.)playbook-open\b", "kiwari", text)
    for old in TOOL_NAMES:
        if old in ("playbook-lint", "playbook-turn-check", "playbook-tools", "playbook-open", "project"):
            continue
        text = re.sub(rf"(?<=\.){re.escape(old)}\b", "kiwari", text)
    text = re.sub(
        r"(packages\.(?:\$\{[^}]+\}|[A-Za-z0-9_-]+)\.)(?:prettier|nixperf)\b",
        r"\1tools",
        text,
    )
    text = re.sub(
        r"(packages\.(?:\$\{[^}]+\}|[A-Za-z0-9_-]+)\.)project\b",
        r"\1kiwari",
        text,
    )
    if is_flake and rewrite_input:
        text = re.sub(
            r"inherit\s*\(((?:self\.)?inputs\.kiwari\.packages\.[^)]+)\)\s*project\s*;",
            r"project = \1.kiwari;",
            text,
        )
        text = re.sub(
            r"(inherit\s*\([^)]*\)\s*[^;]*?)\bproject\b",
            r"\1kiwari",
            text,
        )
        text = re.sub(r"(?m)^(\s*)project(\s*)$", r"\1kiwari\2", text)
        text = re.sub(
            r"(with\s+[^\s;\[]+;\s*\[[^\]]*?)\bproject\b",
            r"\1kiwari",
            text,
        )
    code_map = dict(NIX_CODE_PACKAGE_MAP)
    if not is_flake and rewrite_input:
        code_map["playbook"] = "kiwari"
    text = replace_code_tokens(text, code_map)

    def qualify(match):
        prefix, variable, body, suffix = match.groups()
        body = re.sub(
            r"(?<![\w.'-])kiwari(?![\w'-])",
            f"{variable}.kiwari",
            body,
        )
        lines = []
        seen = set()
        for line in body.splitlines(keepends=True):
            item = line.strip()
            if item and re.fullmatch(r"[A-Za-z0-9_.'-]+", item):
                if item in seen:
                    continue
                seen.add(item)
            lines.append(line)
        return prefix + "".join(lines) + suffix

    text = re.sub(
        r"(\bwith\s+([A-Za-z0-9_'-]+);\s*\[)([^\]]*)(\])",
        qualify,
        text,
    )
    text = replace_strings(text, replace_nix_commands)
    return text


def has_old_commands(text):
    patterns = [
        r"\b(?:github:Cody-W-Tucker/dev-templates|playbook)#(?:playbook-[a-z0-9-]+|project)\b",
        r"\bplaybook-(?:agents|rules|skills|docs|roots|lint|turn-check|open|lsp|fit|doctor|comments|integrations|inventory|lessons|tools|harness)\b",
        r"\bproject\s+(?:ship|start|finish|remove|sprint|status|guide|stack|check|eval|init|new|protect|pr-workflow|audit-workflow|update-workflow|docs-workflow)\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def flake_input_state():
    flake = root / "flake.nix"
    if not flake.is_file():
        return "none"
    tokens = [token for token in lex_nix(read_text(flake) or "") if token["kind"] != "comment"]
    has_kiwari = False
    has_playbook_old = False
    has_playbook_foreign = False
    for index, token in enumerate(tokens):
        if token["kind"] != "ident" or token["text"] not in ("kiwari", "playbook"):
            continue
        if index + 1 >= len(tokens) or tokens[index + 1]["text"] != "=":
            continue
        depth = token["depth"]
        urls = []
        for follow in range(index + 2, len(tokens)):
            if tokens[follow]["kind"] == "symbol" and tokens[follow]["text"] == ";" and tokens[follow]["depth"] == depth:
                break
            if tokens[follow]["kind"] == "string":
                urls.append(string_value(tokens[follow]["text"]))
        if any(is_old_repo_url(url) for url in urls):
            if token["text"] == "kiwari":
                has_kiwari = True
            else:
                has_playbook_old = True
        elif token["text"] == "playbook":
            has_playbook_foreign = True
    if has_playbook_foreign and not has_playbook_old:
        return "foreign"
    if has_kiwari or has_playbook_old:
        return "kiwari"
    return "none"


def has_bare_playbook_token(text):
    return any(token["kind"] == "ident" and token["text"] == "playbook" for token in lex_nix(text))


def needs_migration():
    flake = root / "flake.nix"
    if flake.exists() and OLD_REPO in flake.read_text():
        return True
    if (root / "checks/playbook.yml").exists():
        return True
    if (root / ".github/workflows/playbook-pr.yml").exists():
        return True
    for name in ("AGENTS.md", "CLAUDE.md"):
        path = root / name
        if path.is_file() and not path.is_symlink():
            text = read_text(path)
            if text and re.search(r"(?m)^## Playbook\s*$", text):
                return True
    flake_state = flake_input_state()
    for path in git_files():
        if path.is_symlink() or not path.is_file():
            continue
        text = read_text(path)
        if not text:
            continue
        if path.suffix == ".nix" and flake_state != "foreign":
            if OLD_SLUG in text or re.search(
                r"/bin/project\b|\b(?:programs\.playbook|playbook\.(?:needs|workarounds|today|interactiveContext)|inputs\.playbook|playbook\.|home\.packages\.project|packages\.(?:\$\{[^}]+\}|[A-Za-z0-9_-]+)\.(?:prettier|nixperf|project)|playbook-(?:lint|turn-check|tools|open|agents|rules|skills|docs|roots|lsp|fit|doctor|comments|integrations|inventory|lessons|harness))\b|\bplaybook\s*=\s*\{",
                text,
                re.MULTILINE,
            ):
                return True
            if has_bare_playbook_token(text) and (flake_state == "kiwari" or str(path) != "flake.nix"):
                return True
            if str(path) == "flake.nix" and flake_state == "kiwari" and (
                re.search(r"inherit\s*\(\s*(?:self\.)?inputs\.kiwari\.packages\.[^)]+\)\s*project\s*;", text)
                or re.search(r"(?m)^(\s*)project(\s*)$", text)
                or re.search(r"with\s+[^\s;\[]+;\s*\[[^\]]*?\bproject\b", text)
            ):
                return True
        if path.name in ("AGENTS.md", "CLAUDE.md") and re.search(r"(?m)^## Playbook\s*$", text):
            return True
        if path.name in (".no-mistakes.yaml", "checks.yaml") and "checks/playbook.yml" in text:
            return True
        if str(path) == "package.json":
            try:
                scripts = json.loads(text).get("scripts")
            except (json.JSONDecodeError, AttributeError):
                scripts = None
            if isinstance(scripts, dict):
                if any(isinstance(value, str) and (OLD_SLUG in value or has_old_commands(value)) for value in scripts.values()):
                    return True
            elif OLD_SLUG in text or has_old_commands(text):
                return True
        if path.name in ("AGENTS.md", "CLAUDE.md", ".no-mistakes.yaml", "checks.yaml") or path.suffix in (".sh", ".bash") or is_shell_script(path):
            if has_old_commands(text):
                return True
        if str(path) == "checks/kiwari.yml" and re.search(r"(?m)^(\s+)playbook:", text):
            return True
        if path.suffix == ".yml" or path.suffix == ".yaml":
            if OLD_SLUG in text:
                return True
    return False


def replace_agents_section(path):
    text = path.read_text()
    lines = text.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        if re.match(r"^## Playbook\s*$", line.rstrip("\n")):
            start = index
            break
    if start is None:
        return text
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if re.match(r"^## ", lines[index]):
            end = index
            break
    pointer = POINTER.read_text()
    if pointer and not pointer.endswith("\n"):
        pointer += "\n"
    if end < len(lines) and not pointer.endswith("\n\n"):
        pointer += "\n"
    return "".join(lines[:start]) + pointer + "".join(lines[end:])


def transform_command_file(path):
    text = path.read_text()
    new = replace_user_commands(text)
    new = new.replace("checks/playbook.yml", "checks/kiwari.yml")
    write_text(path, new)


def transform_package_json(path):
    text = path.read_text()
    data = json.loads(text)
    scripts = data.get("scripts")
    changed = False
    if isinstance(scripts, dict):
        for key, value in list(scripts.items()):
            if isinstance(value, str):
                new = replace_user_commands(value)
                if new != value:
                    scripts[key] = new
                    changed = True
    if changed:
        indent = 2
        match = re.search(r"(?m)^([ \t]+)\"", text)
        if match:
            indent = match.group(1)
        trailing = "\n" if text.endswith("\n") else ""
        path.write_text(json.dumps(data, indent=indent, ensure_ascii=False) + trailing)


def is_shell_script(path):
    if path.suffix in (".sh", ".bash"):
        return True
    try:
        with path.open("rb") as handle:
            first = handle.readline(128)
    except OSError:
        return False
    return first.startswith(b"#!") and (b"sh" in first or b"bash" in first)


def verify_exception():
    protection = root / "checks/protection.yml"
    if not protection.is_file():
        return False
    result = run(["yq", "-o=json", ".", str(protection)], check=False)
    if result.returncode != 0:
        return bool(re.search(r"(?m)^\s+verify\s*:", protection.read_text()))
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and isinstance(data.get("exceptions"), dict) and "verify" in data["exceptions"]


def extract_job_block(text, job_name):
    lines = text.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        if re.match(rf"^  {re.escape(job_name)}:\s*$", line):
            start = index
            break
    if start is None:
        return ""
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[index]) or re.match(r"^[^ \t\n]", lines[index]):
            end = index
            break
    block = "".join(lines[start:end]).rstrip("\n")
    return block + "\n"


def extract_event_paths(text, event_name):
    lines = text.splitlines(keepends=True)
    event_start = None
    for index, line in enumerate(lines):
        if re.match(rf"^  {re.escape(event_name)}:\s*$", line):
            event_start = index
            break
    if event_start is None:
        return ""
    event_end = len(lines)
    for index in range(event_start + 1, len(lines)):
        if re.match(r"^  [^ \t\n]", lines[index]) or re.match(r"^[^ \t\n]", lines[index]):
            event_end = index
            break
    for index in range(event_start + 1, event_end):
        if re.match(r"^    paths:", lines[index]):
            block = [lines[index]]
            for follow in range(index + 1, event_end):
                if re.match(r"^      ", lines[follow]) or lines[follow].strip() == "":
                    block.append(lines[follow])
                else:
                    break
            while block and block[-1].strip() == "":
                block.pop()
            return "".join(block)
    return ""


def extract_with_block(text):
    job = extract_job_block(text, "pr-gate")
    lines = job.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        if re.match(r"^    with:\s*$", line):
            start = index
            break
    if start is None:
        return ""
    block = [lines[start]]
    for index in range(start + 1, len(lines)):
        if re.match(r"^      ", lines[index]):
            block.append(lines[index])
        else:
            break
    return "".join(block)


def workflow_uses_regex(name):
    return re.compile(
        rf"uses:\s*Cody-W-Tucker/dev-templates/\.github/workflows/{re.escape(name)}\.yml@[0-9a-fA-F]{{40}}"
    )


def recognized_workflow(text):
    result = run(["yq", "--header-preprocess=false", "-o=json", ".", "-"], check=False, input_text=text)
    if result.returncode != 0:
        return None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    allowed_top = {"name", "on", "permissions", "jobs"}
    if set(data) - allowed_top:
        return None
    on = data.get("on")
    if not isinstance(on, dict) or set(on) - {"pull_request", "push"}:
        return None
    for event, config in on.items():
        if config is not None and (not isinstance(config, dict) or set(config) - {"types", "branches", "paths"}):
            return None
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or "pr-gate" not in jobs:
        return None
    pr_gate = jobs["pr-gate"]
    if not isinstance(pr_gate, dict) or set(pr_gate) - {"name", "if", "uses", "permissions", "with"}:
        return None
    uses = pr_gate.get("uses")
    if not isinstance(uses, str) or not workflow_uses_regex("pr-gate").search(f"uses: {uses}"):
        return None
    if "with" in pr_gate:
        if not isinstance(pr_gate["with"], dict) or set(pr_gate["with"]) - {"exempt-authors"}:
            return None
    verify = jobs.get("verify")
    verify_ok = verify_exception()
    if verify is None:
        if not verify_ok:
            return None
    else:
        if not isinstance(verify, dict) or set(verify) - {"name", "if", "uses", "permissions", "concurrency"}:
            return None
        verify_uses = verify.get("uses")
        if not isinstance(verify_uses, str) or not workflow_uses_regex("verify").search(f"uses: {verify_uses}"):
            return None
    extra_jobs = [name for name in jobs if name not in ("pr-gate", "verify")]
    return {
        "exempt": extract_with_block(text),
        "paths": {
            event: extract_event_paths(text, event)
            for event in ("pull_request", "push")
            if extract_event_paths(text, event)
        },
        "extra_jobs": [extract_job_block(text, name) for name in extra_jobs],
        "verify_exception": verify_ok,
    }


def render_workflow(sha, recognized):
    text = (WORKFLOWS / "pr-workflow.yml").read_text().replace("__SHA__", sha)
    if recognized["verify_exception"]:
        lines = text.splitlines(keepends=True)
        start = next(
            (index for index, line in enumerate(lines) if re.match(r"^  verify:\s*$", line)),
            None,
        )
        if start is not None:
            end = len(lines)
            for index in range(start + 1, len(lines)):
                if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[index]) or re.match(r"^[^ \t\n]", lines[index]):
                    end = index
                    break
            text = "".join(lines[:start] + lines[end:])
    if recognized["exempt"]:
        lines = text.splitlines(keepends=True)
        uses_index = next(
            (index for index, line in enumerate(lines) if re.match(r"^    uses:\s*", line) and "pr-gate.yml" in line),
            None,
        )
        if uses_index is not None:
            lines.insert(uses_index + 1, recognized["exempt"])
            text = "".join(lines)
    for event, block in recognized["paths"].items():
        lines = text.splitlines(keepends=True)
        start = next(
            (index for index, line in enumerate(lines) if re.match(rf"^  {re.escape(event)}:\s*$", line)),
            None,
        )
        if start is None:
            continue
        end = len(lines)
        for index in range(start + 1, len(lines)):
            if re.match(r"^  [^ \t\n]", lines[index]) or re.match(r"^[^ \t\n]", lines[index]):
                end = index
                break
        lines.insert(end, block)
        text = "".join(lines)
    for block in recognized["extra_jobs"]:
        if not text.endswith("\n"):
            text += "\n"
        text += block
    return text


def fallback_workflow(text, sha):
    text = re.sub(r"\bPlaybook PR gate\b", "Kiwari PR gate", text)
    text = re.sub(r"\bPlaybook CI\b", "Kiwari CI", text)
    text = re.sub(r"\bPlaybook PR\b", "Kiwari PR", text)
    text = text.replace("playbook-verify-", "kiwari-verify-")
    text = text.replace(OLD_SLUG, NEW_SLUG)
    text = re.sub(
        r"(Cody-W-Tucker/kiwari/\.github/workflows/[^@\s]+@)[0-9a-fA-F]{40}",
        rf"\g<1>{sha}",
        text,
    )
    return text


def locked_sha():
    lock = root / "flake.lock"
    if not lock.is_file():
        return ""
    try:
        data = json.loads(lock.read_text())
        nodes = data.get("nodes", {})
        root_node = nodes.get(str(data.get("root", "root")), {})
        inputs = root_node.get("inputs", {})
        target = inputs.get("kiwari")
        if isinstance(target, list):
            node = nodes
            for part in target:
                node = node.get(part, {}) if isinstance(node, dict) else {}
        elif isinstance(target, str):
            node = nodes.get(target, {})
        else:
            node = {}
        locked = node.get("locked", {}) if isinstance(node, dict) else {}
        return locked.get("rev", "")
    except (json.JSONDecodeError, KeyError, TypeError):
        return ""


def transform_workflows(sha):
    workflows = root / ".github/workflows"
    old = workflows / "playbook-pr.yml"
    new = workflows / "kiwari-pr.yml"
    if old.exists():
        if new.exists():
            note(old, 1, "both .github/workflows/playbook-pr.yml and kiwari-pr.yml exist; merge them by hand")
        else:
            text = old.read_text()
            recognized = recognized_workflow(text)
            if recognized is not None:
                result = render_workflow(sha, recognized)
            else:
                result = fallback_workflow(text, sha)
                note(new, 1, "workflow differs from a generated caller; only names and addresses were replaced")
            run(["git", "mv", str(old), str(new)])
            write_text(new, result)
    if workflows.is_dir():
        for path in sorted(workflows.glob("*.yml")) + sorted(workflows.glob("*.yaml")):
            text = read_text(path)
            if not text or OLD_SLUG not in text:
                continue
            updated = text.replace(OLD_SLUG, NEW_SLUG)
            updated = re.sub(
                r"(Cody-W-Tucker/kiwari/\.github/workflows/[^@\s]+@)[0-9a-fA-F]{40}",
                rf"\g<1>{sha}",
                updated,
            )
            if "kiwari/.github/workflows/protection.yml" in updated:
                updated = re.sub(
                    r"(?m)^(\s*revision:\s*)[0-9a-fA-F]{40}\s*$",
                    rf"\g<1>{sha}",
                    updated,
                )
            write_text(path, updated)


def scan_remaining_mentions():
    items = []
    for path in git_files():
        if path.is_symlink() or not path.is_file():
            continue
        text = read_text(path)
        if not text:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if OLD_SLUG in line or re.search(r"playbook", line, re.IGNORECASE):
                items.append((str(path), number, line.strip()))
    return items


def main():
    global root
    if len(sys.argv) > 1:
        if len(sys.argv) == 2 and sys.argv[1] in ("--help", "-h"):
            print("Usage: kiwari migrate")
            return 0
        fail("kiwari migrate takes no arguments.", 2)
    try:
        probe = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            text=True,
            capture_output=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        fail("git rev-parse timed out.")
    if probe.returncode != 0:
        fail("run it inside the project's Git repository.", 2)
    root = Path(probe.stdout.strip())
    os.chdir(root)

    if not needs_migration():
        print("Already moved to Kiwari; nothing to migrate.")
        return 0

    status = run(["git", "status", "--porcelain"]).stdout
    if status.strip():
        fail("the working tree is not clean; commit or stash changes first.")

    flake = root / "flake.nix"
    lock_needed = False
    input_state = "none"
    if flake.is_file():
        new_text, migrated, lock_needed, input_state = transform_flake(flake)
        write_text(flake, new_text)
        if migrated:
            print("Updated flake.nix input playbook -> kiwari.")

    for path in git_files("*.nix"):
        if path.is_symlink() or not path.is_file():
            continue
        text = read_text(path)
        if text is None:
            continue
        new_text = transform_nix(
            text,
            path.resolve() == flake.resolve(),
            input_state != "foreign",
        )
        write_text(path, new_text)

    old_checks = root / "checks/playbook.yml"
    new_checks = root / "checks/kiwari.yml"
    if old_checks.exists() and new_checks.exists():
        note(old_checks, 1, "both checks/playbook.yml and checks/kiwari.yml exist; merge them by hand")
    elif old_checks.exists():
        run(["git", "mv", "checks/playbook.yml", "checks/kiwari.yml"])
        print("Renamed checks/playbook.yml -> checks/kiwari.yml.")
    if new_checks.exists() and not old_checks.exists():
        text = new_checks.read_text()
        text = re.sub(r"(?m)^(\s+)playbook:", r"\1kiwari:", text)
        write_text(new_checks, text)

    for path in git_files():
        if path.name not in ("AGENTS.md", "CLAUDE.md"):
            continue
        if path.is_symlink() or not path.is_file():
            continue
        text = path.read_text()
        new_text = replace_agents_section(path)
        new_text = replace_user_commands(new_text)
        write_text(path, new_text)

    for name in (".no-mistakes.yaml", ".ratchet/checks.yaml"):
        path = root / name
        if path.is_file() and not path.is_symlink():
            transform_command_file(path)

    package_json = root / "package.json"
    if package_json.is_file() and not package_json.is_symlink():
        transform_package_json(package_json)

    for path in git_files():
        if path.is_symlink() or not path.is_file():
            continue
        if path.name in ("AGENTS.md", "CLAUDE.md", ".no-mistakes.yaml", "checks.yaml", "package.json"):
            continue
        if not is_shell_script(path):
            continue
        text = read_text(path)
        if text is None:
            continue
        write_text(path, replace_user_commands(text))

    if lock_needed:
        result = run(["nix", "flake", "lock"], check=False)
        if result.returncode != 0:
            note(flake, 1, "nix flake lock failed; update the new kiwari input by hand")
            sys.stderr.write(result.stderr or result.stdout)

    sha = locked_sha()
    if sha:
        transform_workflows(sha)
    elif (root / ".github/workflows/playbook-pr.yml").exists():
        note(root / ".github/workflows/playbook-pr.yml", 1, "no locked kiwari revision found; update workflow pins by hand")

    result = run([SKILLS], check=False)
    if result.returncode != 0:
        note(root, 1, "skills relink failed; relink skills by hand")
        sys.stderr.write(result.stderr or result.stdout)
    run(["git", "add", "-A"])

    print("Migrated the mechanical Kiwari rename. Changes are left staged in the working tree.")
    if manual:
        print("\nManual work:")
        for path, line, message in sorted(manual):
            print(f"  {path}:{line}: {message}")
    else:
        print("\nManual work: none.")
    remaining = scan_remaining_mentions()
    if remaining:
        print("\nRemaining playbook mentions:")
        for path, line, text in remaining:
            print(f"  {path}:{line}: {text}")
    else:
        print("\nRemaining playbook mentions: none.")
    print(
        "\nNext steps:\n"
        "1. Review the changes and the manual items above, then commit them.\n"
        "2. Submit with `kata submit \"<what changed>\"` and let the No Mistakes pipeline run.\n"
        "3. Once the new checks have passed on the PR head, run `kiwari protect --apply` once (add `--team` for a team repository) so protection requires the new check names.\n"
        "4. Land the PR with `kata land` on that same head."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
