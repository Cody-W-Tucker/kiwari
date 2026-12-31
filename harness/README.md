# harness

This directory holds packages that are only useful once Home Manager installs them through `nix/home-manager/`. A package that a project also runs directly stays in `tools/` or `vendor/`, even when the module uses it too.

| Package | Purpose |
| --- | --- |
| `agent-shell` | Wraps Bash to run agent commands in the baseline runtime plus the project dev shell, never `.envrc`. |
| `harness` | Harness bridge for end-of-turn checks (`turn`), post-edit warnings (`edit`), and ast-grep diagnostics (`lsp`). |

## Also used by Home Manager

These stay where projects also run them:

- `lsp` in `tools/`
- `turn-check` in `tools/`
- `ratchet` in `vendor/`

Read [Wire your coding harnesses](../docs/src/harness-feedback.md) for the experience.
