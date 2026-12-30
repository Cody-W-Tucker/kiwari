project_error() {
  printf 'project: %s\n' "$*" >&2
  exit 1
}

project_usage() {
  case "$1" in
    check) echo "Usage: project check -- <command> [args...] | project check --flake <name>" ;;
    pr-workflow) echo "Usage: project pr-workflow <full kiwari commit SHA>" ;;
    audit-workflow) echo "Usage: project audit-workflow <full kiwari commit SHA> [--team]" ;;
    update-workflow) echo "Usage: project update-workflow <full kiwari commit SHA>" ;;
    docs-workflow) echo "Usage: project docs-workflow <full kiwari commit SHA>" ;;
    protect) echo "Usage: project protect [--status|--apply] [--team] [--repo owner/name (status only)] | project protect --passed [--gate] <full head SHA>..." ;;
  esac
}

TEMPLATE_BASE="github:Cody-W-Tucker/kiwari"

show_help() {
  echo "Usage: project <command> [arguments]"
  echo ""
  echo "Commands:"
  echo "  init <template>       Initialize a flake template in the current directory"
  echo "  new <template> <dir>  Create a new project with the specified template"
  echo "  eval [args...]        Run the pinned iets eval with its native arguments"
  echo "  check -- <command> [args...]  Keep a private log and report the check's exit status"
  echo "  check --flake <name>  Build a local flake check, reusing its Nix result"
  echo "  pr-workflow <sha>     Print a caller for the PR gate and independent CI"
  echo "  audit-workflow <sha> [--team]  Print a daily GitHub protection audit"
  echo "  update-workflow <sha> Print a caller for the pinned weekly input update"
  echo "  docs-workflow <sha>   Print a caller that builds and publishes the docs book"
  echo "  protect [--status|--apply] [--team]  Preview, check or install GitHub protection"
  echo "  protect --passed [--gate] <sha>...  Check protection and that the required checks, or only the PR gate, passed on each head"
  echo ""
  echo "Available templates:"
  echo "  $PROJECT_TEMPLATES"
}

if [ $# -lt 1 ]; then
  show_help
  exit 1
fi

case "$1" in
  eval)
    shift
    exec "$PLAYBOOK_IETS" eval "$@"
    ;;
  init)
    if [ $# -lt 2 ]; then
      echo "Error: Template name required"
      show_help
      exit 1
    fi
    echo "Initializing $2 template in current directory..."
    nix flake init --template "${TEMPLATE_BASE}#$2"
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
    echo "Created $2 project in $3"
    echo "Run: cd $3 && direnv allow"
    ;;
  check | pr-workflow | audit-workflow | update-workflow | docs-workflow | protect)
    command_name=$1
    shift
    case "${1-}" in
      --help | -h) project_usage "$command_name" ;;
      *) "project_${command_name//-/_}" "$@" ;;
    esac
    ;;
  help | --help | -h)
    show_help
    ;;
  *)
    echo "Unknown command: $1"
    show_help
    exit 1
    ;;
esac
