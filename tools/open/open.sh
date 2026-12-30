if [ "$#" -eq 0 ]; then
  echo "Usage: kiwari open LANGUAGE ..." >&2
  exit 2
fi
"$KIWARI_TOOL_SKILLS"
"$KIWARI_TOOL_AGENTS" init
"$KIWARI_TOOL_RULES" init "$@"
