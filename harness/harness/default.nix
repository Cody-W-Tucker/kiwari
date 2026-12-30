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
      lsp
      turn-check
      util-linux
    ]);
  inherit (astGrep) env;
  files = astGrep.files ++ [ ./harness.sh ];
}
