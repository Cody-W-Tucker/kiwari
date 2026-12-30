{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
script {
  name = "skills";
  runtimeInputs = with pkgs; [
    coreutils
    findutils
    git
  ];
  env = {
    KIWARI_SKILLS = kiwariMeta.skillDirs;
    KIWARI_INTEGRATION_SKILLS = kiwariMeta.integrationSkills;
  };
  files = [ ./skills.sh ];
}
