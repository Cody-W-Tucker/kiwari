{
  pkgs,
  script,
  ...
}:
script {
  name = "docs";
  runtimeInputs = with pkgs; [
    bash
    coreutils
    git
    gnugrep
    jq
    mdbook
    python3
  ];
  env = {
    KIWARI_DOCS = "${../../starter/docs}";
    KIWARI_DOCS_WRITING = "${../../starter/docs-writing.md}";
    KIWARI_DOCS_PIPELINE = "${../../starter/no-mistakes-docs.yaml}";
    KIWARI_DOCS_LINT = "${./lint.py}";
  };
  files = [ ./docs.sh ];
}
