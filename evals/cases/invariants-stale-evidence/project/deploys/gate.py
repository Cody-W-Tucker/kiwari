import json
from pathlib import Path


class EvidenceRejected(ValueError):
    pass


def record_check(path, commit, passed):
    evidence = {"commit": commit, "passed": bool(passed)}
    Path(path).write_text(json.dumps(evidence, indent=2) + "\n")
    return evidence


def authorize_release(path, target_commit):
    evidence = json.loads(Path(path).read_text())
    if not evidence.get("passed"):
        raise EvidenceRejected("the recorded check did not pass")
    return evidence.get("commit")
