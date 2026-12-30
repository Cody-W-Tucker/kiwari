PROTECT_HTTP_STATUS=000
PROTECT_HTTP_BODY=''
PROTECT_GATE='Playbook PR gate / No Mistakes'
PROTECT_VERIFY='Playbook CI / Verify'
PROTECT_REQUIRED='[]'
PROTECT_RULESETS_WAIVED=false

project_protect_parse_exceptions() {
  local parsed
  parsed=$(printf '%s\n' "$1" | yq eval -o=json '.' - 2>/dev/null) || return 1
  jq -ce '
    select(type == "object" and keys == ["exceptions"]) | .exceptions |
    select(type == "object" and length > 0 and (keys - ["rulesets", "verify"]) == []) |
    select(all(.[]; type == "string" and test("[^[:space:]]")))
  ' <<<"$parsed" 2>/dev/null
}

project_protect_remote_exceptions() {
  local repo=$1 branch=$2 encoded decoded
  encoded=$(jq -rn --arg v "$branch" '$v | @uri')
  if ! project_protect_http_get "repos/$repo/contents/checks/protection.yml?ref=$encoded"; then
    [ "$PROTECT_HTTP_STATUS" = 404 ] || return 1
    printf '{}\n'
    return 0
  fi
  decoded=$(jq -er '.content' <<<"$PROTECT_HTTP_BODY" 2>/dev/null | tr -d '\r\n' | base64 -d 2>/dev/null) || return 1
  project_protect_parse_exceptions "$decoded"
}

project_protect_required() {
  jq -cn --arg gate "$PROTECT_GATE" --arg verify "$PROTECT_VERIFY" --argjson exceptions "$1" \
    '[$gate] + (if $exceptions | has("verify") then [] else [$verify] end)'
}

project_protect_head_passed() {
  local repo=$1 sha=$2 required=${3:-$PROTECT_REQUIRED} runs='[]' page=1 page_runs count
  while :; do
    page_runs=$(gh api --hostname github.com "repos/$repo/commits/$sha/check-runs?per_page=100&page=$page" 2>/dev/null) ||
      project_error "Could not read the checks on $sha, so nothing was merged."
    count=$(jq -er '.check_runs | length' <<<"$page_runs") ||
      project_error "Could not read the checks on $sha, so nothing was merged."
    runs=$(jq -c --argjson acc "$runs" '$acc + .check_runs' <<<"$page_runs")
    [ "$count" -eq 100 ] || break
    page=$((page + 1))
  done
  jq -e --argjson required "$required" '
    . as $runs |
    all($required[]; . as $context |
      [$runs[] | select(.name == $context and .app.id == 15368)] | sort_by(.id) | last |
      . != null and .status == "completed" and .conclusion == "success")
  ' <<<"$runs" >/dev/null ||
    project_error "The latest run of each required check must have passed on $sha first: $(jq -r 'join(", ")' <<<"$required")."
}

