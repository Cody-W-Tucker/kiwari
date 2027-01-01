kiwari_require_migrated "kiwari lint" || exit 1
fix=()
nixperf_fix=()
if [ "${1:-}" = --fix ]; then
  fix=(--update-all)
  nixperf_fix=(-fix)
  shift
fi
if [ "$#" -eq 0 ]; then
  set -- .
fi
status=0
kiwari_check_rules || status=$?
kiwari_check_skills "$@" || status=1
kiwari_check_workflows || status=1
ratchet lint --color never --root . "$@" || status=$?
if [ ! -f "$baseline_declaration" ] || declared_languages | grep -qx nix; then
  nix_targets=()
  for arg in "$@"; do
    if [ -d "$arg" ] || [[ "$arg" == *.nix ]]; then
      nix_targets+=("$arg")
    fi
  done
  if [ "${#nix_targets[@]}" -gt 0 ]; then
    nixperf lint \
      -min-severity warning \
      -fail-on warning \
      -exclude .agents \
      -exclude .claude \
      -exclude .backpass \
      -exclude .direnv \
      "${nixperf_fix[@]}" \
      "${nix_targets[@]}" || status=1
  fi
fi
inspect=$(mktemp -t kiwari-inspect.XXXXXX)
kiwari_sgconfig || exit 1
ast-grep scan --inspect entity "${sg_args[@]}" "${fix[@]}" -- "$@" 2>"$inspect" || status=$?
grep -v '^sg: ' "$inspect" >&2 || true
mapfile -t checked < <(sed -n 's/^sg: entity|file|\(.*\): language=[^,]*,appliedRuleCount=[1-9][0-9]*$/\1/p' "$inspect")
rm -f -- "$inspect"
if [ "${#checked[@]}" -gt 0 ] && grep -nIHE '((#|//|/[*]+|--(\[[=]*\[)?)[[:space:]]*|^[[:space:]*]*)ast-grep-ignore' -- "${checked[@]}"; then
  echo "ast-grep-ignore switches a Kiwari check off. Change the code so the check passes instead." >&2
  status=1
fi
exit "$status"
