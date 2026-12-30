{ astGrep, script }:
script (
  astGrep
  // {
    name = "lsp";
    files = astGrep.files ++ [ ./lsp.sh ];
  }
)
