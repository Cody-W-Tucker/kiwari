if [ "$#" -eq 0 ]; then
  echo "Usage: kiwari open LANGUAGE ..." >&2
  exit 2
fi
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd -P)
kiwari_require_migrated "kiwari open" "$root" || exit 1
"$KIWARI_TOOL_SKILLS"
"$KIWARI_TOOL_AGENTS" init
"$KIWARI_TOOL_RULES" init "$@"
