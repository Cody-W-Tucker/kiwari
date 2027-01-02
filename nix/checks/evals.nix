{
  pkgs,
  skillEvals,
  ...
}:
pkgs.runCommandLocal "kiwari-evals" { } ''
  ${pkgs.lib.getExe skillEvals} check
  touch $out
''
