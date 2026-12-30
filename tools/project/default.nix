{
  pkgs,
  iets,
  templates,
  playbook,
  script,
  ...
}:
script {
  name = "project";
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
    PLAYBOOK_IETS = pkgs.lib.getExe' iets "iets";
    PROJECT_TEMPLATES = pkgs.lib.concatStringsSep ", " (
      builtins.attrNames (builtins.removeAttrs templates [ "default" ])
    );
    PROJECT_WORKFLOWS = "${playbook.source [ ../../starter/github ]}/starter/github";
    PROJECT_PROTECT_DESIRED = "${./project-protect-desired.jq}";
    PROJECT_PROTECT_MERGE = "${./project-protect-merge.jq}";
    PROJECT_PROTECT_EFFECTIVE = "${./project-protect-effective.jq}";
  };
  files = [
    ./project-protect.sh
    ./project-workflow.sh
    ./project-check.sh
    ./project.sh
  ];
}
