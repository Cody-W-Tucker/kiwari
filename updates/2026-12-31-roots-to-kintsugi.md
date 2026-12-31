# Host coverage moved to Kintsugi

`kiwari roots` did two jobs. The report on what NixOS hosts run is now `kin`, in Kintsugi beside the needs it reads, and a root is now called a component. The report on code nothing calls stays here as `kiwari unused`. `kiwari roots` only names the replacements.

| Before | Now |
| --- | --- |
| `kiwari roots` on hosts | `kin coverage` |
| `kiwari roots added` | `kin coverage --changed` |
| `kiwari roots needs` | `kin needs` |
| `kiwari roots` on code | `kiwari unused` |

## Apply it

A project without `nixosConfigurations` only needs step 4. Needs themselves do not change.

1. Add the `kintsugi` input with `inputs.nixpkgs.follows = "nixpkgs"` and `inputs.kiwari.follows = ""`, and set `inputs.kintsugi.follows = "kintsugi"` on the `kiwari` input.
2. Add `inputs.kintsugi.packages.${system}.kin` to the default dev shell.
3. In `.no-mistakes.yaml`, replace `kiwari roots added` with `kin coverage --changed` in `review.path_instructions`, as the nixos-vps template does. No Mistakes reads it from the default branch, so it takes effect once this change is merged.
4. Replace `kiwari roots` in `AGENTS.md` with `kiwari unused` for code or `kin coverage` for hosts.
