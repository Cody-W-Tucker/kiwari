{
  astGrep,
  jq,
  script,
  util-linux,
}:
script (
  astGrep
  // {
    name = "comments";
    runtimeInputs = astGrep.runtimeInputs ++ [
      jq
      util-linux
    ];
    files = astGrep.files ++ [ ./comments.sh ];
  }
)
