{
  pkgs,
  docs,
  playbook,
  ...
}:
pkgs.runCommandLocal "kiwari-docs" { } ''
  cd ${playbook.root}
  ${pkgs.lib.getExe docs} check
  touch $out
''
