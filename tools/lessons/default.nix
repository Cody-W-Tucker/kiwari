{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
script {
  name = "lessons";
  runtimeInputs = with pkgs; [
    coreutils
    jq
    util-linux
  ];
  env.KIWARI_LESSONS = kiwariMeta.lessons;
  files = [ ./lessons.sh ];
}
