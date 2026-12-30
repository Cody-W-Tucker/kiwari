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
    PLAYBOOK_IETS = pkgs.lib.optionalString (iets != null) (pkgs.lib.getExe' iets "iets");
  };
  files = [ ./turn-check.sh ];
}
