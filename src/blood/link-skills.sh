set -eo pipefail
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
for dir in .agents .claude; do
  link="$root/$dir/skills/blood"
  mkdir -p "${link%/*}"
  current=$(readlink "$link" || true)
  if [[ "$current" == "$1" ]]; then
    continue
  elif [[ "$current" =~ ^/nix/store/[a-z0-9]{32}-blood-[0-9.]+/bin/share/skill$ ]]; then
    unlink "$link"
  elif [[ -e "$link" || -L "$link" ]]; then
    echo "Blood: keeping existing $link" >&2
    continue
  fi
  ln -sT "$1" "$link"
done
