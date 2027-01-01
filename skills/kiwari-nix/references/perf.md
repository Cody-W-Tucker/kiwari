# Nix evaluation performance

`nixperf` profiles Nix evaluations, compares two profiles, and lints Nix files for slow evaluation patterns. Kiwari bundles `nixperf` in its `tools` dev shell and runs `nixperf lint` during `kiwari lint` on Nix projects. Outside that shell, run `nix run github:ryantm/nixperf -- <command> [flags]`.

## Measure, change, compare

Put profile outputs in a scratch directory (`$scratch`) outside the repository. Profiling disables the eval cache, so each run evaluates from scratch.

1. Profile the slow output before editing:

   ```sh
   nixperf profile -runs 3 -json-out "$scratch/before.json" -out "$scratch/before.md" \
     .#nixosConfigurations.<host>.config.system.build.toplevel.drvPath -- --raw
   ```

2. Read the report: wall time, peak memory, runtime anomalies (`RT001`+), and hotspots.
3. Make one change, or test an input change without editing via `-- --raw --override-input <input>/nixpkgs nixpkgs`.
4. Profile again with identical flags into `after.json`, then compare:

   ```sh
   nixperf compare "$scratch/before.json" "$scratch/after.json"
   ```

5. Keep the change only when eval CPU time or peak memory drops by more than the run-to-run spread. Report both metrics and the run count on each side.

## Reading reports

- Single-run wall time varies by 15% or more, and input fetches skew it. Judge by the median of `-runs 3` or more and by eval CPU time.
- A hotspot on `lib.getExe pkg` or a package attribute usually marks where that package is first evaluated, not slow local code. Look for repeated work instead: multiple `nixpkgs` instances, repeated `import`, or an upstream flake dominating samples.
- Time inside an upstream flake belongs upstream; report it instead of patching around it locally.
- In `compare`, the same `nixpkgs` frame can appear under two labels (`<source>` vs release URL). Ignore paired label shifts and read the metric table.
- `nixperf optimize` runs profiling and linting together, linking static findings to measured hotspots.

## Lint and suppressions

- `kiwari lint` runs `nixperf lint` at warning severity and above in Nix projects. Run `nixperf rules <ID>` to inspect any rule.
- Treat standalone `nixperf lint` suggestions as leads to measure rather than blind rewrites; do not run `lint -fix` indiscriminately across a repository.
- `PERF078` flags a flake input that locks its own `nixpkgs`. Sharing `nixpkgs` via `.follows` can cut memory, but it also changes the package set that input builds against and can forfeit its binary cache. Measure the gain, verify builds, and use `# nixperf: ignore[PERF078]` only when keeping the upstream lock is deliberate.
- `PERF014` can flag a flake's single per-system `import nixpkgs { ... }` as repeated; treat that as a false positive.
