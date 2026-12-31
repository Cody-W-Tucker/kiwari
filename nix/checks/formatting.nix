{
  pkgs,
  kiwariMeta,
  ...
}:
let
  nixFiles = pkgs.lib.fileset.fileFilter (file: file.hasExt "nix");
in
pkgs.runCommandLocal "kiwari-formatting"
  {
    nativeBuildInputs = [
      pkgs.findutils
      pkgs.nixfmt
    ];
  }
  ''
    cd ${kiwariMeta.source [ (nixFiles kiwariMeta.root) ]}
    find . -type f -name '*.nix' -print0 | xargs -0r nixfmt --check --
    touch $out
  ''
