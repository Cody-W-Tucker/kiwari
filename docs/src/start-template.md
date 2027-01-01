# Start a project from a template

Each template copies a Nix flake dev shell and the Kiwari tools from the lock into a new project. The template chooses the language toolchain; the Kiwari lock supplies the checks and shared skills.

```mermaid
flowchart LR
  you(["You"]) -->|"starts a new project with the start skill"| start["Start skill<br/>pick, copy, verify first shell"]
  start -->|"pick a template identifier"| reg["Template registry<br/>13 templates"]
  reg -->|"copies a directory verbatim"| proj["New project<br/>flake, pipeline"]
  proj -->|"first dev shell runs its open hook"| open["Open hook<br/>links skills, names languages, writes baseline"]
  open -->|"writes its baseline declaration"| proj
  proj -->|"nix flake check"| checks["kiwari lint<br/>formatting check"]
  proj -->|"agent turn ends"| turn["turn-check<br/>formats, evaluates Nix"]
  reg -->|"Astro and Next.js only"| init["astro-init / nextjs-init<br/>scaffold site, install skills"]
  init -->|"fills the new project"| proj
```

| Part | How it's set up now | Lives in |
| --- | --- | --- |
| Template registry | One table maps each identifier to a directory and names the set `nix flake init` can copy. | [Template registry](../../nix/templates.nix) |
| Start skill | Operator-invoked guide picks a template for an empty directory, copies or initializes it, and verifies the first shell, doctor and flake check. | [Start skill](../../skills/kiwari-start/) |
| Starter templates | Each directory holds a flake, pipeline config and `.envrc`; eleven also hold a pinned lock. Astro and NixOS VPS hold none, so their projects start on current versions. All but Blood hold a starter agent file. | [Starter templates](../../src/) |
| Dev-shell baseline | The shell carries the Kiwari tools; its first run links skills and writes the language baseline. | [Tools package](../../tools/tools/) · [Open hook](../../tools/open/) · [Lint runner](../../tools/lint/) |
| Site initializers | Astro and Next.js add an init command that scaffolds the site and installs extra skills without overwriting existing files. | [Astro template](../../src/astro/) · [Next.js template](../../src/nextjs/) |
| Markdown formatter | Every dev shell carries Prettier from the Kiwari lock for on-demand Markdown formatting; nothing invokes it automatically. | [Prettier](../../vendor/prettier/default.nix) |

## Template registry and baseline

Choosing an identifier copies one directory verbatim; every template starts with the same Kiwari wiring.

- **What goes in:** a template identifier, or no identifier for the default `empty` template.
- **What comes out:** a project with a language toolchain, a flake check for Kiwari lint and formatting, an end-of-turn check package and a pipeline config.
- **Who uses it:** `nix flake init` and `nix flake new`, plus `kiwari init` and `kiwari new` from the dev shell.
- **What you can change:** the registry entry and directory contents; existing template agent files are project instructions and stay as they are.

## Language-specific setup

Language templates differ where the toolchain needs its own linter, formatter or scaffold.

- **Python, Go, Elixir and Shell:** each shell carries its language toolchain; Python, Go and Shell package their linter, while Elixir runs Credo from project dependencies; pipeline lint runs Kiwari checks then language lint.
- **Node and Bun:** Biome supplies the linter and formatter; both share the same TypeScript checks.
- **Astro and Next.js:** the init command generates the site, lint config and design checks; Astro also builds Markdown copies, `llms.txt`, a sitemap and a robots policy.
- **Blood:** the compiler is hash-pinned for x86_64 and AArch64 Linux and patched for NixOS; the app check runs extended Blood lint with dead-code checks, then tests, and builds the hello binary. On shell entry it names Bash, Blood and Nix in the baseline and links the compiler's bundled skill as `blood` under both agent skill directories, replacing only an earlier Blood store link.
- **API:** the OpenAPI contract generates the Go server and TypeScript client in Nix builds, and generated code stays git-ignored. Its NixOS module declares a hardened systemd unit, and a VM check calls `/health`.
- **Nix and NixOS VPS:** Nix gets map and dead-code tools; the VPS template adds server modules, deploy scripts and checked `systemd-nix` units for services of its own.
