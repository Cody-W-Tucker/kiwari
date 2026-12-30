{
  pkgs,
  playbook,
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
    PLAYBOOK_SKILLS = playbook.skillDirs;
    PLAYBOOK_INTEGRATION_SKILLS = playbook.integrationSkills;
  };
  files = [ ./skills.sh ];
}
