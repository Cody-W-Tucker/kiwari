# Verify Nix packages

Use this reference when the change packages software or alters its build. Packaging recipes and reproducible-input guidance are single-sourced in the `kiwari-nix` skill, which ships in the same bundle. Load `kiwari-nix` by name and read its Nix packaging reference to create or update the package.

## Prove the package

Define the behavior the package must support and a focused check that demonstrates it. Keep the successful focused check and replay it against the built package; a scratch experiment does not prove a sandboxed build, and a successful build does not prove runtime behavior. Validate the affected consumers after the package passes, and report what passed and what remains unverified.

Test optional platform-specific dependencies on the platforms the package claims to support, and include test-only dependencies only when those tests run.

Do not treat a disabled upstream test suite as evidence that the required behavior works; make any deliberately untested behavior explicit.
