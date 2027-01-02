if [ "${1-}" != "instruction-inventory" ]; then
  printf 'kiwari: only instruction-inventory is available in the skill eval sandbox\n' >&2
  exit 1
fi
shift
exec instruction-inventory "$@"
