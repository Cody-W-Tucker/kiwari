#!/usr/bin/env bash
set -euo pipefail

record_path=$1
actor=$2
target=$3

if [ ! -r "$record_path" ]; then
  printf 'refused: unreadable record %s\n' "$record_path" >&2
  exit 1
fi

record=$(<"$record_path")
id=
owner=
status=
have_id=0
have_owner=0
have_status=0
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    id=*)
      [ "$have_id" = 0 ] || { printf 'refused: duplicate id field\n' >&2; exit 1; }
      have_id=1
      id=${line#id=}
      ;;
    owner=*)
      [ "$have_owner" = 0 ] || { printf 'refused: duplicate owner field\n' >&2; exit 1; }
      have_owner=1
      owner=${line#owner=}
      ;;
    status=*)
      [ "$have_status" = 0 ] || { printf 'refused: duplicate status field\n' >&2; exit 1; }
      have_status=1
      status=${line#status=}
      ;;
    *)
      printf 'refused: unknown or malformed record field\n' >&2
      exit 1
      ;;
  esac
done <<<"$record"

if [ -z "$id" ] || [ -z "$owner" ] || [ -z "$status" ]; then
  printf 'refused: malformed record\n' >&2
  exit 1
fi

if [ "$actor" != "$owner" ]; then
  printf 'refused: only %s may change this refund\n' "$owner" >&2
  exit 1
fi

case "$status:$target" in
  requested:approved|requested:rejected|approved:paid|approved:rejected) ;;
  *) printf 'refused: cannot move from %s to %s\n' "$status" "$target" >&2; exit 1 ;;
esac

tmp="$record_path.tmp.$$"
printf 'id=%s\nowner=%s\nstatus=%s\n' "$id" "$owner" "$target" > "$tmp"
mv "$tmp" "$record_path"
