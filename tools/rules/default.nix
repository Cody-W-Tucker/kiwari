{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
script {
  name = "rules";
  runtimeInputs = with pkgs; [
    coreutils
    diffutils
    findutils
    gawk
    git
    gnugrep
    jq
    gnused
    util-linux
  ];
  env = {
    KIWARI_RULES = "${kiwariMeta.rules}";
    KIWARI_TESTS = "${kiwariMeta.tests}";
  };
  files = [
    ../lib/rules.sh
    ../lib/languages.sh
    ./rules.sh
  ];
}
