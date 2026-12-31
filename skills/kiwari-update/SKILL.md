---
name: kiwari-update
description: Move this project to a newer Kiwari version and bring it back to Kiwari's standards, treating every new finding as part of the update.
disable-model-invocation: true
---

# Update

Move the lock, then fix what the new version reports.
For most versions the lock is the whole update, and `nix flake update kiwari` with passing checks needs no session like this one; use this skill when the checks or the doctor report something.
A project without a Kiwari input always runs the newest version, so it has no lock to move: start at the doctor, with `nix run github:Cody-W-Tucker/kiwari -- doctor`. A project still carrying the old playbook input runs `kiwari migrate` first and lands that rename before updating.

## Before you start

Confirm the project is in Git, the working tree is clean, and the checks pass at the current Kiwari version.
If they do not, fix that first in its own change, so the update shows only what the new version changed.

## Move the lock

Note the old revision's `lastModified` from `flake.lock`, then run `nix flake update kiwari` and change nothing else.
Read what changed in Kiwari between the old and new revisions: new lessons, changed messages, retired checks.
When a change needs every project to act, Kiwari ships an update note for it in its `updates` directory, named by date; apply every note dated after the old revision, in order.
Generated workflow callers are pinned by commit SHA, not by `flake.lock`; when a note changes them, re-pin them with `kiwari pr-workflow`, `kiwari update-workflow`, `kiwari docs-workflow` and `kiwari audit-workflow` using the new revision.

## Reconcile the rules switched off

Moving the lock already brought in every new and changed rule, instruction and tool.
What is left is the rules this project switched off:

```sh
nix run --inputs-from . kiwari -- rules status
```

Show the person each row that asks for a decision and apply what they choose:

- A rule switched off that Kiwari changed (`off-behind`): read the new rule in Kiwari's `checks/rules` at the locked revision, check the recorded reason still holds against it, then `off <id> <reason>` again, which records the new version, or `on <id>` to run it.
- A switched-off rule Kiwari retired (`off-retired`): `on <id>` removes the line.
- A copy of a Kiwari rule (`copy`): send what it changes home through `kiwari-request-feature`, then delete it with its tests.
- A new language here (`missing`): `add <language>`, or leave it out.

## Meet the new version

Run `nix flake check` and `kiwari lint`, and fix every new finding in the code; none is switched off.
Then repeat the steps of `kiwari-bootstrap` the change touches, following their guides in its `references` directory:

- New tools or changed wiring: run the doctor and follow `wire.md`.
- New lessons or new languages in the project: `fit.md`.
- A lesson that now catches comments already in the project: `no-comments.md`.
- Protection or workflow changes: follow [protection](./references/protection.md).

## Prove it

Run `nix flake check` and the project's pipeline from a clean worktree, and confirm `kiwari protect --status` passes live for a GitHub project (with `--team` when applicable); an unverified offline note is not full adoption.
Report the old and new revisions, what changed in Kiwari, and what the project changed to meet it.
The No Mistakes pipeline verifies the update; this session does not.
