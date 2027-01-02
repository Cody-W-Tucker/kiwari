{
  pkgs,
  script,
  ...
}:
script {
  name = "instruction-inventory";
  runtimeInputs = with pkgs; [
    coreutils
    python3
    yq-go
  ];
  env = {
    KIWARI_INSTRUCTION_INVENTORY_PY = "${./inventory.py}";
    KIWARI_YQ = "${pkgs.yq-go}/bin/yq";
  };
  files = [ ./instruction-inventory.sh ];
}
