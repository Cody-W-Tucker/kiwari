STATUSES = ("draft", "submitted", "approved", "fulfilled", "cancelled")

ALLOWED = {
    "draft": ("submitted", "cancelled"),
    "submitted": ("approved", "cancelled"),
    "approved": ("fulfilled", "cancelled"),
    "fulfilled": (),
    "cancelled": (),
}


class InvalidTransition(ValueError):
    pass
