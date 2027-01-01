# Kiwari instructions

## Making changes

This section is for the agent delivering a change for the person.

Run independent work in parallel, batching independent tool calls in one turn: searches, reads and independent edits together.

- **Documentation.** Pass a docs request's intent through `kata submit`, and edit manual pages yourself only when the person explicitly tells you to. Otherwise leave documentation out of the intent: the document step updates the manual for visible changes on its own, and a docs line in the intent makes Review report missing docs before that step runs.
- **Report.** For a pull request, report from the pipeline's run: what it ran and what passed.

## Instructions and docs

- **Agent instructions.** Before editing any `AGENTS.md`, `CLAUDE.md` or `.no-mistakes.yaml` step instructions, run `nix run --inputs-from . kiwari -- agents rules` and follow it.
- **Manual.** If the project uses the Kiwari manual, the No Mistakes `document` step writes `docs/src/`. Read pages for expected behavior. Document and Review must run `nix run --inputs-from . kiwari -- docs rules` for the full writing instructions.

## Checks

- Prove a change by using it the way its user meets it: run the command, open the page, call the service. Report what you observed and what you could not verify. Do not add regression tests or fixtures; the only exceptions are a workaround's probe and the cases a check's own format requires, such as ast-grep rule tests.
- For a speed or cost change, measure before and after the same way, repeat noisy timings, and drop the change if the gain is within the noise.
- For noisy checks use `kiwari check -- <command> [args...]`. It returns the command's status and reports a private log path. Use `kiwari check --flake <name>` to reuse a local Nix check result. Report success only from a completed check's status and output.
- Run `kiwari inventory` in the agent shell at the project root to see common tools, Python YAML support, locked inputs and how to find an input's source.

## Decisions

Record a decision the project must keep in `docs/decisions.md`, or where this project's `AGENTS.md` says, one entry per decision with its reason.
