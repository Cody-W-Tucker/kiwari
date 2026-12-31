{
  pkgs,
  script,
  ...
}:
script {
  name = "unused";
  runtimeInputs = with pkgs; [
    coreutils
    findutils
    git
    gnugrep
    gnused
    jq
  ];
  files = [
    ../lib/rules.sh
    ./unused.sh
  ];
}
