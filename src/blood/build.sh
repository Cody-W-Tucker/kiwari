set -eo pipefail
export HOME="$TMPDIR"
blood lint
blood test
mkdir -p "$out/bin"
blood build --offline -o "$out/bin/hello"
