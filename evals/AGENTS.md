# evals

Read the root `AGENTS.md` first.

This folder holds the opt-in behavioral skill eval harness. It is separate from the `kiwari` CLI and never runs in lint, turn-check or flake checks with a model, so normal development spends no model tokens.

- A case is `evals/cases/<id>/` with `case.json`, `prompt.md`, `project/` and `judge.json`. Keep `judge.json` out of the runner: the runner receives only the staged project and prompt.
- `case.json` holds `schema`, `description`, optional `skills` from `skills/`, optional `timeout` and optional `shell_network`. No assertions belong there or in `prompt.md`.
- `judge.json` holds deterministic checks only: `no_changes`, `no_commits`, `unchanged`, `changed`, `changed_only`, `present`, `absent`, `matches`, `not_matches`, `transcript_matches`, `transcript_not_matches` and `command`. Use negative checks for forbidden actions.
- Stage everything a case needs inside its `project/`, never through absolute host paths or symlinks. Never put credentials, secrets or live tokens in a case, staged project, environment or kept artifact.
- Every run creates a fresh temp project, isolated HOME/XDG and git repo. The `opencode` runner uses bubblewrap to hide the host filesystem, imports only the selected provider's stored OpenCode credential into the isolated runtime, and runs model shell commands in a second sandbox with no home mount and no network by default. Both sandboxes bind only runtime-input store closures, never the whole store or case paths, so packaged `judge.json` stays unreadable to the model.
- The model shell exposes a `kiwari` wrapper limited to `instruction-inventory`, backed by the runtime input store closure, for skills that call the trusted inventory tool. It runs outside the staged project and supports no other subcommands.
- Verify case edits with `nix run .#skill-evals -- check` and drive a changed runner with the smoke case. A model run is `nix run .#skill-evals -- run --case smoke --model <provider/model>`; stored OpenCode credentials stay in the isolated runtime and never enter the project, shell or result JSON. Do not add model calls to normal checks.
