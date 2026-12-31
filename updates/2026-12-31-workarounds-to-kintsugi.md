# Workarounds moved to Kintsugi

A workaround runs out because time passed or upstream moved, and then someone has to act, so declaring, noticing and removing them are now Kintsugi's. Kiwari no longer has `kiwari.workarounds`, `nixosModules.workarounds`, `homeManagerModules.workarounds`, the re-exported `needs` modules or the `kiwari-workarounds` skill, and `lib.workaround`, `lib.workaroundChecks` and `lib.workaroundProbes` only say where they went. Kiwari no longer has a `kintsugi` input.

## Without `nixosConfigurations`

1. In `flake.nix`, delete the `// inputs.kiwari.lib.workaroundChecks { ... }` block, and the `loadWorkarounds` and `needs` bindings only it used.
2. Delete `workarounds.nix` if it declares nothing. Keep `needs.nix`: `kiwari unused` reads it. For a workaround it does declare, record its reason, upstream link and review date where the project keeps decisions.

## With `nixosConfigurations`

1. Follow `2026-12-31-roots-to-kintsugi.md` first for the `kintsugi` input and `kin`, and remove `inputs.kintsugi.follows` from the `kiwari` input if you set it, which no longer has that input.
2. Import `inputs.kintsugi.nixosModules.workarounds` and `inputs.kintsugi.homeManagerModules.workarounds` instead of Kiwari's, and set `kintsugi.today` instead of `kiwari.today`.
3. Rename every `kiwari.workarounds` to `kintsugi.workarounds`. The fields are the same.
4. Delete `inputs.kiwari.lib.workaroundProbes self.nixosConfigurations` from `checks`. `kin workarounds --test` runs the probes.
