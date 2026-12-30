{
  pkgs,
  rules,
  kiwariMeta,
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
    KIWARI_AGENTS = "${../../starter/agents/AGENTS.md}";
    KIWARI_RULES = "${kiwariMeta.rules}";
    KIWARI_INTEGRATIONS = kiwariMeta.integrations;
    KIWARI_URL = kiwariMeta.url;
    KIWARI_SKILLS = kiwariMeta.skillDirs;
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
