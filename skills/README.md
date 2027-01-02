# skills

This directory holds the agent skills Kiwari ships. Projects receive them through the locked Kiwari, and Home Manager installs the same bundle into coding harnesses.

## Skills

| Skill | Invoked by | Purpose |
| --- | --- | --- |
| `kiwari-start` | Operator | Starts a new project from a Kiwari template in an empty directory and verifies the first dev shell. |
| `kiwari-bootstrap` | Operator | Wires Kiwari into a project, fits lessons, accounts for comments and tests, and offers integrations. |
| `kiwari-migrate` | Operator | Moves a legacy Playbook project to Kiwari, reviews the staged rename, and switches required GitHub checks in order. |
| `kiwari-update` | Operator | Moves a project to a newer Kiwari version and fixes what it reports. |
| `kiwari-verify` | Operator | Chooses and builds the checks that prove user-facing behavior in a project. |
| `kiwari-audit` | Operator | Audits agent instructions, skills and pipeline prompts read-only, classifies each claim with evidence and reports limits. |
| `kiwari-report-issue` | Model | Offers to file a Kiwari bug when Kiwari caused friction. |
| `kiwari-request-feature` | Model | Offers to send a proven lesson or improvement back upstream. |
| `kiwari-invariants` | Model | Names project-only states and rules, then protects each with the smallest type, guard or check. |
| `kiwari-nix` | Model | Covers NixOS and Home Manager module semantics, derivation and closure diffs, Nix packaging, and evaluation profiling. |

Each skill directory has a `SKILL.md` and optional `references/` guides. `submission.md` holds the shared issue submission procedure for the report and feature-request skills. Those two skills follow the GitHub issue templates in `.github/ISSUE_TEMPLATE/`.

`nix/kiwari.nix` packages each skill directory. `kiwari skills` links them into `.agents/skills` and `.claude/skills`; integration skills join when their package is in the dev shell. Home Manager installs the same bundle with the No Mistakes skill.

Read [Check and ship a change](../docs/src/ship-changes.md) and [Feed lessons back upstream](../docs/src/feedback-loop.md) for the experience.

## Commands

| Command | Purpose |
| --- | --- |
| `nix run . -- skills` | Link the Kiwari skills and available integration skills into the current repository. |
| `nix run . -- agents show` | Print the shared instructions the skills refer to. |
