{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
script {
  name = "agents";
  runtimeInputs = with pkgs; [
    coreutils
    git
    gnugrep
    gnused
    jq
  ];
  env = {
    KIWARI_AGENTS = "${../../starter/agents/AGENTS.md}";
    KIWARI_AGENTS_POINTER = "${../../starter/agents/pointer.md}";
    KIWARI_AGENTS_RULES = "${../../starter/agents/rules.md}";
    KIWARI_LESSONS = "${../../checks/lessons}";
    KIWARI_URL = kiwariMeta.url;
  };
  files = [
    ../lib/rules.sh
    ./agents.sh
  ];
}
