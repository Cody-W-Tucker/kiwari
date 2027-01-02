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
  storeClosure = pkgs.closureInfo { rootPaths = map (input: "${input}") runtimeInputs; };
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
    SKILL_EVAL_STORE_PATHS_FILE = "${storeClosure}/store-paths";
  };
  files = [ ./skill-evals.sh ];
}
