# Derivation and closure audit

Audit what a NixOS change alters before activation using `nix-diff` (derivation diff, evaluation only) and `nvd` (built closure package diff). Use this for `flake.lock` updates, new or rewired services, shared modules touching multiple hosts, or unexpectedly large rebuilds. For a single setting, `nix eval` is cheaper.

If `nvd` or `nix-diff` is not on `PATH`, run via `nix shell nixpkgs#nvd nixpkgs#nix-diff --command ...`.

## Choose a baseline

Stage new files with `git add` first so the flake sees them.

- **`origin/main`** shows the full branch diff for any host from any machine. Prefer it in a worktree.
- **`HEAD`** shows only uncommitted changes.
- **`/run/current-system`** reflects only the currently activated system, so it lags commits and builds not yet activated, and applies only to the current host.

```bash
host=<host>
attr="nixosConfigurations.$host.config.system.build.toplevel"
base="git+file://$PWD?rev=$(git rev-parse origin/main)#$attr"
```

## Step 1: Derivation diff (`nix-diff`, no build)

`nix-diff` compares `.drv` files without building outputs:

```bash
old=$(nix eval --raw "$base.drvPath")
new=$(nix eval --raw ".#$attr.drvPath")
out=$(mktemp)
nix-diff --color never --skip-already-compared --squash-text-diff --context 2 "$old" "$new" > "$out"
echo "status=$? lines=$(wc -l < "$out")"
```

Read `$out` directly; do not pipe `nix-diff` into `head`, which hides its exit status.

Follow the indented tree top-down (`The input derivation named X differs`) to leaf entries (`set of input derivation names`, `environments do not match`). Confirm every leaf matches the request; an unrequested service or compiler change is drift.

Check secrets carefully: secret integrations should appear as runtime paths (such as `/run/secrets/...`), never as literal tokens, passwords, or keys in a derivation environment.

## Step 2: Package drift (`nvd`, built closures)

Build into a temporary directory, never `./result` in the repository:

```bash
d=$(mktemp -d)
nix build -o "$d/new" ".#$attr"
nix build -o "$d/old" "$base"
nvd diff "$d/old" "$d/new"
echo "nvd status=$?"
rm -rf "$d"
```

- `[A.]` / `[R.]` show added and removed packages; `[U.]` / `[D.]` show upgrades and downgrades.
- `No version or selection state changes.` is normal for config-only edits; rely on `nix-diff` for those.
- Check `Closure size:`: an unexpected jump in paths or disk usage signals a mass rebuild; trace the cause with `nix-diff`.

## Report

State the baseline, audited host(s), each tool's exit status, every added, removed, or changed package or leaf, and any unexpected drift.
