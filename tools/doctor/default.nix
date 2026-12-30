{
  pkgs,
  rules,
  playbook,
  nix ? pkgs.nix,
  script,
  ...
}:
script {
  name = "doctor";
  runtimeInputs = [
    pkgs.coreutils
    pkgs.findutils
    pkgs.gawk
    pkgs.git
    pkgs.gnugrep
    pkgs.gnused
    pkgs.jq
    pkgs.yq-go
    nix
  ];
  env = {
    PLAYBOOK_AGENTS = "${../../starter/agents/AGENTS.md}";
    PLAYBOOK_RULES = "${playbook.rules}";
    PLAYBOOK_INTEGRATIONS = playbook.integrations;
    PLAYBOOK_URL = playbook.url;
    PLAYBOOK_SKILLS = playbook.skillDirs;
    KIWARI_TOOL_RULES = pkgs.lib.getExe rules;
  };
  files = [
    ../lib/rules.sh
    ../lib/languages.sh
    ../lib/integrations.sh
    ../lib/shared-prose.sh
    ../lib/delivery-lines.sh
    ./doctor.sh
  ];
}
