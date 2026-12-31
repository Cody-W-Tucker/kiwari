{
  pkgs,
  script,
  ...
}:
script {
  name = "roots";
  runtimeInputs = with pkgs; [
    coreutils
    findutils
    gawk
    git
    gnugrep
    gnused
    jq
  ];
  env = {
    KIWARI_ROOTS_NIX = "${./roots.nix}";
    KIWARI_NEEDS_TREE = "${./needs-tree.jq}";
  };
  files = [
    ../lib/rules.sh
    ../lib/roots.sh
    ./roots.sh
  ];
}
