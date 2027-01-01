# NixOS modules and review

NixOS and Home Manager modules evaluate together and merge by option type. Import order is not execution order, and values merge rather than overwrite imperatively.

## Module-system pitfalls

1. **Use module primitives instead of ad hoc Nix logic.**
   - Use `imports = [ ... ]` rather than manual module-import glue.
   - Use `lib.mkIf` instead of top-level `if` for conditional config.
   - Use `lib.mkMerge`, `lib.mkDefault`, `lib.mkBefore`, `lib.mkAfter`, and `lib.mkForce` when merge semantics or priority matter.
2. **Do not read `config` too early.** Reading merged `config` values in top-level `let` bindings risks infinite recursion or strictness traps; gate the module body with `config = lib.mkIf config.<path> { ... };` instead.
3. **Do not over-engineer custom options.** Add custom options when multiple hosts share a feature, an `enable` toggle is needed, or defaults plus overrides form a real interface. Skip them when direct module assignments are clearer.
4. **Keep packages out of modules.** Files that build derivations belong with packages, not mixed into NixOS or Home Manager module trees.
5. **Treat timer offsets as load shaping, not mutual exclusion.** Separate `OnCalendar` schedules do not prevent overlap when a job runs long. Encode explicit systemd coordination (`After`, `Conflicts`, conditions, or a shared lock).
6. **Never bind-mount a mock over a Coreutils binary.** Multi-call Coreutils installations resolve commands such as `sleep`, `rm`, `uname`, and `cat` to the same executable, so a bind-mounted mock can recurse into itself and exhaust host memory. Inspect paths with `readlink -f`, and put mocks in a temporary directory first on `PATH` (or inject explicit paths in a disposable copy) instead.

## Evidence for changes and audits

- **Read before citing.** Open every file you reference; a search hit is not a reading. For an inventory, name exact paths instead of wildcard summaries.
- **Verify option semantics in source.** Check upstream or local module definitions and cite the complete attribute path before recommending a Nix option.
- **Evaluate merged config.** When merge semantics determine a value or policy, evaluate the result (for example `nix eval --json .#nixosConfigurations.<host>.config.<option>`) and state clearly whether a claim is evaluated or source-read.
- **Trace module argument wiring.** Verify that required module arguments are passed through `specialArgs` or `extraSpecialArgs` on both NixOS and Home Manager sides.
- **Report exact locked dependencies.** Inspect `flake.nix`, `flake.lock`, and package resolution to give exact revisions and timestamps when auditing versions.
- **Prove runtime and network claims where they run.** Reading source does not prove runtime behavior, and client-side reachability must be checked from the affected client; mark anything unobserved as unverified.
