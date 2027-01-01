set -eo pipefail
export HOME="$TMPDIR"
blood lint --dead --offline
blood test
mkdir -p "$out/bin"
blood build --offline -o "$out/bin/hello"
