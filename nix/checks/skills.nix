{
  pkgs,
  kiwariMeta,
  script,
  ...
}:
let
  check-skills = script {
    name = "check-skills";
    runtimeInputs = with pkgs; [
      coreutils
      gawk
      jq
      yq-go
    ];
    env = {
      KIWARI_SKILLS = kiwariMeta.skillDirs;
      MODEL_INVOCABLE_SKILLS = toString kiwariMeta.modelInvocableSkills;
    };
    files = [
      ../../tools/lib/frontmatter.sh
      ./skills.sh
    ];
  };
in
pkgs.runCommandLocal "kiwari-skills" { } ''
  ${check-skills}/bin/check-skills
  touch $out
''
