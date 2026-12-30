{
  pkgs,
  nixperf,
  kiwari,
  prettier,
  ...
}:
pkgs.symlinkJoin {
  name = "tools";
  paths = [
    nixperf
    kiwari
    prettier
  ];
  meta = {
    description = "kiwari and the outside tools a project's dev shell carries, so the lock alone decides which there are";
    license = pkgs.lib.licenses.mpl20;
  };
}
