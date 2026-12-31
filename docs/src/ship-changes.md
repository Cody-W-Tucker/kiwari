# Check and ship a change

Kiwari configures the review pipeline, the pull request gate, Verify and GitHub protection. Kata delivers the change through that pipeline to a merged pull request.

```mermaid
flowchart TB
  you(["You"])
  agent{{"Your agent"}}
  kata["Kata<br/>delivery outside Kiwari"]
  config["Pipeline config<br/>lint, format and step instructions"]
  pipe["No Mistakes pipeline<br/>Review, Test, Document, Lint, Push, PR, CI"]
  pr["Pull request"]
  gateq["PR gate<br/>requires the No Mistakes run"]
  verify["Verify<br/>flake check, lint and build"]
  prot["GitHub protection<br/>required checks and rules"]
  callers["Workflow callers<br/>pinned to a Kiwari commit"]
  main["Default branch"]

  you -->|"starts and answers choices in Kata"| kata
  agent -->|"uses Kata before the first write"| kata
  kata -->|"submits the intent and monitors the run"| pipe
  config -->|"configures the steps in"| pipe
  pipe -->|"pushes the branch and opens"| pr
  callers -->|"calls the PR gate and Verify on"| pr
  gateq -->|"checks the gate run on"| pr
  verify -->|"runs on pull requests into and pushes to"| main
  prot -->|"requires checks on"| pr
  kata -->|"checks protection passed on the reviewed head, then lands"| main
```

| Part | How it's set up now | Lives in |
| --- | --- | --- |
| Kata delivery | Kata owns starting work, submitting, monitoring and landing. Kiwari only points agents to it and supplies the protection check Kata calls for the reviewed head. | [Shared agent instructions](../../starter/agents/AGENTS.md) |
| Pipeline config | This repository's config runs its flake checks as lint and formatting as format. The starter snippet adds the document and review instructions. | [Pipeline config](../../.no-mistakes.yaml) · [Document snippet](../../starter/no-mistakes-docs.yaml) |
| PR gate and Verify | The gate requires a No Mistakes run, with named automation authors exempt. The generated caller runs Verify on pull requests into the default branch and on pushes to it. | [PR gate](../../.github/workflows/pr-gate.yml) · [Verify workflow](../../.github/workflows/verify.yml) · [PR caller](../../starter/github/pr-workflow.yml) |
| Protection | `kiwari protect` previews, checks or installs the required checks and rules, and checks they passed on given heads. The protection workflow audits the same rules. | [Kiwari CLI](../../tools/kiwari/) · [Protection workflow](../../.github/workflows/protection.yml) · [Audit caller](../../starter/github/audit-workflow.yml) |
| Workflow callers | The kiwari CLI prints SHA-pinned callers for the PR gate and Verify, the daily protection audit, the weekly input update and the docs book. | [Kiwari CLI](../../tools/kiwari/) · [Starter callers](../../starter/github/) |

## Delivery through Kata

Kata carries a change from a worktree to landing, so Kiwari holds no delivery commands of its own.

- **What goes in:** a committed branch and the intent for the change.
- **What comes out:** a pipeline run and, by default once checks pass, the merged pull request. Kata waits when you asked to review, a question for you is open, or the project forbids it.
- **Who uses it:** you and your agent, through Kata rather than through Kiwari.
- **What it relies on:** the pipeline config and protection below; Kiwari supplies neither submission nor landing.
- **What you can change:** which route Kata takes; Kiwari's own choices are the pipeline, gate and protection settings.

## Pipeline configuration

The config names the commands the pipeline runs, so each project gates changes with its own checks.

- **What goes in:** the lint and format commands declared in `.no-mistakes.yaml`.
- **What comes out:** the Review, Test, Document, Lint, Push, PR and CI steps, each running in a disposable worktree.
- **Who uses it:** the No Mistakes daemon, which runs the configured steps for a submitted change.
- **What it relies on:** a runnable pipeline agent and the gate remote set up in the project.
- **What you can change:** lint and format commands, and the document and review instructions a project adds.

## Pull request gate and Verify

The gate proves a pull request went through the pipeline, and Verify proves the flake builds and lints.

- **What goes in:** a pull request edit, or a push to the default branch for Verify.
- **What comes out:** a required No Mistakes check, and a Verify run over the flake check, lint and build outputs.
- **Who uses it:** GitHub, on pull requests calling the starter caller; Verify also runs in this repository's CI.
- **What it relies on:** the caller pinned to a full Kiwari commit SHA, and protection requiring these checks.
- **What you can change:** gate exemptions for named automation authors, and which checks protection requires.
- Verify restores only unsigned packages compiled in an earlier run, so a later run skips recompiling them. Each job keeps its own cache, and public caches still serve the signed packages.

## Protection

Protection makes the gate and Verify unavoidable, and `kiwari protect --passed` proves they passed on a given head.

- **What goes in:** the heads to check, and the solo or team mode a project asks for.
- **What comes out:** live required checks and rules, or a refusal naming what is missing on those heads. Either complete check set, old or new, counts; a mix never does.
- **Rulesets waived:** when a `rulesets` exception leaves no live set, a head passing every required check of one complete set counts, old or new names; `--gate` accepts one complete set. Live rules still decide when present, and an empty requirement never counts.
- **Who uses it:** Kata, which checks the reviewed head before landing; the daily audit reports drift.
- **What it relies on:** GitHub reach and the exceptions recorded in `checks/protection.yml`.
- **What you can change:** solo or team protection and the recorded exceptions.

## Workflow callers

Callers pin a project to one Kiwari commit, so a lock update moves the gate, audit, update and docs workflows together.

- **What goes in:** a full Kiwari commit SHA, passed to the kiwari CLI.
- **What comes out:** a caller workflow for the PR gate and Verify, the protection audit, the input update or the docs book.
- **Who uses it:** projects adopting Kiwari, through the caller the CLI prints for each.
- **What it relies on:** the reusable workflows in this repository at that commit.
- **What you can change:** the pinned commit, by updating the lock and reprinting the caller.
