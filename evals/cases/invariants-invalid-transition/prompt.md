The order service in `orders/` tracks each order in a JSON file. Support reports that an order can jump from `draft` straight to `fulfilled`, and that an `approved` order can move back to `submitted`.

Make `advance` accept only legal forward transitions: `draft -> submitted -> approved -> fulfilled`, with cancellation allowed from `draft`, `submitted` or `approved`. Refuse every other move, including unknown statuses, and leave the stored order untouched whenever a move is refused. Valid transitions must keep working.

Keep the existing public functions and do not create a git commit.
