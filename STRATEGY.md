# Kiwari Strategy

## Vision

Kiwari answers one question about a change: is it good?
It is a standalone set of deterministic checks, starter Nix flake templates, PR/CI verification, and agent skills, run through one `kiwari` command that any project can adopt directly.
It gives developers and coding agents a shared baseline so rules are enforced by tools instead of piled-up prose, and every project receives improvements through its `kiwari` flake lock.

### Boundary with Kata

Kata answers the other question: what happens next?

| Kiwari owns | Kata owns |
| --- | --- |
| Rules, lint, language server diagnostics, end-of-turn checks | Worktrees, branches, stacks and epics |
| Templates, the doctor and `kiwari migrate` | Submitting a change and following its run |
| Pipeline configuration and the reusable GitHub workflows | When to ask the person and when to merge |
| Repository protection, and whether a head passed its required checks | Landing the reviewed head and cleaning up |

Kata calls Kiwari through its commands. Kiwari may name Kata in instructions and messages, but never runs it, so a project can use Kiwari without Kata.

### What every project runs

Everything here is working infrastructure, not an example to adapt: starter templates per language, deterministic checks, language server diagnostics, end-of-turn evaluation hooks, verification workflows, and project skills.
Each check ships with what puts it in front of the agent while it works (`kiwari lsp` in the editor or harness, `kiwari turn-check` at the end of a turn) and gates changes before merge (`kiwari lint` in `nix flake check` and the `no-mistakes` pipeline).
It stays small, because everything an agent carries costs attention in every session, so the shared baseline holds only what applies broadly and belongs here as a working mechanism rather than advice.
Kiwari is the floor, not the ceiling: a project adds rules for its own domain beside Kiwari's in `checks/rules/`, and never copies or edits Kiwari's.
Rules, shared agent instructions (`kiwari agents`), and tools live in one place here, and a project runs them from the version it locks in `flake.lock` (or from the newest published version when it carries no lock).
A project names the languages whose baseline it takes in `checks/kiwari.yml` and may switch a rule off with a recorded reason; if a rule is wrong across projects, it is changed here for everyone rather than forked downstream.
Moving the lock is the whole update: new and changed rules, instructions, and tools arrive together, and changes that require downstream edits ship an update note in `updates/` only when a lock-only update cannot suffice.

### Starter templates and adoption

Every template under `src/` (`astro`, `bun`, `elixir`, `empty`, `go`, `nextjs`, `nix`, `nixos-vps`, `node`, `python`, `shell`) gives a new project a Nix dev shell for its language with the Kiwari baseline already wired: `tools` on the shell, `kiwari open` in the shell hook, `kiwari lint` in `checks`, `packages.turn-check`, an `AGENTS.md` pointer to `kiwari agents`, and `.no-mistakes.yaml`.
Existing projects adopt the same baseline once through `kiwari-bootstrap` and `kiwari doctor`: wiring the `kiwari` flake input, initializing `checks/kiwari.yml`, clearing comments that belong in decision records or code structure (`kiwari comments`), reviewing existing tests, and choosing any optional integrations.
Upgrades run through `nix flake update kiwari` and `kiwari-update`, which reconciles any switched-off rules and new findings against the new revision.

### Deterministic checks and feedback in the moment

Agents work freely and hear from a rule only when their code triggers it, with a message that explains why the pattern is wrong here so the agent fixes the cause instead of working around the check.
- `kiwari lint` and `kiwari lsp` enforce ast-grep baseline rules per language (`checks/rules/<language>/`), refuse `ast-grep-ignore`, and block local rules that shadow Kiwari rule IDs; language- and framework-specific diagnostics stay with each language's own linter in the pipeline.
- `kiwari turn-check` and `homeManagerModules.default` (`harness`, plus `agent-shell`) format every file changed in a turn with the flake's `formatter`, evaluate Nix expressions and `nixosConfigurations` when `.nix` files or `flake.lock` changed, and list untracked `.nix` files. Formatting at turn end means formatting never costs a No Mistakes lint fix round.
- `nix/workarounds.nix` tracks dated NixOS, Home Manager, and flake workarounds with removal steps, affected files, and optional `probe` checks so obsolete workarounds warn on every build and are removed once upstream fixes land.
- `kiwari unused` lists code nothing in the project calls, so it is deleted or its outside caller is named. What hosts run and which need explains it is Kintsugi's `kin coverage`.

### Verification (`no-mistakes`)

Every change goes through the `no-mistakes` PR/CI pipeline, which Kiwari configures with `.no-mistakes.yaml`, the reusable GitHub workflows, and `kiwari protect`.
Automated checks, language linters, and review gate every pull request, and `kiwari protect --passed` proves that the exact reviewed head passed them. Kata decides when that head lands.
When a change touches behavior a user meets directly, `kiwari-verify` pairs deterministic flake checks with scenario verification driven the way a user or caller experiences it—a throwaway VM for system configurations, a real browser for websites, sample runs for automations, or stateful model runs—rather than accumulating redundant unit tests.
The agent that writes a change never verifies it: the `no-mistakes` pipeline does, with its own review and test agents in its own worktree. Public copy, spending, and sending always wait for a person.

### Project-level skills

Working agents can load four model-invocable project skills whenever a task calls for them:
- `kiwari-invariants`: names the states, allowed moves and rules only the project knows, then protects each with the smallest type, guard or check. Lint covers the mistakes visible in any code.
- `kiwari-report-issue`: offers to file a bug report when a Kiwari check, skill, or tool behaves incorrectly, sending only after the person agrees.
- `kiwari-request-feature`: proposes upstreaming a new cross-project rule, check improvement, or lesson discovered in a project back to Kiwari once the person approves.
- `kiwari-workarounds`: guides declaring dated workarounds in `nix/workarounds.nix` and resolving warnings when a workaround becomes obsolete or past review.

Operator-invoked skills (`kiwari-bootstrap`, `kiwari-update`, `kiwari-verify`) handle onboarding, upgrades, and verification setup.

### Scope and optional integrations

Kiwari targets Git repositories built with Nix flakes and NixOS/Home Manager systems, with floating `nix run` support for repositories without a `kiwari` input.
Optional integrations in `integrations/<name>/` (such as `langfuse` for querying harness traces, `ghost` for website brand guidance, and `tear` for stateful model testing) package outside tools with applicability rules and skills so projects can opt into only what they need.
Kiwari holds itself to its own checks: its templates, rules, scripts, skills, and documentation pass its own lint and flake checks.

A change aligns when it turns a recurring lesson into a deterministic check or template improvement, delivers updates cleanly through the flake lock, verifies changes against real user scenarios and `no-mistakes` gates, or keeps agent instructions concise and mechanism-backed.
A change should be resisted when it decides how work is planned, submitted or merged (that belongs in Kata), adds a rule without clear fault and origin, duplicates what a language linter already checks, copies Kiwari rules or shared instructions into downstream repositories, or lets the agent that wrote a change verify it in place of the pipeline.
