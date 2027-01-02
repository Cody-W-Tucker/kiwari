# Verify real user workflows

Verification pairs fast deterministic checks with driving the changed experience the way a person meets it. A passing unit test proves nothing about the user's path; the run of the scenario is the evidence.

```mermaid
flowchart LR
  change["Changed paths"] -->|"compiled, linted and evaluated by"| static["Deterministic checks<br/>turn check, flake checks, lint"]
  change -->|"touches a declared experience"| needs["Recorded needs<br/>experience and components"]
  needs -->|"names what to drive"| verify["Verify skill<br/>choose scenario"]
  verify -->|"loads for NixOS evaluation, closure audit and packaging"| nixskill["kiwari-nix skill<br/>model-invocable, same bundle"]
  verify -->|"drives the real VM, browser, client or model"| surface["User path<br/>server, site, automation, library"]
  surface -->|"output recorded in the change"| evidence["Evidence<br/>what ran, observed and missed"]
  pipeline["Pipeline test step"] -->|"runs changed-path scenarios"| verify
  verify -->|"replaces redundant tests with"| clean["Delete old unit tests"]
  change -->|"new test code is flagged by"| hints["No-automated-tests hints"]
  tear["Tear model runs<br/>optional integration"] -->|"drives concurrent stateful roots"| surface
  evalcase["Eval cases<br/>prompt, project, hidden judge"] -->|"format validated without a model by"| static
  operator["Operator<br/>opts into a model run"] -->|"chooses a case and an OpenCode model for"| evals["Skill evals<br/>staged disposable project"]
  evalcase -->|"staged fresh, judge withheld from the runner"| evals
  evals -->|"per-check pass or fail as JSON to"| evidence
  evals -->|"gives audit cases only instruction-inventory through"| inv["Instruction inventory<br/>read-only report, mapped on Adopt page"]
```

| Part | How it's set up now | Lives in |
| --- | --- | --- |
| Deterministic checks | End-of-turn evaluation, flake checks, nib, lint rules, Nix evaluation lint and workflow pipe checks carry what a tool can prove. | [Lint runner](../../tools/lint/) · [Turn check](../../tools/turn-check/) · [Root flake](../../flake.nix) |
| Verify skill | Operator-invoked guide chooses the scenario for the user path and wires it into flake checks or the pipeline test step. | [Verify skill](../../skills/kiwari-verify/) |
| Nix guidance skill | Model-invocable skill for NixOS evaluation, derivation and closure audits, packaging and evaluation profiling. The verify skill loads it for NixOS changes instead of carrying its own copies. | [Nix skill](../../skills/kiwari-nix/) |
| Needs and coverage | Declared experiences name the components and locations a change affects, so verification starts from the person's path. | [Needs module](https://github.com/Cody-W-Tucker/kintsugi) · [Unused tool](../../tools/unused/) |
| No-automated-tests rules | Hint rules discourage new test suites in Python, JavaScript, TypeScript and TSX; a Kintsugi workaround probe is the exception. Go, Elixir and shell have no such rule. | [Shared rules](../../checks/rules/) |
| Stateful model runs | The Tear integration offers seeded, overlapping action models with replay tokens for stateful roots. Outside calls fail on purpose, and a pass counts which actions ran and succeeded. | [Tear integration](../../integrations/tear/) |
| Skill evals | Case format rides the flake checks with no model call. An explicit model run stages a disposable project and grades apart from the run. Audit cases reach the trusted inventory through a `kiwari` limited to that one subcommand. | [Skill evals](../../evals/) · [Evals check](../../nix/checks/evals.nix) |

## What proves a change

Deterministic checks handle what a tool can prove; a user-facing change is driven where the person meets it.

- **What goes in:** changed paths, declared needs and Kintsugi workarounds, and pipeline test instructions.
- **What comes out:** one scenario per affected path (VM, browser, sample run, caller program or Tear model), with evidence in the change.
- **Who uses it:** agent chooses and wires it, pipeline runs it, writing agent never verifies its change. Working agents also load kiwari-nix directly for day-to-day Nix work, outside a verify session.
- **What it relies on:** `nix flake check`, declared experience, Tear package for stateful roots, and a stand-in that follows the service's documentation; model evidence names what ran only against a stand-in.
- **What you can change:** scenario and layer; fast checks in flake, slow in pipeline test, redundant tests deleted with it.

## Deterministic checks

Cheap checks catch faults that a later scenario would hide.

- **What comes out:** Nix evaluation lint fails on slow patterns, with one rule-specific ignore comment accepted; workflow lint fails a piped step without a configured shell or `pipefail`. This repository's lint check runs nib under its `.nib.toml` instead of statix and deadnix. Starter templates keep statix and deadnix.
- **Who uses it:** every project naming a language with shared rules; projects with other languages keep their own linter and the Nix checks.
- **What it relies on:** `kiwari lint` in the dev shell and in pipeline lint.
- **What you can change:** fix code, tune project rules or record a Kintsugi workaround instead of hiding a failure.

## Skill evals

Skill evals prove a skill's behavior by driving a model on disposable work, graded apart from the run it grades.

- **What goes in:** one case's prompt and project, copied owner-writable with executable bits kept, plus any skills it lists. Audit cases also get the trusted inventory tool, outside the staged project. Judge checks stay outside it too.
- **What comes out:** per-check pass or fail as machine-readable JSON. The staged work is discarded unless the operator keeps artifacts.
- **Who uses it:** only an operator who runs a case explicitly with a chosen OpenCode model. Flake checks validate case format and never call a model. The inventory wrapper sits in every case shell, but only audit cases stage the skill that calls it.
- **What it relies on:** a locally authenticated OpenCode provider. Without one, the run fails before the model starts. Audit cases rely on the wrapper staying outside the staged project, so the inventory stays trusted without host access, target activation or credentials.
- **What you can change:** which cases exist, and whether a case's shell gets network access.
