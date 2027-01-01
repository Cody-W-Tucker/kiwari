{
  description = "Native Blood application";

  inputs = {
    nixpkgs.url = "https://flakehub.com/f/NixOS/nixpkgs/0.1";
    # nixperf: ignore[PERF078]
    kiwari = {
      url = "github:Cody-W-Tucker/kiwari";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    { self, ... }@inputs:

    let
      inherit (inputs.nixpkgs) lib;
      hashes = {
        x86_64-linux = "sha256-Y0cJpd89zqC2kirW1IxCbP6SmH8UV8ShPmeKtJFc8as=";
        aarch64-linux = "sha256-23VckSod5UFSuhy3vrzAz3JmNWQW308p5lDfO66Wo4c=";
      };
      installPhase = builtins.readFile ./install-compiler.sh;
      buildPhase = builtins.readFile ./build.sh;
      perSystem = lib.mapAttrs (
        system: hash:
        let
          pkgs = inputs.nixpkgs.legacyPackages.${system};
          arch = if system == "aarch64-linux" then "arm64" else "x86_64";
          blood = pkgs.stdenvNoCC.mkDerivation (final: {
            pname = "blood";
            version = "0.0.30";
            src = pkgs.fetchurl {
              url = "https://github.com/anomalyco/blood/releases/download/v${final.version}/blood-${final.version}-linux-${arch}.tar.gz";
              inherit hash;
            };
            nativeBuildInputs = [ pkgs.autoPatchelfHook ];
            dontUnpack = true;
            dontStrip = true;
            inherit installPhase;
          });
          app = pkgs.stdenvNoCC.mkDerivation {
            name = "hello";
            src = self;
            nativeBuildInputs = [
              blood
              pkgs.clang
            ];
            BLOOD_CPU = "generic";
            inherit buildPhase;
            dontInstall = true;
          };
          formatter = pkgs.treefmt.withConfig {
            runtimeInputs = [
              pkgs.nixfmt
              pkgs.shfmt
            ];
            settings = {
              on-unmatched = "info";
              formatter = {
                nixfmt = {
                  command = "nixfmt";
                  includes = [ "*.nix" ];
                };
                shfmt = {
                  command = "shfmt";
                  options = [
                    "--write"
                    "--indent"
                    "2"
                    "--case-indent"
                  ];
                  includes = [
                    "*.sh"
                    "*.bash"
                  ];
                };
              };
            };
          };
        in
        {
          inherit formatter;

          packages = {
            default = app;
            turn-check = inputs.kiwari.packages.${system}.turn-check;
            skills = inputs.kiwari.packages.${system}.kiwari;
          };

          checks = {
            inherit app;
            kiwari = pkgs.runCommandLocal "kiwari-lint" { } ''
              cd ${self}
              ${inputs.kiwari.packages.${system}.lint}/bin/lint
              touch $out
            '';
            formatting = formatter.check self;
          };

          devShells.default = pkgs.mkShellNoCC {
            packages = [
              blood
              pkgs.clang
              inputs.kiwari.packages.${system}.tools
            ];

            env = { };

            shellHook = ''
              ${inputs.kiwari.packages.${system}.tools}/bin/kiwari open bash nix
              mkdir -p .agents/skills .claude/skills
              ln -sfnT ${blood}/bin/share/skill .agents/skills/blood
              ln -sfnT ${blood}/bin/share/skill .claude/skills/blood
            '';
          };
        }
      ) hashes;
      output = name: lib.mapAttrs (_: outputs: outputs.${name}) perSystem;
    in
    {
      packages = output "packages";
      checks = output "checks";
      devShells = output "devShells";
      formatter = output "formatter";
    };
}
