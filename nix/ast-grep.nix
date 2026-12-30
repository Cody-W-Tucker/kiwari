{ pkgs, kiwariMeta }:
{
  env = {
    KIWARI_RULES = "${kiwariMeta.rules}";
    KIWARI_EMPTY_SGCONFIG = "${pkgs.writeText "kiwari-empty-sgconfig.yml" "ruleDirs: []\n"}";
    KIWARI_SGCONFIG = "${pkgs.writeText "kiwari-sgconfig.yml" ''
      ruleDirs:
        - ${kiwariMeta.rules}
    ''}";
  };
  runtimeInputs = with pkgs; [
    ast-grep
    coreutils
    diffutils
    findutils
    gawk
    git
    gnugrep
    jq
    gnused
  ];
  files = [
    ../tools/lib/rules.sh
    ../tools/lib/sgconfig.sh
  ];
}
