# Tools enforce standards so agents focus on work

Every rule written in prose costs agent attention on every session and still drifts over time.

Kiwari replaces piled-up advice with deterministic checks, starter templates and a pull-request pipeline delivered through one `flake.lock` update. Kiwari answers one question about a change: is it good? Kata answers the other: what happens next?

## The loop

You start a project from a template or adopt Kiwari in an existing repository. While your agent works, editor diagnostics, command guards and end-of-turn checks catch mistakes in the moment. When the work is ready, No Mistakes reviews, tests, updates the manual and lints the branch in an isolated worktree. Kata then merges by default once checks pass, and waits when you asked to review, a question for you is open, or the project forbids it. Kiwari only proves the reviewed head passed. Recurring lessons graduate back into the locked Kiwari so every project improves together.

```mermaid
flowchart LR
    work["<b>Work</b><br/>Agent edits in a worktree<br/>Editor + command + turn guards"]
    gate["<b>No Mistakes</b><br/>Review -> Test -> Document -> Lint"]
    kata["<b>Kata</b><br/>Merges by default once checks pass<br/>Exact reviewed head"]
    lock["<b>Locked Kiwari</b><br/>One flake.lock update<br/>ships improvements everywhere"]
    work --> gate --> kata --> lock
    lock -. "Rules, skills & tools" .-> work
```

## How it works

| Rule | Here |
| --- | --- |
| Tools over prose | Agents work freely and hear from a check only when code breaks a rule. |
| One lock delivers everything | Moving the `kiwari` input updates starter rules, shared agent instructions and tools together. |
| No local forks of shared rules | A project adds domain rules beside the baseline, never copies or shadows Kiwari rules. |
| Real scenarios over redundant tests | Agents drive the affected user workflow directly instead of accumulating mock-heavy test suites. |
| The pipeline verifies every change | The agent that writes a change never verifies it; Kiwari proves the reviewed head passed, and Kata decides when it lands. |

Read the manual by what you are doing:

- **Getting started:** [templates](start-template.md), [adoption and updates](adopt-kiwari.md), [coding harnesses](harness-feedback.md).
- **Day-to-day workflow:** [checking and shipping](ship-changes.md), [verifying user workflows](verify-changes.md), [workarounds and components](workarounds-and-roots.md), [manuals](add-manual.md).
- **Growing the system:** [optional integrations](integrations.md), [feeding lessons upstream](feedback-loop.md).
