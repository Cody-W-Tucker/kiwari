{
  pkgs,
  kiwariMeta,
  script,
  skills,
  ...
}:
script {
  name = "migrate";
  runtimeInputs = with pkgs; [
    coreutils
    git
    gnugrep
    gnused
    jq
    nix
    python3
    yq-go
  ];
  env = {
    KIWARI_MIGRATE_PY = "${./migrate.py}";
    KIWARI_WORKFLOWS = "${kiwariMeta.source [ ../../starter/github ]}/starter/github";
    KIWARI_AGENTS_POINTER = "${../../starter/agents/pointer.md}";
    KIWARI_TOOL_SKILLS = pkgs.lib.getExe skills;
  };
  files = [ ./migrate.sh ];
}
