{
  pkgs,
  script,
  ...
}:
let
  runtimeInputs = with pkgs; [
    bash
    bubblewrap
    coreutils
    diffutils
    findutils
    gawk
    git
    gnugrep
    gnused
    gnutar
    gzip
    jq
    python3
  ];
in
script {
  name = "skill-evals";
  inherit runtimeInputs;
  env = {
    SKILL_EVAL_PY = "${./skill_evals.py}";
    SKILL_EVAL_CASES = "${./cases}";
    SKILL_EVAL_SKILLS = "${../skills}";
    SKILL_EVAL_SANDBOX_SHELL = "${./sandbox-shell.sh}";
    SKILL_EVAL_RUNTIME_PATH = pkgs.lib.makeBinPath runtimeInputs;
  };
  files = [ ./skill-evals.sh ];
}
