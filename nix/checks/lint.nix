{
  pkgs,
  nib,
  lint,
  kiwariMeta,
  ...
}:
let
  linted = [
    ".github"
    "flake.nix"
    "nix"
    "checks"
    "tools"
    "harness"
    "vendor"
    "integrations"
    "skills"
    "src/api"
    "src/astro"
    "src/bun"
    "src/elixir"
    "src/empty"
    "src/go"
    "src/nextjs"
    "src/nix"
    "src/node"
    "src/python"
    "src/shell"
    "src/nixos-vps"
    "starter/github"
  ];
in
pkgs.runCommandLocal "kiwari-lint" { } ''
  cd ${
    kiwariMeta.source [
      (pkgs.lib.fileset.difference (pkgs.lib.fileset.unions (
        map (path: kiwariMeta.root + "/${path}") linted
      )) kiwariMeta.prose)
      (pkgs.lib.fileset.fileFilter (file: file.name == "SKILL.md") kiwariMeta.root)
      (kiwariMeta.root + "/.nib.toml")
    ]
  }
  ${pkgs.lib.getExe nib} check --ignore flake-invisible-path .
  ${pkgs.lib.getExe lint} ${toString linted}
  touch $out
''
