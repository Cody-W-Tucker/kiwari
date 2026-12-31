{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
script {
  name = "integrations";
  runtimeInputs = with pkgs; [
    coreutils
    jq
    util-linux
  ];
  env.KIWARI_INTEGRATIONS = kiwariMeta.integrations;
  files = [
    ../lib/integrations.sh
    ./integrations.sh
  ];
}
