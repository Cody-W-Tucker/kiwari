{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
script {
  name = "fit";
  runtimeInputs = with pkgs; [
    coreutils
    findutils
    gawk
    git
    gnugrep
    jq
    gnused
  ];
  env = {
    KIWARI_RULES = "${kiwariMeta.rules}";
    KIWARI_TESTS = "${kiwariMeta.tests}";
  };
  files = [
    ../lib/rules.sh
    ../lib/languages.sh
    ./fit.sh
  ];
}
