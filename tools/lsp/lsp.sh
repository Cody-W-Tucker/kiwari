kiwari_require_migrated "kiwari lsp" || exit 1
kiwari_sgconfig || exit 1
ast-grep lsp "${sg_args[@]}"
