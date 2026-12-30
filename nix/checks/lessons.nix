{
  pkgs,
  lessons,
  ...
}:
pkgs.runCommandLocal "kiwari-lessons" { } ''
  ${pkgs.lib.getExe lessons} check
  touch $out
''
