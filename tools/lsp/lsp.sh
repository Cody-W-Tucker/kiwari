kiwari_require_migrated "kiwari lsp" || exit 1
exec ast-grep lsp --config "$(kiwari_sgconfig)"
