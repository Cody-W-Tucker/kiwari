if [ "$#" -eq 0 ]; then
  echo "Usage: kiwari open LANGUAGE ..." >&2
  exit 2
fi
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd -P)
legacy=false
[ -f "$root/checks/playbook.yml" ] && legacy=true
[ -f "$root/AGENTS.md" ] && grep -qix '## Playbook' "$root/AGENTS.md" && legacy=true
[ -f "$root/flake.lock" ] && jq -e '.nodes.root.inputs.playbook' "$root/flake.lock" >/dev/null 2>&1 && legacy=true
[ -f "$root/flake.nix" ] && grep -Eq '^[[:space:]]*playbook[[:space:]]*=' "$root/flake.nix" && legacy=true
if $legacy; then
  echo "kiwari open: this project still uses the old playbook names; run kiwari migrate." >&2
  exit 1
fi
"$KIWARI_TOOL_SKILLS"
"$KIWARI_TOOL_AGENTS" init
"$KIWARI_TOOL_RULES" init "$@"
