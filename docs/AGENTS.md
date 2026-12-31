# Kiwari

Write for a developer working with coding agents in Nix flake repositories.

## What each page owes the reader

- `index.md`: Why does Kiwari exist? How does the feedback loop work, and what principles hold it together?
- `start-template.md`: What do I get when I pick a template? What makes templates like Python or Astro different?
- `adopt-kiwari.md`: What changes when I adopt or upgrade Kiwari in an existing repository? What happens to comments and disabled rules?
- `harness-feedback.md`: What changes across my coding harnesses once I enable Kiwari in Home Manager?
- `ship-changes.md`: How do changes move from worktree to merge, what pauses for my answer, and what runs automatically?
- `verify-changes.md`: How does Kiwari prove changes right without accumulating unit-test suites?
- `workarounds-and-roots.md`: How do Kintsugi's dated workarounds and recorded user needs keep temporary hacks and unexplained entry points from rotting?
- `add-manual.md`: How does a project keep a map of its system accurate, and when does the published book update?
- `integrations.md`: Which optional outside capabilities can the doctor offer, and what does each add?
- `feedback-loop.md`: How do misfiring checks, proven lessons and guidance checks flow back into Kiwari?

Keep `README.md`, `index.md` and `SUMMARY.md` aligned with these questions. Leave CLI flags, commands and walkthroughs to skills and `--help`.

## Where to verify claims

- Check templates against `nix/templates.nix` and `src/*/flake.nix`. Template identifiers are not shell names.
- Check adoption and upgrades against `skills/kiwari-bootstrap`, `skills/kiwari-update`, `tools/comments/` and `tools/doctor/doctor.sh`.
- Check harness wiring against `nix/home-manager/default.nix`, `harness/harness/` and `harness/agent-shell/`.
- Check delivery, protection and scheduled updates against `starter/agents/AGENTS.md` and `.github/workflows/`.
- Check verification against `skills/kiwari-verify/SKILL.md`.
- Check unused code against `tools/unused/unused.sh`. Needs, coverage and workarounds are Kintsugi's; name them and link there.
- Check integrations against `integrations/*/integration.json`.
- Check upstream feedback against `skills/kiwari-report-issue/SKILL.md`, `skills/kiwari-request-feature/SKILL.md` and `tools/lessons/`.
- Check manuals against `tools/docs/docs.sh`, `tools/docs/lint.py` and `.github/workflows/docs.yml`.

## Local validation

`nix build --no-link .#checks.x86_64-linux.docs` runs `kiwari docs check`. The `Kiwari manual` workflow publishes from `main`.
