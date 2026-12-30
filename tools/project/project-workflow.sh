project_workflow() {
  local template
  template=$(cat "$PROJECT_WORKFLOWS/$1")
  printf '%s\n' "${template//__SHA__/$2}"
}

project_pr_workflow() {
  [ "$#" -eq 1 ] && [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    project_error "$(project_usage pr-workflow)"
  project_workflow pr-workflow.yml "$1"
}

project_audit_workflow() {
  local team=false
  if [ "$#" -eq 2 ] && [ "$2" = --team ]; then
    team=true
  elif [ "$#" -ne 1 ]; then
    project_error "$(project_usage audit-workflow)"
  fi
  [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    project_error "$(project_usage audit-workflow)"
  if [ "$team" = true ]; then
    project_workflow audit-workflow-team.yml "$1"
  else
    project_workflow audit-workflow.yml "$1"
  fi
}

project_update_workflow() {
  [ "$#" -eq 1 ] && [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    project_error "$(project_usage update-workflow)"
  project_workflow update-workflow.yml "$1"
}

project_docs_workflow() {
  [ "$#" -eq 1 ] && [[ "$1" =~ ^[0-9a-f]{40}$ ]] ||
    project_error "$(project_usage docs-workflow)"
  project_workflow docs-workflow.yml "$1"
}
