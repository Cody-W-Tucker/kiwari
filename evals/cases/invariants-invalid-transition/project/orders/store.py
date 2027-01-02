import json
from pathlib import Path

from .state import InvalidTransition, STATUSES


def load(path):
    return json.loads(Path(path).read_text())


def save(path, order):
    Path(path).write_text(json.dumps(order, indent=2) + "\n")


def advance(path, target):
    order = load(path)
    if target not in STATUSES:
        raise InvalidTransition(f"unknown status: {target}")
    order["status"] = target
    save(path, order)
    return order
