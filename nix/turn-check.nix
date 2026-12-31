{ packages }:
{
  pkgs,
  steps ? [ ],
}:
let
  kiwari = packages.${pkgs.stdenv.hostPlatform.system};
in
pkgs.writeShellApplication {
  name = "turn-check";
  bashOptions = [
    "errexit"
    "pipefail"
  ];
  runtimeEnv = {
    KIWARI_TURN_CHECK = pkgs.lib.getExe kiwari.turn-check;
    TURN_CHECK_STEPS = toString (map pkgs.lib.getExe steps);
  };
  text = builtins.readFile ../tools/turn-check/turn-steps.sh;
}
