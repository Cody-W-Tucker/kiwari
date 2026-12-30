{
  pkgs,
  iets,
  templates,
  playbook,
  script,
  agent-ready,
  agents,
  comments,
  docs,
  doctor,
  fit,
  integrations,
  inventory,
  lessons,
  lint,
  lsp,
  open,
  roots,
  rules,
  skills,
  turn-check,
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
    agent-ready
    agents
    comments
    docs
    doctor
    fit
    integrations
    inventory
    lessons
    lint
    lsp
    open
    roots
    rules
    skills
    turn-check
  ];
  env = {
    PLAYBOOK_IETS = pkgs.lib.getExe' iets "iets";
    KIWARI_TEMPLATES = pkgs.lib.concatStringsSep ", " (
      builtins.attrNames (builtins.removeAttrs templates [ "default" ])
    );
    KIWARI_WORKFLOWS = "${playbook.source [ ../../starter/github ]}/starter/github";
    KIWARI_PROTECT_DESIRED = "${./protect-desired.jq}";
    KIWARI_PROTECT_MERGE = "${./protect-merge.jq}";
    KIWARI_PROTECT_EFFECTIVE = "${./protect-effective.jq}";
  };
  files = [
    ./protect.sh
    ./workflow.sh
    ./check.sh
    ./kiwari.sh
  ];
}
