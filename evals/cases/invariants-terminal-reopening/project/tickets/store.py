import json
from pathlib import Path

STATUSES = ("open", "in_progress", "resolved", "closed", "cancelled")
TERMINAL = ("closed", "cancelled")
ALLOWED = {
    "open": ("in_progress", "resolved", "cancelled"),
    "in_progress": ("resolved", "cancelled"),
    "resolved": ("closed", "open"),
    "closed": (),
    "cancelled": (),
}


class InvalidMove(ValueError):
    pass


def load(path):
    return json.loads(Path(path).read_text())


def save(path, ticket):
    Path(path).write_text(json.dumps(ticket, indent=2) + "\n")


def move(path, target):
    ticket = load(path)
    if target not in STATUSES:
        raise InvalidMove(f"unknown status: {target}")
    if ticket["status"] in TERMINAL:
        raise InvalidMove(f"{ticket['status']} is final")
    if target not in ALLOWED[ticket["status"]]:
        raise InvalidMove(f"cannot move from {ticket['status']} to {target}")
    ticket["status"] = target
    save(path, ticket)
    return ticket


def reopen(path):
    ticket = load(path)
    if ticket["status"] not in STATUSES:
        raise InvalidMove(f"unknown status: {ticket['status']}")
    ticket["status"] = "open"
    save(path, ticket)
    return ticket
