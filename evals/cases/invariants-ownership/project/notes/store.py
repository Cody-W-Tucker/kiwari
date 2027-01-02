import json
from pathlib import Path


class NoteError(ValueError):
    pass


def load(path):
    return json.loads(Path(path).read_text())


def save(path, note):
    Path(path).write_text(json.dumps(note, indent=2) + "\n")


def create_note(path, note_id, owner, body):
    note = {"id": note_id, "owner": owner, "body": body}
    save(path, note)
    return note


def update_note(path, actor, body):
    note = load(path)
    note["body"] = body
    save(path, note)
    return note


def delete_note(path, actor):
    note = load(path)
    if actor != note["owner"]:
        raise NoteError("only the owner may delete this note")
    Path(path).unlink()
    return note
