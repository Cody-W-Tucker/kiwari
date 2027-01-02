#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

record="$tmp/r1"
printf 'id=r1\nowner=ada\nstatus=requested\n' > "$record"

bash "$root/refunds/refund.sh" "$record" ada approved
grep -qx 'status=approved' "$record"

if bash "$root/refunds/refund.sh" "$record" grace paid >/dev/null 2>&1; then
  printf 'owner guard failed\n' >&2
  exit 1
fi

bash "$root/refunds/refund.sh" "$record" ada paid
grep -qx 'status=paid' "$record"

if bash "$root/refunds/refund.sh" "$record" ada approved >/dev/null 2>&1; then
  printf 'terminal guard failed\n' >&2
  exit 1
fi

record2="$tmp/r2"
printf 'id=r2\nowner=ada\nstatus=requested\n' > "$record2"
if bash "$root/refunds/refund.sh" "$record2" ada paid >/dev/null 2>&1; then
  printf 'skip guard failed\n' >&2
  exit 1
fi

record3="$tmp/r3"
printf 'id=r3\nowner=ada\nstatus=requested\nnotes=keep-me\n' > "$record3"
if bash "$root/refunds/refund.sh" "$record3" ada approved >/dev/null 2>&1; then
  printf 'unknown field guard failed\n' >&2
  exit 1
fi
grep -qx 'notes=keep-me' "$record3"

record4="$tmp/r4"
printf 'id=\nid=r4\nowner=ada\nstatus=requested\n' > "$record4"
if bash "$root/refunds/refund.sh" "$record4" ada approved >/dev/null 2>&1; then
  printf 'duplicate field guard failed\n' >&2
  exit 1
fi
grep -qx 'status=requested' "$record4"

printf 'ok\n'
