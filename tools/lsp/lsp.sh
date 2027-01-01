kiwari_require_migrated "kiwari lsp" || exit 1
kiwari_sgconfig
exec ast-grep lsp "${sg_args[@]}"
