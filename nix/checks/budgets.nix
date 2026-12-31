{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
let
  inherit (pkgs) lib;
  check-budgets = script {
    name = "check-budgets";
    runtimeInputs = with pkgs; [
      coreutils
      findutils
    ];
    files = [ ./budgets.sh ];
  };
  instructions = lib.fileset.difference (lib.fileset.unions [
    (lib.fileset.fileFilter (file: file.name == "AGENTS.md") kiwariMeta.root)
    (lib.fileset.fileFilter (file: file.hasExt "md") (kiwariMeta.root + "/starter/agents"))
  ]) (kiwariMeta.root + "/src");
  skills = lib.fileset.fileFilter (file: file.name == "SKILL.md") (kiwariMeta.root + "/skills");
in
pkgs.runCommandLocal "kiwari-budgets" { } ''
  cd ${
    kiwariMeta.source [
      instructions
      skills
    ]
  }
  ${lib.getExe check-budgets}
  touch $out
''
