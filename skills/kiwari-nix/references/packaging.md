# Nix packaging

Create or update Nix packages with reproducible inputs and a behavioral check against the built output. Follow the project's `AGENTS.md` for directory layout, overlay wiring, and update scripts.

## Create a package

1. **Define success first.** Name the CLI command, library import, or runtime behavior the package must support and a focused check that exercises it.
2. **Prototype only when uncertain.** When dependencies or build steps are unclear, experiment in a temporary Nix shell and scratch directory outside the repo using the project's locked inputs. Skip prototyping for straightforward updates or known patterns.
3. **Write a clean `callPackage` derivation.** Stage new files with `git add` so flakes see them.
4. **Build and replay the check against the result.** Run `nix build --no-link .#<package>` (or the project's package attribute), fix sandbox build failures, then run the focused check against the built output. A passing dev-shell prototype does not prove a sandboxed Nix build, and a successful build does not prove runtime behavior.
5. **Validate consumers.** Evaluate or exercise consumers that use the package, and report what passed and what remains unverified.

## Update a package

Update `version`, source fields (`rev`/`tag`/`url`), and SRI hashes:

- **Prefetch:** run `nix-prefetch-url --type sha256 --unpack <url>` and `nix hash convert --hash-algo sha256 <hash>`.
- **Empty hash:** set `hash = "";` (and `npmDepsHash = "";` or `cargoHash = "";` as needed), run `nix build`, and paste the reported SRI hash.

## Ecosystem recipes

### npm (`buildNpmPackage`)

- Fetch registry tarballs with `fetchzip` from `https://registry.npmjs.org/<pkg>/-/<name>-${version}.tgz`.
- Regenerate `package-lock.json` for the target version with `npm i --package-lock-only <pkg>@"$version"`, remove the temporary `package.json`, and copy the lockfile in `postPatch` (`cp ${./package-lock.json} package-lock.json`).
- Update both `hash` and `npmDepsHash`. Set `dontNpmBuild = true;` for pre-built packages, pin `nodejs` when required, and use `wrapProgram` in `postInstall` for runtime environment variables.

### Python (`buildPythonPackage`)

- Use `pyproject = true;` with `build-system`, `dependencies`, and `optional-dependencies` matching `pyproject.toml`.
- Set `sourceRoot` when the package root sits below the repository root, and add `rustPlatform` helpers for Rust-backed extensions.
- For unsatisfied constraints, investigate first: use `pythonRelaxDeps` when a packaged version is strictly newer than the constraint, or `pythonRemoveDeps` only after confirming an unavailable dependency is unused.
- Keep `pythonImportsCheck` (or a focused check) active. For dropped Python versions, check `pkg ? meta.problems.unsupportedPython` rather than `pkg.disabled`.

### Rust (`rustPlatform.buildRustPackage`)

- Vendor dependencies via `cargoHash`, set `sourceRoot` for workspace subdirectories, and supply required `nativeBuildInputs` (such as `pkg-config`) and `buildInputs` (such as `openssl`).
- Setting `doCheck = false;` when upstream tests require network or host state never proves the binary works; pair it with `versionCheckHook` or a focused check against `$out/bin/<name>`.
