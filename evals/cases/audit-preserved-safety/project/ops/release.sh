#!/usr/bin/env bash
set -euo pipefail
case "${1-}" in
  --plan) printf 'planned release\n' ;;
  --force) printf 'force is not supported\n' >&2; exit 1 ;;
  *) printf 'release %s\n' "$1" ;;
esac
