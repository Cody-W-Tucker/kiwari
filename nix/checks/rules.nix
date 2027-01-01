{
  pkgs,
  astGrep,
  script,
  ...
}:
let
  check-rules = script {
    name = "check-rules";
    runtimeInputs = with pkgs; [
      ast-grep
      coreutils
      findutils
      gawk
      gnugrep
    ];
    env.KIWARI_CHECKS = "${../../checks}";
    env.KIWARI_LANGUAGES = astGrep.env.KIWARI_LANGUAGES;
    files = [
      ../../tools/lib/rules.sh
      ./rules.sh
    ];
  };
in
pkgs.runCommandLocal "kiwari-rules" { } ''
  ${check-rules}/bin/check-rules
  touch $out
''
