# nix/home-manager

This directory holds the Home Manager module `programs.kiwari`. Enable it once to wire every supported coding agent harness to the locked Kiwari.

```nix
programs.kiwari.enable = true;
```

The module adds configuration for each harness that Home Manager has an option for and that is enabled. The packages only it installs, `harness` and `agent-shell`, live in `harness/`.

## Options

| Option | Effect |
| --- | --- |
| `programs.kiwari.enable` | Installs the harness package, shared skills, and per-harness hooks and language server. |
| `programs.kiwari.shell` | Runs agent commands in the Kiwari agent shell instead of the harness default shell. |
| `programs.kiwari.interactiveContext` | Instructions Pi receives only when No Mistakes did not start it, such as a standing permission to merge. |
| `programs.kiwari.grok` | Adds the Kiwari and native Blood language servers to Grok, which Home Manager cannot detect. |
| `programs.kiwari.skills` | Read-only bundle of shared skills that the harness configuration installs. |

## What the module wires

| Harness | Kiwari integration |
| --- | --- |
| Claude Code | Language server plugin plus native Blood LSP, ratchet `PreToolUse` hook, post-edit nib findings in context, end-of-turn `Stop` hook, and optional agent shell. |
| Codex | Ratchet `PreToolUse` hook and end-of-turn `Stop` hook. |
| OpenCode | Native Blood LSP, post-edit rule and nib warnings in the edit result, ratchet shell command hook, end-of-turn check after a successful run, and optional agent shell. |
| Pi | Language server config plus native Blood LSP, post-edit nib findings in the edit result, end-of-turn check extension, optional `interactiveContext` for sessions No Mistakes did not start, and optional agent shell. |
| Antigravity CLI | Ratchet `PreToolUse` hook, post-edit rule and nib warnings in the edit result, and end-of-turn `Stop` hook. |
| Grok | Language server config plus native Blood LSP when `programs.kiwari.grok` is enabled. |

The module also installs the shared skill bundle from the Kiwari plus the No Mistakes skill. On Linux, it runs the No Mistakes daemon as a systemd user service under `~/.no-mistakes`. A Home Manager switch to a newer No Mistakes version restarts the daemon and interrupts a pipeline run in flight.

The agent shell uses the Kiwari baseline runtime with the project's default dev shell loaded on top. It never loads or approves `.envrc`.

Read [Wire your coding harnesses](../../docs/src/harness-feedback.md) and [Check and ship a change](../../docs/src/ship-changes.md) for the experience.
