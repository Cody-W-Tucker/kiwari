{ pkgs, kiwariMeta }:
let
  blood = pkgs.tree-sitter.buildGrammar {
    language = "blood";
    version = "5386830";
    src = pkgs.fetchzip {
      url = "https://codeload.github.com/anomalyco/tree-sitter-blood/tar.gz/53868306130cb4039580b2d12bf9d57684f93ab8";
      extension = "tar.gz";
      hash = "sha256-5QUow1++wPsIuoDDuCIO/WQfLENPzgGqlgAFRE8BxIc=";
    };
  };
  languages = ''
    customLanguages:
      blood:
        libraryPath: ${blood}/parser
        extensions: [blood]
  '';
in
{
  env = {
    KIWARI_LANGUAGES = languages;
    KIWARI_LOCAL_SGCONFIG = "${../checks/sgconfig.yml}";
    KIWARI_RULES = "${kiwariMeta.rules}";
    KIWARI_EMPTY_SGCONFIG = "${pkgs.writeText "kiwari-empty-sgconfig.yml" "ruleDirs: []\n"}";
    KIWARI_SGCONFIG = "${pkgs.writeText "kiwari-sgconfig.yml" ''
      ruleDirs:
        - ${kiwariMeta.rules}
      ${languages}
    ''}";
  };
  runtimeInputs = with pkgs; [
    ast-grep
    coreutils
    diffutils
    findutils
    gawk
    git
    gnugrep
    jq
    gnused
  ];
  files = [
    ../tools/lib/rules.sh
    ../tools/lib/sgconfig.sh
  ];
}
