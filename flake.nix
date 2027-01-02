{
  description = "Ready-made templates for easily creating flake-driven environments";

  inputs = {
    nixpkgs.url = "https://flakehub.com/f/NixOS/nixpkgs/0.1";
    nixperf = {
      url = "github:ryantm/nixperf";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # nixperf: ignore[PERF078]
    llm-agents.url = "github:numtide/llm-agents.nix";
    iets = {
      url = "github:numtide/iets";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nib = {
      url = "github:manic-systems/nib";
      inputs = {
        nixpkgs.follows = "nixpkgs";
        fenix.follows = "";
      };
    };
  };

  outputs =
    {
      nixpkgs,
      llm-agents,
      iets,
      nib,
      nixperf,
      ...
    }:
    let
      supportedSystems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      inherit (nixpkgs) lib;
      kiwariMeta = import ./nix/kiwari.nix { inherit lib; };
      templates = import ./nix/templates.nix;
      movedWorkarounds =
        name:
        throw "kiwari.lib.${name} is gone: workarounds moved to Kintsugi. Without nixosConfigurations, delete this call and the unused workarounds.nix and needs loading around it. With them, declare kintsugi.workarounds; updates/2026-12-31-workarounds-to-kintsugi.md in Kiwari has the steps.";
      mkScript = import ./nix/script.nix;
      mkAstGrep = import ./nix/ast-grep.nix;
      mkLoad = import ./nix/import-dir.nix;
      perSystem = lib.genAttrs supportedSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          scope = {
            inherit
              pkgs
              kiwariMeta
              templates
              ;
            iets = iets.packages.${system}.default;
            nib = nib.packages.${system}.default;
            script = mkScript { inherit pkgs; };
            astGrep = mkAstGrep { inherit pkgs kiwariMeta; };
          };
          call = lib.callPackageWith (pkgs // scope // allPackages);
          load = mkLoad { inherit lib call; };
          toolPackages = load ./tools;
          allPackages =
            toolPackages
            // load ./harness
            // load ./vendor
            // load ./integrations
            // {
              inherit (nixperf.packages.${system}) nixperf;
            };
          skillEvals = call ./evals/default.nix { };
          packages = {
            inherit (allPackages)
              kiwari
              lint
              turn-check
              tools
              harness
              agent-shell
              ratchet
              ghost
              langfuse
              starsling
              tear
              ;
            "skill-evals" = skillEvals;
            default = allPackages.kiwari;
          };
        in
        {
          inherit packages;
          checks =
            let
              recipes = builtins.removeAttrs (load ./nix/checks) [
                "all"
                "evals"
              ];
              evalsCheck = call ./nix/checks/evals.nix { inherit skillEvals; };
            in
            recipes
            // {
              evals = evalsCheck;
              all = call ./nix/checks/all.nix {
                checks = recipes // {
                  evals = evalsCheck;
                };
              };
            };
          devShells.default = call ./nix/dev-shell.nix { };
          formatter = pkgs.nixfmt-tree;
        }
      );
      output = name: lib.mapAttrs (_: outputs: outputs.${name}) perSystem;
    in
    {
      inherit templates;
      devShells = output "devShells";
      formatter = output "formatter";
      packages = output "packages";
      checks = output "checks";
      inherit (kiwariMeta) skills;
      homeManagerModules = {
        default = import ./nix/home-manager {
          inherit kiwariMeta;
          packages = output "packages";
          llmAgents = llm-agents.packages;
        };
      };
      lib = {
        workaround = movedWorkarounds "workaround";
        workaroundChecks = movedWorkarounds "workaroundChecks";
        workaroundProbes = movedWorkarounds "workaroundProbes";
        turnCheck = import ./nix/turn-check.nix { packages = output "packages"; };
      };
    };
}
