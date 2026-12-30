{
  pkgs,
  kiwari,
  script,
  ...
}:
let
  shell = script {
    name = "bash";
    env = {
      KIWARI_BASH = pkgs.lib.getExe pkgs.bash;
      KIWARI_DIRENV = pkgs.lib.getExe pkgs.direnv;
      KIWARI_STORE_DIR = builtins.storeDir;
      KIWARI_RUNTIME = pkgs.lib.makeBinPath (
        with pkgs;
        [
          bashInteractive
          binutils
          coreutils
          diffutils
          findutils
          gawk
          git
          gnugrep
          gnused
          gnutar
          gzip
          kiwari
          jq
          nodejs
          (python3.withPackages (ps: [ ps.pyyaml ]))
          ripgrep
          xxd
          yq-go
        ]
      );
      KIWARI_TOOLS = pkgs.lib.makeBinPath (
        with pkgs;
        [
          coreutils
          findutils
          git
          util-linux
        ]
      );
    };
    files = [ ./agent-shell.sh ];
  };
in
pkgs.runCommandLocal "agent-shell"
  {
    meta.mainProgram = "bash";
    meta.license = pkgs.lib.licenses.mpl20;
  }
  ''
    mkdir -p $out/bin
    ln -s ${shell}/bin/bash $out/bin/bash
  ''
