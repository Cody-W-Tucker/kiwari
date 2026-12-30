{
  pkgs,
  agents,
  rules,
  skills,
  script,
  ...
}:
script {
  name = "open";
  runtimeInputs = [
    pkgs.git
    pkgs.gnugrep
    pkgs.jq
  ];
  env = {
    KIWARI_TOOL_AGENTS = pkgs.lib.getExe agents;
    KIWARI_TOOL_RULES = pkgs.lib.getExe rules;
    KIWARI_TOOL_SKILLS = pkgs.lib.getExe skills;
  };
  files = [
    ../lib/rules.sh
    ./open.sh
  ];
}
