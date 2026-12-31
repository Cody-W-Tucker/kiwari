{
  pkgs,
  docs,
  kiwariMeta,
  ...
}:
pkgs.runCommandLocal "kiwari-docs" { } ''
  cd ${kiwariMeta.root}
  ${pkgs.lib.getExe docs} check
  touch $out
''
