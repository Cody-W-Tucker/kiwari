# tools

This directory holds Kiwari's command-line tools. Each tool has its own directory with a `default.nix` recipe and scripts. `nix/import-dir.nix` loads each recipe as `packages.<name>`.

`tools/lib/` holds shared shell helpers. A tool lists the helpers it uses in `files`, and `nix/script.nix` concatenates them into one script.

Run a tool from this repository as `nix run . -- <command> <args>`. The default package is `kiwari`, so `nix run . -- help` shows its commands. Only `lint` and `turn-check` are also exposed as their own packages.

## Tools

| Tool | Purpose |
| --- | --- |
| `agent-ready` | Checks built Astro output for `llms.txt`, Markdown copies, robots policy, sitemap, and JSON-LD. |
| `agents` | Prints shared Kiwari instructions and points an `AGENTS.md` at them (`show`, `init`, `adopt`), the rules for writing agent instruction files (`rules`), and every instruction layer an agent reads for a path (`layers`). |
| `comments` | Inventories comments and verifies a comment ledger (`inventory`, `show`, `verify`). |
| `docs` | Seeds and checks a project manual and prints writing rules (`init`, `rules`, `check`). |
| `doctor` | Checks a project's Kiwari wiring and prints `ok`, `fix`, `note`, `gap`, and `offer` lines. |
| `fit` | Matches Kiwari lessons to the project's languages and prints reference rules for open pairs. |
| `instruction-inventory` | Inventories instruction files, skills and pipeline prompts in a Git repository, read-only and without executing them. |
| `integrations` | Lists, validates, and runs optional integration checks (`list`, `json`, `check`, `run`). |
| `lessons` | Lists and validates lesson records in `checks/lessons/` (`list`, `json`, `window`, `check`). |
| `lint` | Runs rule, skill, guidance, workflow, `nixperf`, and ast-grep checks and rejects `ast-grep-ignore`. |
| `lsp` | Starts the ast-grep language server with the project's resolved rule config. |
| `migrate` | Renames an old playbook-named project to Kiwari in a clean tree, stages it, and lists the manual work left. |
| `open` | Shell hook entry: links skills, points `AGENTS.md`, and writes `checks/kiwari.yml` once. |
| `unused` | Lists Python, Go and JavaScript code nothing in the project calls, minus needs' `servedBy` names. |
| `rules` | Manages baseline languages and switched-off rules in `checks/kiwari.yml` (`status`, `init`, `add`, `off`, `on`, `migrate`). |
| `skills` | Links Kiwari and integration skills into `.agents/skills` and `.claude/skills`. |
| `tools` | Symlink join of `kiwari`, `nixperf` and `prettier`, the tools a project dev shell carries. |
| `turn-check` | Formats the files changed since the last commit with the project's formatter, and when Nix changed, reports untracked `.nix` files and NixOS hosts that no longer evaluate. |
| `inventory` | Shows common tools, Python YAML support and locked inputs. |
| `kiwari` | The one command: project commands (`init`, `new`, `eval`, `check`, workflow callers, `protect`) run in-process, and every other tool above is dispatched as `kiwari <tool>`. |

## Shared helpers

`tools/lib/` holds helpers for rules, languages, integrations, sgconfig resolution, skill frontmatter, and shared prose and delivery-line detection. Tools include only the helpers they list in their recipe's `files`.

Read [Check and ship a change](../docs/src/ship-changes.md), [Opt into a manual](../docs/src/add-manual.md), and [Track workarounds and components](../docs/src/workarounds-and-roots.md) for the experience.
