kiwari_error() {
  printf 'kiwari: %s\n' "$*" >&2
  exit 1
}

kiwari_usage() {
  case "$1" in
    check) echo "Usage: kiwari check -- <command> [args...] | kiwari check --flake <name>" ;;
    pr-workflow) echo "Usage: kiwari pr-workflow <full kiwari commit SHA>" ;;
    audit-workflow) echo "Usage: kiwari audit-workflow <full kiwari commit SHA> [--team]" ;;
    update-workflow) echo "Usage: kiwari update-workflow <full kiwari commit SHA>" ;;
    docs-workflow) echo "Usage: kiwari docs-workflow <full kiwari commit SHA>" ;;
    protect) echo "Usage: kiwari protect [--status|--apply] [--team] [--repo owner/name (status only)] | kiwari protect --passed [--gate] <full head SHA>..." ;;
    migrate) echo "Usage: kiwari migrate" ;;
  esac
}

TEMPLATE_BASE="github:Cody-W-Tucker/kiwari"

show_help() {
  cat <<EOF
Usage: kiwari <command> [arguments]

Project:
  init <template>       Initialize a flake template in the current directory
  new <template> <dir>  Create a new project with the specified template
  eval [args...]        Run the pinned iets eval with its native arguments
  check -- <command> [args...]  Keep a private log and report the check's exit status
  check --flake <name>  Build a local flake check, reusing its Nix result
  pr-workflow <sha>     Print a caller for the PR gate and independent CI
  audit-workflow <sha> [--team]  Print a daily GitHub protection audit
  update-workflow <sha> Print a caller for the pinned weekly input update
  docs-workflow <sha>   Print a caller that builds and publishes the docs book
  protect [--status|--apply] [--team]  Preview, check or install GitHub protection
  protect --passed [--gate] <sha>...  Check protection and that the required checks, or only the PR gate, passed on each head
  migrate               Move an old playbook-named project to Kiwari

Checks:
  lint                  Lint the repository with its resolved rules
  turn-check            Format changed files and check Nix evaluation at the end of a turn
  lsp                   Start the language server with the project's rules
  doctor                Check the project's Kiwari wiring
  fit                   Match lessons to the project's languages
  lessons [list|json|window|check]  List and validate lesson records
  rules <command>       Manage baseline languages and switched-off rules
  unused                Report code nothing in the project calls

Instructions and docs:
  agents <command>      Print shared instructions or point AGENTS.md at them
  docs <command>        Seed, check or print rules for the project manual
  comments <command>    Inventory comments or verify a comment ledger
  agent-ready <dir>     Check built Astro output for agent readiness
  inventory             Show tools, Python YAML support and locked inputs

Integrations and shell:
  open <language>...    Shell hook entry: link skills, point AGENTS.md and name languages
  skills                Link Kiwari and integration skills into the project
  integrations [list|json|check|run]  List, validate or run integration checks

Available templates:
  $KIWARI_TEMPLATES
EOF
}

if [ $# -lt 1 ]; then
  show_help
  exit 1
fi

case "$1" in
  eval)
    shift
    exec "$KIWARI_IETS" eval "$@"
    ;;
  init)
    if [ $# -lt 2 ]; then
      echo "Error: Template name required"
      show_help
      exit 1
    fi
    echo "Initializing $2 template in current directory..."
    nix flake init --template "${TEMPLATE_BASE}#$2"
    if [ "$2" = blood ]; then
      nix flake update kiwari --flake path:.
    fi
    echo "Initialized $2 project!"
    echo "Run: direnv allow"
    ;;
  new)
    if [ $# -lt 3 ]; then
      echo "Error: Template name and directory required"
      show_help
      exit 1
    fi
    echo "Creating new $2 project in $3..."
    nix flake new --template "${TEMPLATE_BASE}#$2" "$3"
    if [ "$2" = blood ]; then
      (cd -- "$3" && nix flake update kiwari --flake path:.)
    fi
    echo "Created $2 project in $3"
    echo "Run: cd $3 && direnv allow"
    ;;
  check | pr-workflow | audit-workflow | update-workflow | docs-workflow | protect)
    command_name=$1
    shift
    case "${1-}" in
      --help | -h) kiwari_usage "$command_name" ;;
      *) "kiwari_${command_name//-/_}" "$@" ;;
    esac
    ;;
  agent-ready) shift; exec "$KIWARI_TOOL_AGENT_READY" "$@" ;;
  agents) shift; exec "$KIWARI_TOOL_AGENTS" "$@" ;;
  comments) shift; exec "$KIWARI_TOOL_COMMENTS" "$@" ;;
  docs) shift; exec "$KIWARI_TOOL_DOCS" "$@" ;;
  doctor)
    shift
    KIWARI_SELF=$(readlink -f "$0") exec "$KIWARI_TOOL_DOCTOR" "$@"
    ;;
  fit) shift; exec "$KIWARI_TOOL_FIT" "$@" ;;
  integrations) shift; exec "$KIWARI_TOOL_INTEGRATIONS" "$@" ;;
  inventory) shift; exec "$KIWARI_TOOL_INVENTORY" "$@" ;;
  lessons) shift; exec "$KIWARI_TOOL_LESSONS" "$@" ;;
  lint) shift; exec "$KIWARI_TOOL_LINT" "$@" ;;
  lsp) shift; exec "$KIWARI_TOOL_LSP" "$@" ;;
  migrate)
    shift
    case "${1-}" in
      --help | -h) kiwari_usage migrate ;;
      *) exec "$KIWARI_TOOL_MIGRATE" "$@" ;;
    esac
    ;;
  open) shift; exec "$KIWARI_TOOL_OPEN" "$@" ;;
  roots) kiwari_error "roots was split. For NixOS hosts use kin coverage, kin coverage --changed or kin needs, from github:Cody-W-Tucker/kintsugi. For code nothing calls use kiwari unused." ;;
  rules) shift; exec "$KIWARI_TOOL_RULES" "$@" ;;
  skills) shift; exec "$KIWARI_TOOL_SKILLS" "$@" ;;
  turn-check) shift; exec "$KIWARI_TOOL_TURN_CHECK" "$@" ;;
  unused) shift; exec "$KIWARI_TOOL_UNUSED" "$@" ;;
  help | --help | -h)
    show_help
    ;;
  *)
    echo "Unknown command: $1"
    show_help
    exit 1
    ;;
esac
