# Move to Kiwari names

This affects every project that still uses the old `playbook` names: a `playbook` flake input, `checks/playbook.yml`, `.github/workflows/playbook-pr.yml`, `playbook-*` commands or packages, `programs.playbook`, `playbook.needs`, or `playbook.workarounds`. Those tools now stop with a message to run `kiwari migrate`; the new command updates the mechanical parts in one working tree and lists anything left for a person or agent.

## Apply it

1. Start from a clean worktree and run:

   ```sh
   nix run github:Cody-W-Tucker/kiwari -- migrate
   ```

   Review the staged changes and every manual item it lists. It never commits, pushes, changes GitHub protection, or runs `protect --apply`.
2. Commit the result and submit it through Kata (`kata submit "<what changed>"`).
3. Once the new checks have passed on the pull request head, run `kiwari protect --apply` once from the project (add `--team` for a team repository). This installs the new check names in protection. Do not run it before the new checks have passed on that head.
4. Land the same head with `kata land`. Landing checks live protection and the same reviewed head.

The command regenerates `.github/workflows/kiwari-pr.yml` and re-pins the audit, update and docs callers it recognizes. When a caller needs re-pinning by hand, use `kiwari pr-workflow`, `kiwari audit-workflow`, `kiwari update-workflow` and `kiwari docs-workflow` with the new Kiwari revision.
