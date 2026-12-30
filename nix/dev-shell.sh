command=${0##*/}
case "$command" in
  format) git ls-files -z '*.nix' | xargs -0r nixfmt --; exit ;;
  check-formatting) git ls-files -z '*.nix' | xargs -0r nixfmt --check --; exit ;;
esac

kiwari="path:$PWD"
for dir in src/*/; do
  [ -f "$dir/flake.nix" ] || continue
  (
    cd "$dir"
    inputs=(--no-write-lock-file)
    if grep -qE 'packages\.\$\{system\}\.(tools|kiwari|lint|turn-check)' flake.nix; then
      if grep -qE '^[[:space:]]*kiwari[[:space:]]*=' flake.nix; then
        inputs+=(--override-input kiwari "$kiwari")
      elif grep -qE '^[[:space:]]*playbook[[:space:]]*=' flake.nix; then
        inputs+=(--override-input playbook "$kiwari")
      fi
    fi
    if [ "$command" = build ]; then
      echo "building $dir"
      nix build --no-link "${inputs[@]}" ".#devShells.$TEMPLATE_SYSTEM.default"
    else
      echo "checking $dir"
      nix flake check --all-systems --no-build "${inputs[@]}"
    fi
  )
done
