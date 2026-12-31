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
    kintsugi = {
      url = "github:Cody-W-Tucker/kintsugi";
      inputs = {
        nixpkgs.follows = "nixpkgs";
        playbook.follows = "";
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
      kintsugi,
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
      workarounds = import ./nix/workarounds.nix { inherit needsModule; };
      needsModule = kintsugi.nixosModules.needs;
      mkScript = import ./nix/script.nix;
      mkAstGrep = import ./nix/ast-grep.nix;
      mkLoad = import ./nix/import-dir.nix;
      perSystem = lib.genAttrs supportedSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          scope = {
            inherit
              needsModule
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
            default = allPackages.kiwari;
          };
        in
        {
          inherit packages;
          checks =
            let
              recipes = builtins.removeAttrs (load ./nix/checks) [ "all" ];
            in
            recipes
            // {
              all = call ./nix/checks/all.nix { checks = recipes; };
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
        workarounds = workarounds.module;
        needs = needsModule;
      };
      nixosModules = {
        workarounds = workarounds.module;
        needs = needsModule;
      };
      lib = {
        inherit (workarounds) workaround workaroundChecks workaroundProbes;
        turnCheck = import ./nix/turn-check.nix { packages = output "packages"; };
      };
    };
}
