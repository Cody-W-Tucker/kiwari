# Agent instructions

This project started from the Kiwari `shell` template.

## Map and needs

The code is the map: `git grep` and the language server's references show what calls what.
Run these tools by hand: `kiwari unused` reports only Python, Go and JavaScript.

## Done

A change is done when `nix flake check` and `shellcheck` on every changed script pass.

## Kiwari

Before your first edit in a session, run `nix run --inputs-from . kiwari -- agents show` and follow its output as part of this file.
It says what the checks expect, how documentation is handled, where decisions go and how work is reported.
Do not copy its text here: it comes from the Kiwari version this project runs, so an update brings the new text with it.
Where this file says something different about this project, this file wins.
