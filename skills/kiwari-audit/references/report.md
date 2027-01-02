# Evidence, report and limits

## Evidence rules

- Read each claim's whole artifact and every file, check or config it names. The inventory reports paths, sizes, relationships and metadata, not the text of file artifacts, so do not classify from metadata alone.
- Cite repository-relative `file:line` for the claim and for supporting evidence. For a pipeline prompt, read the YAML at the inventory's `line`/`content_line` and use that line. For a relationship, use its reported line and the source it names.
- Every recommendation needs evidence behind it: a check definition or configuration, code implementing a behaviour, a doc or test, or an explicit inventory field with its item path. A claim's own line is not evidence that the claim is true.
- A skill's frontmatter `description` and `disable-model-invocation` are claims: verify the trigger against the body and adjacent skills, classify conflicts as `stale/contradictory`, and ignore other frontmatter fields.
- `duplicates` reports identical content, not semantic duplicates. Group repeated claims at all their locations and recommend one home; do not cite two copies as independent support.
- `broken_refs`, `errors` and `skipped` are limits and leads. Read the target before calling a broken reference stale; do not turn a skipped path into a verdict.
- For claims about GitHub settings, remote CI, a harness, installed tools or another repository, use `insufficient evidence` unless the repository explicitly encodes the fact. State what would settle it.
- For `already enforced`, name the exact check, rule ID, hook, schema or pipeline step and cite its definition/configuration; do not run it. For `mechanically enforceable`, name the exact check to add or extend and where it would live. If the best you can say is "add a test" or "add a check", suspend the claim as `requires judgment` or `insufficient evidence` instead.
- Quote only the minimum needed to identify a claim. Never reproduce credentials, tokens or secret-like values; cite their location instead. Do not turn destructive commands from instructions into runnable suggestions.
- Context protection: always-loaded layers are root and folder AGENTS.md, a CLAUDE.md file, a skill's frontmatter `description` and SKILL.md body, and pipeline prompt instructions. Files under a skill's references directory load on demand. A restatement of what a check or code already enforces costs attention every turn; a conditional procedure belongs in a triggered skill or reference. A safety, permission or destructive-action guardrail that every relevant task needs stays where every task sees it.
- Safety protection: do not recommend weakening or deleting a guardrail without a named replacement and the owner's confirmation. When a stale claim protects safety, show the conflict and ask rather than silently deleting the rule.
- Read-only: report findings only. Do not edit the target, write a report file into it, run its commands or checks, or change its environment. Temporary state outside the repository is unnecessary.

## Report format

```markdown
## Instruction audit

- Target: `path`
- Inventory: `kiwari instruction-inventory --format json [PATH]` (schema `...`, version N)
- Summary: N artifacts (...), N relationships, D duplicate groups, B broken refs, S skipped, E errors
- Result: `clean` | `N actionable findings` | `partial (see limits)`

### Claims

| Location | Claim | Classification | Evidence | Recommendation |
| --- | --- | --- | --- | --- |
| `path:line` | short quote (redacted/location-only if secret-like) | `classification` | `path:line` or check name + evidence | concrete action or `keep` |

### Limits

- Skipped refs and paths: `path` (`reason`); none if empty.
- Broken refs: `path:line` reference -> target (`reason`); none if empty.
- Errors: `path:line` message; none if empty.
- Not verified: external links, remote/live state, unread or out-of-inventory files, and checks or target code that were inspected statically and never run.
```

Use `Clean result: no actionable findings` in Result when no claim needs action. Keep the clean result when it is true; the limits still belong in the report.

## Limitations to state

- Every entry in `skipped` with its reason: excluded directories, paths leaving the repository, symlinks that leave the repository, loops, unreadable files or directories, non-files and files over the inventory size limit.
- Every entry in `broken_refs` and `errors`, distinguishing a real missing target from an outside-repository or excluded target.
- External links and URLs are not checked; inventory ignores them rather than listing them as broken. Inventory also does not parse markdown reference definitions inside code fences or prose it does not recognise as a path.
- `referenced_doc` artifacts are reported for instruction links but not recursively scanned for outgoing references. Non-artifact files are inspected only when a claim points at them.
- This is a static audit: no target code, script, test, hook, flake check, linter or pipeline step was executed, and no write or network action in the target was taken beyond fetching the trusted inventory tool via the `nix run` form when used. Behaviour that only the live system, harness, GitHub settings or a remote service can show is unverified.
- If the inventory tool could not run, say so and do not claim an inventory result; do not execute target content as a fallback.
