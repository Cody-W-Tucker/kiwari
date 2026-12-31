{
  pkgs,
  astGrep,
  nib,
  lsp,
  turn-check,
  script,
  ...
}:
script {
  name = "harness";
  runtimeInputs =
    astGrep.runtimeInputs
    ++ (with pkgs; [
      bash
      jq
      nib
      util-linux
    ]);
  env = astGrep.env // {
    KIWARI_TOOL_LSP = pkgs.lib.getExe lsp;
    KIWARI_TOOL_TURN_CHECK = pkgs.lib.getExe turn-check;
  };
  files = astGrep.files ++ [ ./harness.sh ];
}
