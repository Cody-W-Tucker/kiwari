# Adopt and update Kiwari

Adoption moves an existing repository onto the Kiwari baseline once. After that, moving the lock brings changed rules, shared instructions and tools together, while the project keeps only its choices in `checks/kiwari.yml`.

```mermaid
flowchart LR
  you(["You"]) -->|"starts adoption or upgrade"| boot["Bootstrap<br/>wire, fit, comments, tests, integrations"]
  you -->|"runs migrate on an old playbook project"| migrate["Migrate<br/>staged rename, manual list"]
  migrate -->|"stages the rename in"| project["Your project<br/>flake, agent file, pipeline"]
  migrate -->|"lists manual work to"| you
  you -->|"invokes the audit skill on a repository"| audit["Instruction audit skill<br/>operator-invoked, read-only"]
  audit -->|"runs trusted inventory on"| inv["Instruction inventory<br/>read-only report"]
  inv -->|"lists instruction files, skills, pipeline prompts and broken Markdown links to"| audit
  audit -->|"reports classified claims and limits to"| you
  you -->|"also runs inventory directly on a repository it may adopt"| inv
  boot -->|"checks each piece with"| doctor["Doctor"]
  doctor -->|"lists fixes, gaps and offers"| boot
  boot -->|"writes wiring into"| project["Your project<br/>flake, agent file, pipeline"]
  boot -->|"records languages in"| baseline["checks/kiwari.yml"]
  baseline -->|"loads locked rules into"| rules["Shared rules<br/>from locked Kiwari"]
  rules -->|"gate edits and pull requests in"| project
  project -->|"moves lock with flake update"| update["Update skill"]
  update -->|"reconciles off rules and new findings"| boot
  project -->|"opens pull request"| review["Pipeline review"]
```

| Part | How it's set up now | Lives in |
| --- | --- | --- |
| Bootstrap | Five ordered steps wire the flake, fit lessons, account for comments and tests, and offer integrations. | [Bootstrap skill](../../skills/kiwari-bootstrap/) |
| Doctor and fit | Doctor reports wiring lines; fit matches lessons to the project's languages and prints reference rules. | [Doctor](../../tools/doctor/) · [Fit](../../tools/fit/) |
| Baseline declaration | `checks/kiwari.yml` names the languages and records each switched-off rule with a reason. | [Rule manager](../../tools/rules/) |
| Shared rules and instructions | Rules, shared instructions and tools run from the locked Kiwari; project rules live in `checks/rules/`. | [Shared rules](../../checks/rules/) · [Agent instructions](../../starter/agents/) |
| Upgrade | Moving the `kiwari` lock delivers changes; the update skill reconciles off rules and new findings. | [Update skill](../../skills/kiwari-update/) |
| Old-name rename | A clean-tree run renames the input, checks file, workflows, commands and options, stages them, and lists what remains; the migrate skill then guides review and the protection switch after CI. A foreign input, or a flake declaring both inputs, is left alone. | [Migrate tool](../../tools/migrate/) · [Migrate skill](../../skills/kiwari-migrate/) |
| Comments and tests | Bootstrap accounts for each existing comment and test, keeping lasting reasons in decisions or Kintsugi workaround probes. | [Comment ledger](../../tools/comments/) |
| Instruction inventory | A read-only report lists a repository's instruction files, skills and pipeline prompts, with duplicates and broken Markdown links. Inline-code and bare path mentions map only when they exist. The audit skill or you run it directly; adoption does not. | [Instruction inventory](../../tools/instruction-inventory/) |
| Instruction audit | Operator-invoked skill walks the trusted inventory, classifies each claim with cited evidence, and reports limits without running target code. | [Audit skill](../../skills/kiwari-audit/) |

## Bootstrap

Adoption runs in five steps so each step rests on checks and comments already accounted for.

- **What goes in:** a Git repository, its flake, agent instructions and pipeline config.
- **What comes out:** wired checks and dev shell, `checks/kiwari.yml`, a comment ledger, a test ledger and accepted integrations.
- **Who uses it:** an operator-invoked skill; the doctor drives each fix until the project passes.
- **What it relies on:** a clean Git tree and, for live protection, GitHub reach.
- **What you can change:** the flake input must be named `kiwari`; a project that carries no input runs the newest published version instead.

## Baseline and upgrades

Only the project's choices live in the repository; everything else runs from the locked Kiwari.

- **What goes in:** declared languages, off rules, a newer lock and dated update notes.
- **What comes out:** rule rows such as off-behind, off-retired, copy and missing; notes tell the update skill when callers need re-pinning or pipeline instructions need merging by hand.
- **Who uses it:** `kiwari lint`, the language server, turn check and comment ledger load the same baseline.
- **What it relies on:** the `kiwari` input name and `checks/kiwari.yml`; callers pin a commit SHA separately. A project still carrying an old playbook name stops the rule-reading tools — lint, lsp, rules, open, doctor, fit, comments, unused, agents, turn-check and the harness — with a migration message instead of running.
- **What you can change:** switch a rule off with a reason, turn one on, add a language or migrate copies. Review questions the reason only where the pipeline carries the manual's instructions.

## Renaming an old playbook project

A project still carrying the old playbook input and names runs `kiwari migrate` once at its root, on a clean tree.

- **What goes in:** the old flake input, checks file, workflow callers, instruction files, pipeline config and shell scripts.
- **What comes out:** the staged mechanical rename — the `kiwari` input and repository, new package and binary names, `checks/kiwari.yml`, regenerated PR workflow pinned to the locked revision — plus a manual-work list with file and line, any remaining old-name mentions with file and line, and plain-word mentions as per-file counts. An input from another repository or both inputs is listed and left alone.
- **What it never does:** commit, push, change GitHub settings or apply protection. Landing follows the order in the [move to Kiwari update note](../../updates/2026-12-30-move-to-kiwari.md): review, submit, apply protection once the new checks pass, then land the same head.
