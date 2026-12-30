{ pkgs, checks }:
pkgs.linkFarm "kiwari-checks" (pkgs.lib.mapAttrsToList (name: path: { inherit name path; }) checks)
