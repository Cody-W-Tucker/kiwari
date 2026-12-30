{
  pkgs,
  playbook,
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
  env.PLAYBOOK_INTEGRATIONS = playbook.integrations;
  files = [
    ../lib/integrations.sh
    ./integrations.sh
  ];
}