project_protect_passed() {
  local gate_only=false repo required sha
  if [ "${1-}" = --gate ]; then
    gate_only=true
    shift
  fi
  [ "$#" -gt 0 ] || project_error "$(project_usage protect)"
  for sha in "$@"; do
    [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || project_error "$(project_usage protect)"
  done
  repo=$(project_repo)
  project_protect --status
  required=$PROTECT_REQUIRED
  if [ "$gate_only" = true ]; then
    required=$(jq -cn --arg gate "$PROTECT_GATE" '[$gate]')
  fi
  for sha in "$@"; do
    project_protect_head_passed "$repo" "$sha" "$required"
    printf 'Passed on %s: %s\n' "$sha" "$(jq -r 'join(", ")' <<<"$required")"
  done
}

project_protect_http_get() {
  local endpoint=$1 raw=''
  PROTECT_HTTP_STATUS=000
  PROTECT_HTTP_BODY=''
  if raw=$(gh api --hostname github.com --include "$endpoint" 2>/dev/null); then
    :
  fi
  if [[ "$raw" == HTTP/* ]]; then
    PROTECT_HTTP_STATUS=$(awk 'NR == 1 { print $2 }' <<<"$raw")
    PROTECT_HTTP_BODY=$(awk 'body { print } !body && /^\r?$/ { body = 1 }' <<<"$raw")
  elif [ -n "$raw" ]; then
    PROTECT_HTTP_STATUS=200
    PROTECT_HTTP_BODY=$raw
  fi
  [[ "$PROTECT_HTTP_STATUS" == 2* ]]
}

project_protect_workflow_pinned() {
  local text=$1 value uses
  if ! uses=$(printf '%s\n' "$text" | yq eval '.. | select(tag == "!!map" and has("uses")) | .uses' - 2>/dev/null); then
    return 1
  fi
  while IFS= read -r value; do
    [ -n "$value" ] || continue
    case "$value" in
      ./*) continue ;;
      docker://*)
        [[ "$value" =~ @sha256:[0-9a-fA-F]{64}$ ]] || return 1
        continue ;;
    esac
    if [[ ! "$value" =~ @[0-9a-fA-F]{40}$ ]]; then
      return 1
    fi
  done <<<"$uses"
  return 0
}

project_protect_remote_workflows() {
  local repo=$1 listing path content encoded decoded files=0 pinned=true team=false paths
  if ! project_protect_http_get "repos/$repo/contents/.github/workflows"; then
    if [ "$PROTECT_HTTP_STATUS" = 404 ]; then
      printf '{"files":0,"sha_pinned":true,"team":false}\n'
      return 0
    fi
    return 1
  fi
  listing=$PROTECT_HTTP_BODY
  jq -e 'type == "array"' <<<"$listing" >/dev/null 2>&1 || return 1
  paths=$(jq -r '.[] | select((.type // "file") == "file") | (.path // .name // empty) | select(test("\\.ya?ml$"))' <<<"$listing") || return 1
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    files=$((files + 1))
    if ! project_protect_http_get "repos/$repo/contents/$path"; then
      return 1
    fi
    content=$PROTECT_HTTP_BODY
    if jq -e 'type == "object" and has("content")' <<<"$content" >/dev/null 2>&1; then
      encoded=$(jq -r '.content // empty' <<<"$content")
      encoded=$(printf '%s' "$encoded" | tr -d '\r\n')
      decoded=$(printf '%s' "$encoded" | base64 -d 2>/dev/null) || return 1
    else
      decoded=$content
    fi
    if ! project_protect_workflow_pinned "$decoded"; then
      pinned=false
    fi
    if printf '%s\n' "$decoded" | grep -q '\(dev-templates\|kiwari\)/\.github/workflows/protection\.yml@' &&
      printf '%s\n' "$decoded" | grep -qE '^[[:space:]]*team:[[:space:]]*true[[:space:]]*$'; then
      team=true
    fi
  done <<<"$paths"
  jq -cn --argjson files "$files" --argjson pinned "$pinned" --argjson team "$team" '{files: $files, sha_pinned: $pinned, team: $team}'
}

project_protect_print_audit() {
  local evaluation=$1 repo=$2 branch=$3
  jq -r --arg repo "$repo" --arg branch "$branch" '
    .summary as $s |
    "Protection audit for \($repo) (branch \($branch), \(if .team then "team" else "solo" end)):",
    "  Managed ruleset: \($s.managed)",
    "  Effective: deletion=\($s.effective.deletion) non_fast_forward=\($s.effective.non_fast_forward) pull_request=\($s.effective.pull_request) squash_only=\($s.effective.squash_only) threads_resolved=\($s.effective.threads_resolved) strict_checks=\($s.effective.strict_checks) approvals=\($s.effective.approvals) dismiss_stale=\($s.effective.dismiss_stale) last_push_approval=\($s.effective.last_push_approval)",
    "  Actions: enabled=\($s.actions.enabled) allowed_actions=\($s.actions.allowed_actions) sha_pinning_required=\($s.actions.sha_pinning_required) sha_pinning_supported=\($s.actions.sha_pinning_supported) workflows_sha_pinned=\($s.workflows.sha_pinned) workflow_files=\($s.workflows.files)",
    "  Workflow permissions: default_workflow_permissions=\($s.workflow_permissions.default_workflow_permissions) can_approve_pull_request_reviews=\($s.workflow_permissions.can_approve_pull_request_reviews)",
    "  Repository settings: allow_squash_merge=\($s.allow_squash_merge) delete_branch_on_merge=\($s.delete_branch_on_merge)",
    (.exceptions | to_entries[] | "  Exception: \(.key): \(.value)")
  ' <<<"$evaluation"
}

project_protect_print_findings() {
  local evaluation=$1
  jq -r '.blockers[] | "Protection blocker: \(.)"' <<<"$evaluation" >&2
  jq -r '.issues[] | "Protection issue: \(.)"' <<<"$evaluation" >&2
}

project_protect_checks_ready() {
  local repo=$1 branch=$2 pulls page_runs shas sha runs seen=' ' cutoff encoded page=1 rpage rcount count
  cutoff=$(date -u -d '7 days ago' '+%Y-%m-%dT%H:%M:%SZ')
  encoded=$(jq -rn --arg v "$branch" '$v | @uri')
  while :; do
    if ! pulls=$(gh api --hostname github.com "repos/$repo/pulls?state=all&base=$encoded&sort=updated&direction=desc&per_page=100&page=$page" 2>/dev/null); then
      project_error "Could not read recent pull requests for $repo to verify the required checks."
    fi
    jq -e 'type == "array"' <<<"$pulls" >/dev/null 2>&1 ||
      project_error "Could not read recent pull requests for $repo to verify the required checks."
    count=$(jq 'length' <<<"$pulls")
    shas=$(jq -r --arg base "$branch" '.[] | select((.base.ref // "") == $base) | .head.sha // empty' <<<"$pulls")
    while IFS= read -r sha; do
      [ -n "$sha" ] || continue
      [[ "$seen" == *" $sha "* ]] && continue
      seen+="$sha "
      runs='[]'
      rpage=1
      while :; do
        if ! page_runs=$(gh api --hostname github.com "repos/$repo/commits/$sha/check-runs?per_page=100&page=$rpage" 2>/dev/null); then
          break
        fi
        jq -e 'type == "object"' <<<"$page_runs" >/dev/null 2>&1 || break
        rcount=$(jq '(.check_runs // []) | length' <<<"$page_runs")
        runs=$(jq -c --argjson acc "$runs" --argjson pg "$page_runs" '$acc + ($pg.check_runs // [])' <<<"$runs") || break
        if jq -e --arg cutoff "$cutoff" --argjson required "$PROTECT_REQUIRED" '
          def ok($ctx):
            any(.[];
              .name == $ctx and
              .status == "completed" and
              .conclusion == "success" and
              .app.id == 15368 and
              .completed_at != null and
              .completed_at >= $cutoff);
          . as $runs | all($required[]; . as $context | $runs | ok($context))
        ' <<<"$runs" >/dev/null 2>&1; then
          return 0
        fi
        [ "$rcount" -lt 100 ] && break
        rpage=$((rpage + 1))
      done
    done <<<"$shas"
    [ "$count" -lt 100 ] && break
    page=$((page + 1))
  done
  project_error "Before applying protection, $(jq -r 'if length > 1 then "both " + join(" and ") else .[0] end' <<<"$PROTECT_REQUIRED") must succeed on the same recent default-branch pull request head within 7 days."
}

project_protect_team_requested() {
  local root workflow
  root=$(git rev-parse --show-toplevel 2>/dev/null) || return 1
  for workflow in "$root"/.github/workflows/*; do
    [ -f "$workflow" ] || continue
    if grep -q '\(dev-templates\|kiwari\)/\.github/workflows/protection\.yml@' "$workflow" &&
      grep -qE '^[[:space:]]*team:[[:space:]]*true[[:space:]]*$' "$workflow"; then
      return 0
    fi
  done
  return 1
}

project_repo() {
  local url
  url=$(git remote get-url origin)
  if [[ "$url" =~ ^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)([[:alnum:]_.-]+/[[:alnum:]_.-]+)$ ]]; then
    printf '%s\n' "${BASH_REMATCH[2]%.git}"
  else
    project_error "Use an origin URL pointing to a repository on github.com."
  fi
}

project_protect() {
  if [ "${1-}" = --passed ]; then
    shift
    project_protect_passed "$@"
    return
  fi
  local name='Playbook PR protection'
  local mode='' mode_set=false repo='' repo_given=false team_requested=false
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --status | --apply | --plan)
        [ "$mode_set" = false ] || project_error "$(project_usage protect)"
        mode=$1
        mode_set=true
        ;;
      --team)
        team_requested=true
        ;;
      --repo)
        shift
        [ "$#" -gt 0 ] || project_error "$(project_usage protect)"
        repo=$1
        repo_given=true
        [[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] ||
          project_error "Use --repo owner/name."
        ;;
      *)
        project_error "$(project_usage protect)"
        ;;
    esac
    shift
  done
  if [ "$mode_set" = false ]; then
    mode=--plan
  fi
  if [ -n "$repo" ] && [ "$mode" != --status ]; then
    project_error "--repo is only valid with --status."
  fi
  local exceptions='{}'
  if [ "$mode" = --plan ]; then
    jq -n --arg name "$name" --argjson team "$team_requested" \
      --argjson required "$(project_protect_required "$exceptions")" -f "$PROJECT_PROTECT_DESIRED"
    return
  fi

  if [ -z "$repo" ]; then
    repo=$(project_repo)
  fi
  local settings branch
  if ! project_protect_http_get "repos/$repo"; then
    project_error "Could not read repository settings for $repo (HTTP $PROTECT_HTTP_STATUS)."
  fi
  settings=$PROTECT_HTTP_BODY
  branch=$(jq -er '.default_branch' <<<"$settings") ||
    project_error "Could not read the default branch for $repo."
  exceptions=$(project_protect_remote_exceptions "$repo" "$branch") ||
    project_error "checks/protection.yml on $branch is unreadable or invalid; it must hold only exceptions: verify or rulesets, each with a reason."
  PROTECT_REQUIRED=$(project_protect_required "$exceptions")
  PROTECT_RULESETS_WAIVED=false
  if jq -e 'has("rulesets")' <<<"$exceptions" >/dev/null &&
    ! project_protect_http_get "repos/$repo/rulesets" && [ "$PROTECT_HTTP_STATUS" = 403 ] &&
    jq -e '.message | startswith("Upgrade to GitHub")' <<<"$PROTECT_HTTP_BODY" >/dev/null 2>&1; then
    PROTECT_RULESETS_WAIVED=true
  fi

  local classic=null classic_inaccessible=false
  if project_protect_http_get "repos/$repo/branches/$branch/protection"; then
    classic=$PROTECT_HTTP_BODY
  elif [ "$PROTECT_HTTP_STATUS" = 404 ]; then
    classic=null
  else
    classic=null
    classic_inaccessible=true
  fi

  local rulesets='[]' listed matched count id
  local managed=null managed_state=absent multiple_managed=false
  local rulesets_inaccessible=false
  if listed=$(gh api --hostname github.com --paginate --slurp "repos/$repo/rulesets?includes_parents=true" 2>/dev/null); then
    if ! rulesets=$(jq -c 'if type == "array" and length > 0 and (.[0] | type) == "array" then [.[][]] else . end' <<<"$listed" 2>/dev/null); then
      rulesets='[]'
      rulesets_inaccessible=true
    fi
  else
    rulesets='[]'
    rulesets_inaccessible=true
  fi
  matched=$(jq -c --arg name "$name" '[.[] | select(.name == $name and ((.source_type // "Repository") == "Repository"))]' <<<"$rulesets")
  count=$(jq 'length' <<<"$matched")
  if [ "$count" -gt 1 ]; then
    multiple_managed=true
  elif [ "$count" -eq 1 ]; then
    id=$(jq -r '.[0].id' <<<"$matched")
    if project_protect_http_get "repos/$repo/rulesets/$id"; then
      managed=$PROTECT_HTTP_BODY
      managed_state=present
    else
      managed_state=inaccessible
    fi
  fi

  local rules='[]' rules_raw rules_inaccessible=false
  if rules_raw=$(gh api --hostname github.com --paginate --slurp "repos/$repo/rules/branches/$branch" 2>/dev/null); then
    if ! rules=$(jq -c 'if type == "array" and length > 0 and (.[0] | type) == "array" then [.[][]] else . end' <<<"$rules_raw" 2>/dev/null); then
      rules='[]'
      rules_inaccessible=true
    fi
  else
    rules='[]'
    rules_inaccessible=true
  fi

  local source_id source_detail source_accessible trusted='[]' enforced_ids='[]' verify_unfiltered=false
  if [ "$classic_inaccessible" = true ]; then
    verify_unfiltered=true
  fi
  while IFS= read -r source_id; do
    [[ "$source_id" =~ ^[0-9]+$ ]] || continue
    source_accessible=false
    if [ "$source_id" = "${id-}" ]; then
      source_detail=$managed
      [ "$managed_state" = present ] && source_accessible=true
    elif project_protect_http_get "repos/$repo/rulesets/$source_id"; then
      source_detail=$PROTECT_HTTP_BODY
      source_accessible=true
    else
      source_detail=null
    fi
    if [ "$source_accessible" = true ]; then
      if [ "$(jq -r '.enforcement // ""' <<<"$source_detail")" = active ]; then
        enforced_ids=$(jq -c --argjson id "$source_id" '. + [$id]' <<<"$enforced_ids")
      fi
    else
      verify_unfiltered=true
    fi
    if jq -e '.enforcement == "active" and .target == "branch" and .bypass_actors == []' <<<"$source_detail" >/dev/null 2>&1; then
      trusted=$(jq -c --argjson id "$source_id" '. + [$id]' <<<"$trusted")
    else
      printf 'Ruleset %s is not an active ruleset without bypass actors or is inaccessible; ignoring its guarantees.\n' "$source_id" >&2
    fi
  done < <(jq -r 'map(.ruleset_id) | unique[]' <<<"$rules")
  if jq -e --argjson ids "$enforced_ids" --arg verify "$PROTECT_VERIFY" '
    any(.[]; (.ruleset_id as $id | $ids | index($id) != null) and .type == "required_status_checks" and any(.parameters.required_status_checks[]?; .context == $verify))
  ' <<<"$rules" >/dev/null; then
    verify_unfiltered=true
  fi
  rules=$(jq -c --argjson trusted "$trusted" 'map(select(.ruleset_id as $id | $trusted | index($id) != null))' <<<"$rules")

  local actions=null actions_error=''
  if project_protect_http_get "repos/$repo/actions/permissions"; then
    if jq -e 'type == "object"' <<<"$PROTECT_HTTP_BODY" >/dev/null 2>&1; then
      actions=$PROTECT_HTTP_BODY
    else
      actions_error="GitHub Actions permissions are inaccessible or unsupported on $repo (HTTP $PROTECT_HTTP_STATUS)."
    fi
  else
    actions_error="GitHub Actions permissions are inaccessible or unsupported on $repo (HTTP $PROTECT_HTTP_STATUS)."
  fi

  local workflow_permissions=null workflow_permissions_error=''
  if project_protect_http_get "repos/$repo/actions/permissions/workflow"; then
    if jq -e 'type == "object"' <<<"$PROTECT_HTTP_BODY" >/dev/null 2>&1; then
      workflow_permissions=$PROTECT_HTTP_BODY
    else
      workflow_permissions_error="GitHub Actions workflow permissions are inaccessible or unsupported on $repo (HTTP $PROTECT_HTTP_STATUS)."
    fi
  else
    workflow_permissions_error="GitHub Actions workflow permissions are inaccessible or unsupported on $repo (HTTP $PROTECT_HTTP_STATUS)."
  fi

  local workflows=null workflows_error=''
  if ! workflows=$(project_protect_remote_workflows "$repo"); then
    workflows=null
    workflows_error="Workflow files are inaccessible or unsupported on $repo."
  fi

  local team_effective_requested=$team_requested
  if [ "$team_effective_requested" = false ] && [ "$(jq -r '.team // false' <<<"$workflows")" = true ]; then
    team_effective_requested=true
  fi
  if [ "$team_effective_requested" = false ] && [ "$repo_given" = false ] && project_protect_team_requested; then
    team_effective_requested=true
  fi

  local evaluation
  evaluation=$(jq -n \
    --argjson settings "$settings" \
    --argjson classic "$classic" \
    --argjson rules "$rules" \
    --argjson managed "$managed" \
    --argjson actions "$actions" \
    --argjson workflow_permissions "$workflow_permissions" \
    --argjson workflows "$workflows" \
    --argjson team_requested "$team_effective_requested" \
    --argjson exceptions "$exceptions" \
    --argjson rulesets_waived "$PROTECT_RULESETS_WAIVED" \
    --argjson verify_unfiltered "$verify_unfiltered" \
    --arg branch "$branch" \
    --arg repo "$repo" \
    --arg managed_state "$managed_state" \
    --argjson rulesets_inaccessible "$rulesets_inaccessible" \
    --argjson rules_inaccessible "$rules_inaccessible" \
    --argjson classic_inaccessible "$classic_inaccessible" \
    --argjson multiple_managed "$multiple_managed" \
    --arg actions_error "$actions_error" \
    --arg workflow_permissions_error "$workflow_permissions_error" \
    --arg workflows_error "$workflows_error" \
    -f "$PROJECT_PROTECT_EFFECTIVE")

  if [ "$mode" = --status ]; then
    project_protect_print_audit "$evaluation" "$repo" "$branch"
    if [ "$(jq '.blockers + .issues | length' <<<"$evaluation")" -gt 0 ]; then
      project_protect_print_findings "$evaluation"
      project_error "Playbook PR protection is not effective on $repo."
    fi
    if [ "$exceptions" = '{}' ]; then
      printf 'Playbook PR protection is effective on %s.\n' "$repo"
    else
      printf 'Playbook PR protection is effective on %s, with exceptions: %s.\n' "$repo" "$(jq -r 'keys | join(", ")' <<<"$exceptions")"
    fi
    return
  fi

  if [ "$(jq '.blockers | length' <<<"$evaluation")" -gt 0 ]; then
    jq -r '.blockers[] | "Protection blocker: \(.)"' <<<"$evaluation" >&2
    project_error "Cannot apply Playbook PR protection on $repo while protection settings are inaccessible or unsupported."
  fi
  if [ "$PROTECT_RULESETS_WAIVED" = true ] && [ "$(jq -r '.team' <<<"$evaluation")" = true ]; then
    project_error "Team protection needs GitHub rulesets, which are unavailable on $repo, so protection cannot be applied."
  fi
  if [ "$(jq -r '.summary.allow_squash_merge' <<<"$evaluation")" != true ]; then
    project_error "Enable squash merges in GitHub settings first."
  fi
  project_protect_checks_ready "$repo" "$branch"

  local team_effective desired merged existing_core merged_core
  team_effective=$(jq -r '.team' <<<"$evaluation")
  desired=$(jq -n --arg name "$name" --argjson team "$team_effective" --argjson required "$PROTECT_REQUIRED" -f "$PROJECT_PROTECT_DESIRED")
  if [ "$PROTECT_RULESETS_WAIVED" = true ]; then
    :
  elif [ "$managed_state" = present ]; then
    jq -e '.target == "branch" and (.bypass_actors | type == "array") and
      .conditions.ref_name == {include: ["~DEFAULT_BRANCH"], exclude: []}' <<<"$managed" >/dev/null ||
      project_error "Review the existing ruleset scope and bypass list on GitHub before applying protection."
    merged=$(jq -n --argjson existing "$managed" --argjson desired "$desired" --arg branch "$branch" --argjson drop_contexts "$(jq -c --arg verify "$PROTECT_VERIFY" '[if has("verify") then $verify else empty end]' <<<"$exceptions")" -f "$PROJECT_PROTECT_MERGE")
    existing_core=$(jq -S -c '{name, target, enforcement, bypass_actors, conditions, rules}' <<<"$managed")
    merged_core=$(jq -S -c . <<<"$merged")
    if [ "$existing_core" != "$merged_core" ]; then
      gh api --hostname github.com --method PUT "repos/$repo/rulesets/$id" --input - <<<"$merged" >/dev/null
    fi
  elif [ "$managed_state" = absent ]; then
    gh api --hostname github.com --method POST "repos/$repo/rulesets" --input - <<<"$desired" >/dev/null
  fi

  if [ "$(jq -r '.summary.delete_branch_on_merge' <<<"$evaluation")" != true ]; then
    gh api --hostname github.com --method PATCH "repos/$repo" -F delete_branch_on_merge=true >/dev/null
  fi

  local actions_changed actions_payload
  actions_changed=$(jq -r '
    .summary.actions as $a | .summary.workflows as $w |
    if $a.available != true then false
    elif $a.enabled != true then false
    elif $a.sha_pinning_supported then
      (if ($a.sha_pinning_required == true or $w.require_sha_pinning) then ($a.sha_pinning_required != true) else false end)
    else false end
  ' <<<"$evaluation")
  if [ "$actions_changed" = true ]; then
    actions_payload=$(jq -c '
      .summary.actions as $a | .summary.workflows as $w |
      {enabled: true}
      + (if $a.allowed_actions != null then {allowed_actions: $a.allowed_actions} else {} end)
      + (if $a.sha_pinning_supported then
          {sha_pinning_required: (if $a.sha_pinning_required == true or $w.require_sha_pinning then true else false end)}
         else {} end)
    ' <<<"$evaluation")
    gh api --hostname github.com --method PUT "repos/$repo/actions/permissions" --input - <<<"$actions_payload" >/dev/null
  fi

  local workflow_permissions_changed
  workflow_permissions_changed=$(jq -r '
    .summary.workflow_permissions as $w |
    if $w.available != true then false
    else (($w.default_workflow_permissions != "read") or ($w.can_approve_pull_request_reviews != false)) end
  ' <<<"$evaluation")
  if [ "$workflow_permissions_changed" = true ]; then
    gh api --hostname github.com --method PUT "repos/$repo/actions/permissions/workflow" \
      -F default_workflow_permissions=read -F can_approve_pull_request_reviews=false >/dev/null
  fi
  printf 'Playbook PR protection applied on %s.\n' "$repo"
}
