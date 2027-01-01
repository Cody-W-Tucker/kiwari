set -eo pipefail
mkdir -p "$out/bin"
tar -xzf "$src" -C "$out/bin"
