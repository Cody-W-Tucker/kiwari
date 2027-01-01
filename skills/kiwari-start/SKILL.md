---
name: kiwari-start
description: Start a new project in an empty directory using a Kiwari flake template and verify the first development shell.
disable-model-invocation: true
---

# Start a Kiwari project

Confirm the destination and what the project will run. Check for hidden files and a parent Git repository before creating anything. For existing code, use `kiwari-bootstrap`. For an old Playbook input, use `kiwari-migrate`.

## Choose and copy one template

Run `nix run github:Cody-W-Tucker/kiwari -- --help` for available identifiers. Match the requested toolchain. For example, `api` generates a Go server and TypeScript client from OpenAPI; `go` suits a standalone Go program. Use `empty` when the project needs only the shared setup.

For a new directory, run this from its parent, substituting the chosen identifier and path:

```sh
nix run github:Cody-W-Tucker/kiwari -- new python ./example
```

For an existing empty directory, run `nix run github:Cody-W-Tucker/kiwari -- init python` inside it instead. If copying fails, inspect what was written before retrying. Preserve any existing files.

## Verify the first shell

1. Work from the new root. Read `AGENTS.md` if present, `flake.nix` and `.no-mistakes.yaml`. Initialize Git for a standalone project and stage the reviewed template files so Nix sees them. Keep the supplied lock when present.
2. Enter `nix develop` interactively so the shell hook runs. Check that `checks/kiwari.yml` covers the intended languages and inspect the skill links under `.agents/skills` and `.claude/skills`.
3. For a requested Astro or Next.js site, run `astro-init` or `nextjs-init` respectively in that shell. Follow the template instructions and exercise the generated site.
4. Run `kiwari doctor`. Review `git status --short` and stage intended source and configuration changes, including a newly generated lock. Keep secrets and local links out of Git. Run `nix flake check`.

Report the project path, template, checks and any remaining setup. Distinguish local results from GitHub checks that require a remote. Use `kiwari-bootstrap` for gaps in adoption and `kiwari-verify` to plan checks for application behavior.
