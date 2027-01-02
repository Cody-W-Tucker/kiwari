{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  outputs =
    { self, nixpkgs }:
    let
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
    in
    {
      formatter.x86_64-linux = pkgs.nixfmt-rfc-style;
      checks.x86_64-linux.format =
        pkgs.runCommand "format-check" { nativeBuildInputs = [ pkgs.nixfmt-rfc-style ]; }
          ''
            nixfmt --check flake.nix
            touch $out
          '';
    };
}
