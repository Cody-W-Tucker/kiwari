{
  pkgs,
  iets,
  templates,
  kiwariMeta,
  script,
  agent-ready,
  agents,
  comments,
  docs,
  doctor,
  fit,
  instruction-inventory,
  integrations,
  inventory,
  lessons,
  lint,
  lsp,
  migrate,
  open,
  rules,
  skills,
  turn-check,
  unused,
  ...
}:
script {
  name = "kiwari";
  runtimeInputs = [
    pkgs.coreutils
    pkgs.gawk
    pkgs.gh
    pkgs.git
    pkgs.gnugrep
    pkgs.jq
    pkgs.nix
    pkgs.yq-go
  ];
  env = {
    KIWARI_IETS = pkgs.lib.getExe' iets "iets";
    KIWARI_TEMPLATES = pkgs.lib.concatStringsSep ", " (
      builtins.attrNames (builtins.removeAttrs templates [ "default" ])
    );
    KIWARI_WORKFLOWS = "${kiwariMeta.source [ ../../starter/github ]}/starter/github";
    KIWARI_PROTECT_SETS = "${./protect-sets.json}";
    KIWARI_PROTECT_DESIRED = "${./protect-desired.jq}";
    KIWARI_PROTECT_MERGE = "${./protect-merge.jq}";
    KIWARI_PROTECT_EFFECTIVE = "${./protect-effective.jq}";
    KIWARI_TOOL_AGENT_READY = pkgs.lib.getExe agent-ready;
    KIWARI_TOOL_AGENTS = pkgs.lib.getExe agents;
    KIWARI_TOOL_COMMENTS = pkgs.lib.getExe comments;
    KIWARI_TOOL_DOCS = pkgs.lib.getExe docs;
    KIWARI_TOOL_DOCTOR = pkgs.lib.getExe doctor;
    KIWARI_TOOL_FIT = pkgs.lib.getExe fit;
    KIWARI_TOOL_INSTRUCTION_INVENTORY = pkgs.lib.getExe instruction-inventory;
    KIWARI_TOOL_INTEGRATIONS = pkgs.lib.getExe integrations;
    KIWARI_TOOL_INVENTORY = pkgs.lib.getExe inventory;
    KIWARI_TOOL_LESSONS = pkgs.lib.getExe lessons;
    KIWARI_TOOL_LINT = pkgs.lib.getExe lint;
    KIWARI_TOOL_LSP = pkgs.lib.getExe lsp;
    KIWARI_TOOL_MIGRATE = pkgs.lib.getExe migrate;
    KIWARI_TOOL_OPEN = pkgs.lib.getExe open;
    KIWARI_TOOL_RULES = pkgs.lib.getExe rules;
    KIWARI_TOOL_SKILLS = pkgs.lib.getExe skills;
    KIWARI_TOOL_TURN_CHECK = pkgs.lib.getExe turn-check;
    KIWARI_TOOL_UNUSED = pkgs.lib.getExe unused;
  };
  files = [
    ./protect.sh
    ./workflow.sh
    ./check.sh
    ./kiwari.sh
  ];
}
