{
  pkgs,
  iets,
  script,
  ...
}:
script {
  name = "turn-check";
  runtimeInputs = with pkgs; [
    coreutils
    gawk
    git
    gnugrep
    gnused
    jq
  ];
  env = {
    KIWARI_IETS = pkgs.lib.optionalString (iets != null) (pkgs.lib.getExe' iets "iets");
  };
  files = [
    ../lib/rules.sh
    ./turn-check.sh
  ];
}
