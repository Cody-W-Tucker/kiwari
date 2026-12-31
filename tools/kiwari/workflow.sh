kiwari_workflow() {
  local template
  template=$(cat "$KIWARI_WORKFLOWS/$1")
  printf '%s\n' "${template//__SHA__/$2}"
}

kiwari_pr_workflow() {
  [ "$#" -eq 1 ] && [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    kiwari_error "$(kiwari_usage pr-workflow)"
  kiwari_workflow pr-workflow.yml "$1"
}

kiwari_audit_workflow() {
  local team=false
  if [ "$#" -eq 2 ] && [ "$2" = --team ]; then
    team=true
  elif [ "$#" -ne 1 ]; then
    kiwari_error "$(kiwari_usage audit-workflow)"
  fi
  [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    kiwari_error "$(kiwari_usage audit-workflow)"
  if [ "$team" = true ]; then
    kiwari_workflow audit-workflow-team.yml "$1"
  else
    kiwari_workflow audit-workflow.yml "$1"
  fi
}

kiwari_update_workflow() {
  [ "$#" -eq 1 ] && [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    kiwari_error "$(kiwari_usage update-workflow)"
  kiwari_workflow update-workflow.yml "$1"
}

kiwari_docs_workflow() {
  [ "$#" -eq 1 ] && [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    kiwari_error "$(kiwari_usage docs-workflow)"
  kiwari_workflow docs-workflow.yml "$1"
}
