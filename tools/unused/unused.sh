usage() {
  cat <<'EOF'
Usage: kiwari unused

List the project's Python, Go and JavaScript code that nothing in the project
calls, found by the language's own dead-code tool from the dev shell, minus
the servedBy names of needs.nix: each is dead, or something outside calls it
and its need is undeclared.

What NixOS hosts run and no need explains is `kin coverage`, from Kintsugi.

This is a report: it always exits 0.
EOF
}

case ${1-} in
  -h | --help)
    usage
    exit 0
    ;;
  "") ;;
  *)
    usage >&2
    exit 2
    ;;
esac

root=$(git rev-parse --show-toplevel 2>/dev/null || pwd -P)
cd "$root"
kiwari_require_migrated "kiwari unused" "$root" || exit 1
printed=0

heading() {
  [ "$printed" -eq 0 ] || echo
  printed=1
  printf '%s\n' "$1"
}

served() {
  [ -f needs.nix ] || return 0
  nix eval --json --file needs.nix --apply \
    'n: let v = if builtins.isFunction n then n { } else n; in builtins.concatMap (x: x.servedBy or [ ]) (builtins.attrValues v)' 2>/dev/null |
    jq -r '.[]' 2>/dev/null || true
}

unexplained() {
  local names=$1
  if [ -s "$names" ]; then
    grep -vwF -f "$names" || true
  else
    cat
  fi
}

report_code() {
  local language=$1 tool=$2 found=$3 names=$4
  found=$(unexplained "$names" <<<"$found" | sed '/^[[:space:]]*$/d')
  [ -n "$found" ] || return 0
  heading "$language code nothing in the project calls ($tool). Each is dead, so delete it, or something outside calls it, so name it in the servedBy of a need in needs.nix:"
  printf '%s\n' "$found" | sed 's/^/  /'
}

missing_tool() {
  heading "$1: $2 is not on PATH, so its unused code is not listed. $3"
}

code() {
  local names files
  names=$(mktemp)
  served >"$names"

  files=$(git ls-files '*.py' 2>/dev/null || true)
  if [ -n "$files" ]; then
    if command -v vulture >/dev/null; then
      report_code Python vulture "$(xargs vulture --min-confidence 60 <<<"$files" 2>/dev/null || true)" "$names"
    else
      missing_tool Python vulture "the Kiwari python template's dev shell carries it."
    fi
  fi

  if [ -n "$(git ls-files '*.go' 2>/dev/null || true)" ]; then
    if command -v deadcode >/dev/null; then
      report_code Go deadcode "$(deadcode ./... 2>/dev/null || true)" "$names"
    else
      missing_tool Go deadcode "the Kiwari go template's dev shell carries it, from gotools."
    fi
  fi

  if [ -f package.json ]; then
    if [ -x node_modules/.bin/knip ]; then
      report_code JavaScript knip "$(node_modules/.bin/knip --no-progress --reporter compact 2>/dev/null || true)" "$names"
    else
      missing_tool JavaScript knip "Add it to devDependencies with your package manager."
    fi
  fi

  rm -f "$names"
}

code
[ "$printed" -eq 1 ] || echo "No unused code found by a dead-code tool here."
exit 0
