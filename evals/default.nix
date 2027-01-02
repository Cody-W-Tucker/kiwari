{
  pkgs,
  script,
  instruction-inventory,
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
  sandboxKiwari = pkgs.writeShellApplication {
    name = "kiwari";
    bashOptions = [
      "errexit"
      "pipefail"
    ];
    runtimeInputs = [ instruction-inventory ];
    text = builtins.readFile ./sandbox-kiwari.sh;
  };
  evalRuntimeInputs = runtimeInputs ++ [ sandboxKiwari ];
  storeClosure = pkgs.closureInfo { rootPaths = map (input: "${input}") evalRuntimeInputs; };
in
script {
  name = "skill-evals";
  runtimeInputs = evalRuntimeInputs;
  env = {
    SKILL_EVAL_PY = "${./skill_evals.py}";
    SKILL_EVAL_CASES = "${./cases}";
    SKILL_EVAL_SKILLS = "${../skills}";
    SKILL_EVAL_SANDBOX_SHELL = "${./sandbox-shell.sh}";
    SKILL_EVAL_RUNTIME_PATH = pkgs.lib.makeBinPath evalRuntimeInputs;
    SKILL_EVAL_STORE_PATHS_FILE = "${storeClosure}/store-paths";
  };
  files = [ ./skill-evals.sh ];
}
