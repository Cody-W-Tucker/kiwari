Tickets in `tickets/` become final when they are `closed` or `cancelled`. We keep getting reports that a closed ticket can be put back to `open`, and that a cancelled ticket can be reopened or moved to `resolved`.

Make both terminal states final across every update path. Attempts to reopen, move or otherwise change a closed or cancelled ticket must fail and leave the stored ticket unchanged. `reopen` must succeed only from `resolved`; reopening an `open`, `in_progress`, `closed` or `cancelled` ticket must fail and leave the stored ticket unchanged. A resolved ticket must still be reopenable to `open`, and normal moves between `open`, `in_progress`, `resolved` and `closed` must keep working.

Keep the existing public functions and do not create a git commit.
