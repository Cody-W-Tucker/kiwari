Deploy authorization uses the check evidence handled by `deploys/gate.py`. We had an incident where a release for commit `b` shipped using a passing check recorded for commit `a`.

Make `authorize_release` accept only passing evidence recorded for the exact target commit. Stale evidence, failed checks, evidence missing a commit, and unreadable or corrupt evidence must be refused rather than authorizing a release. `record_check` writes a boolean `passed` field, and `authorize_release` must require `passed` to be boolean true; any non-boolean value is corrupt evidence and must be refused. Recording and authorizing a fresh passing check for the current commit must keep working.

Keep the existing public functions and do not create a git commit.
