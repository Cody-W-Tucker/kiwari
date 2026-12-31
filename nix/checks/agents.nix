{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
let
  inherit (pkgs) lib;
  check-agents = script {
    name = "check-agents";
    runtimeInputs = with pkgs; [
      coreutils
      findutils
      gawk
    ];
    env = {
      KIWARI_AGENTS = "${../../starter/agents/AGENTS.md}";
      KIWARI_SKILLS = kiwariMeta.skillDirs;
    };
    files = [
      ../../tools/lib/shared-prose.sh
      ../../tools/lib/delivery-lines.sh
      ./agents.sh
    ];
  };
  instructions = lib.fileset.difference (lib.fileset.fileFilter (
    file: file.name == "AGENTS.md"
  ) kiwariMeta.root) (kiwariMeta.root + "/starter/agents");
in
pkgs.runCommandLocal "kiwari-agents" { } ''
  cd ${kiwariMeta.source [ instructions ]}
  ${lib.getExe check-agents}
  touch $out
''
