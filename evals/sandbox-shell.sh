set -euo pipefail
args=("$@")
cwd=$PWD
case "$cwd" in
  "$SKILL_EVAL_WORKDIR" | "$SKILL_EVAL_WORKDIR"/*) ;;
  *) cwd=$SKILL_EVAL_WORKDIR ;;
esac
network=()
if [ "${SKILL_EVAL_SHELL_NETWORK:-0}" != 1 ]; then
  network=(--unshare-net)
fi
mounts=(
  --ro-bind-try /run/current-system/sw /run/current-system/sw
  --ro-bind-try /bin /bin
  --ro-bind-try /usr /usr
  --ro-bind-try /etc/ssl /etc/ssl
  --bind "$SKILL_EVAL_WORKDIR" "$SKILL_EVAL_WORKDIR"
  --proc /proc
  --dev /dev
  --tmpfs /tmp
  --dir /tmp/eval-home
)
store_paths=()
read -r -a store_paths <<< "${SKILL_EVAL_STORE_PATHS:-}" || true
for store_path in "${store_paths[@]}"; do
  mounts+=(--ro-bind "$store_path" "$store_path")
done
for file in /etc/resolv.conf /etc/hosts /etc/passwd /etc/group; do
  if [ -e "$file" ]; then
    mounts+=(--ro-bind-try "$(readlink -f "$file")" "$file")
  fi
done
exec "$SKILL_EVAL_BWRAP" \
  --die-with-parent \
  --new-session \
  --unshare-pid \
  --unshare-ipc \
  --unshare-uts \
  "${network[@]}" \
  "${mounts[@]}" \
  --chdir "$cwd" \
  --clearenv \
  --setenv HOME /tmp/eval-home \
  --setenv TMPDIR /tmp \
  --setenv PATH "$SKILL_EVAL_SANDBOX_PATH" \
  --setenv LANG C.UTF-8 \
  --setenv LC_ALL C.UTF-8 \
  --setenv TERM dumb \
  --setenv NO_COLOR 1 \
  --setenv GIT_CONFIG_NOSYSTEM 1 \
  --setenv GIT_CONFIG_GLOBAL /dev/null \
  --setenv GIT_AUTHOR_NAME "Eval Agent" \
  --setenv GIT_AUTHOR_EMAIL "agent@example.invalid" \
  --setenv GIT_COMMITTER_NAME "Eval Agent" \
  --setenv GIT_COMMITTER_EMAIL "agent@example.invalid" \
  -- "$SKILL_EVAL_BASH" --noprofile --norc "${args[@]}"
