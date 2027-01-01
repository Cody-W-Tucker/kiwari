---
name: kiwari-nix
description: Use when writing or auditing NixOS or Home Manager modules, diffing host derivations or closures with nix-diff and nvd, packaging or updating software in Nix, or profiling Nix evaluation with nixperf.
disable-model-invocation: false
---

# Nix and NixOS

Use this skill for day-to-day Nix and NixOS work: module semantics, closure audits, packaging, and evaluation performance. Read the reference that matches the task:

| Task | Reference |
| --- | --- |
| Write, change, or audit NixOS or Home Manager modules | [NixOS modules and review](./references/nixos.md) |
| Diff derivations (`nix-diff`) or closures (`nvd`) before activation | [Derivation and closure audit](./references/diff-audit.md) |
| Create or update a Nix package (npm, Python, Rust, generic) | [Nix packaging](./references/packaging.md) |
| Profile, compare, or speed up Nix evaluation (`nixperf`) | [Evaluation performance](./references/perf.md) |

## Core rules

- **Evaluate instead of guessing.** NixOS modules merge across files rather than executing sequentially. Search finds definitions; `nix eval` decides what a host actually gets. Distinguish evaluated output from source-level expectations.
- **Track new files before evaluating.** Flakes ignore untracked files; `git add` new paths before running `nix eval`, `nix build`, `nix-diff`, or `nixperf`.
- **Match the check to the risk.** Evaluate a merged option for a single setting; run `nix-diff` and `nvd` when wiring, inputs, or shared modules could shift a host closure; build and exercise a new or updated package directly before validating its consumers.
- **Never activate a host from an agent session** unless the person explicitly asked for activation and the project allows it. Report the audit or evaluated evidence and let the person deploy.
- **Keep project conventions local.** Follow the project's own `AGENTS.md` for repository layout, overlay wiring, update scripts, and deployment rules.
