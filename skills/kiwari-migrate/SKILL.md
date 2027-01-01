---
name: kiwari-migrate
description: Move an existing project from legacy Playbook names to Kiwari, review the staged migration and switch required GitHub checks in order.
disable-model-invocation: true
---

# Migrate a Playbook project

Look for a `playbook` input in `flake.nix`, `checks/playbook.yml`, old workflow callers or `playbook-*` commands. For an ordinary Kiwari upgrade use `kiwari-update`.

## Run the rename once

Follow the project's delivery instructions. At the worktree root, require a clean `git status --short`. Keep unrelated work intact. Run the current migrator even when the project's lock still supplies the old tools:

```sh
nix run github:Cody-W-Tucker/kiwari -- migrate
```

Read the whole report, including successful runs with no edits. If both inputs exist or `playbook` points at another repository, establish which consumers depend on each input before changing anything. Stop for the owner's decision when ambiguous. Resolve conflicting inputs separately and retry from a clean tree.

## Review the result

1. Inspect `git diff --cached` and `git status --short`. Check the input and lock together, the move to `checks/kiwari.yml`, package references, shell commands and workflow filenames.
2. Resolve each manual item and inspect remaining old names at the reported locations. Read plain-word matches in context. Preserve unrelated prose and external identifiers.
3. Compare the PR, audit, update and docs callers in use against the locked Kiwari revision. For a manual repair, use the matching `kiwari pr-workflow`, `kiwari audit-workflow`, `kiwari update-workflow` or `kiwari docs-workflow` with that full SHA. Compare output before editing to preserve custom jobs and permissions. Include `--team` for a team audit.
4. Stage reviewed repairs. Run `git diff --cached --check`, `nix develop . --command kiwari doctor` and `nix flake check`. Report unresolved items and any unavailable live checks.

## Switch protection after CI

Commit and submit the reviewed migration through the project's delivery process. On GitHub, confirm the new checks passed on the exact reviewed PR head before changing required check names. With authorization, run `kiwari protect --apply` once in the migrated shell and verify with `kiwari protect --status`. Add `--team` to both for team protection.

If access is missing, give the administrator the PR, head SHA and pending command. Wait for live verification. Land only that same checked head through the project's delivery process. If the head changes, review it and verify checks again.
