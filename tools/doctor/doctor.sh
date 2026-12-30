failures=0
gaps=0
offers=0
passes=0
verbose=false
if [ $# -gt 1 ]; then
  echo "Usage: kiwari doctor [--verbose]  (--verbose also lists every check that passed)" >&2
  exit 2
fi
case "${1-}" in
  "") ;;
  --verbose) verbose=true ;;
  *)
    echo "Usage: kiwari doctor [--verbose]  (--verbose also lists every check that passed)" >&2
    exit 2
    ;;
esac

pass() {
  passes=$((passes + 1))
  if $verbose; then
    printf 'ok    %s\n' "$1"
  fi
}
fail() {
  printf 'fix   %s\n      %s\n' "$1" "$2"
  failures=$((failures + 1))
}
note() { printf 'note  %s\n      %s\n' "$1" "$2"; }
offer() {
  printf 'offer %s\n      %s\n' "$1" "$2"
  offers=$((offers + 1))
}
gap() {
  printf 'gap   %s\n      %s\n' "$1" "$2"
  gaps=$((gaps + 1))
}

input_drvs() {
  nix derivation show "$1" 2>/dev/null | jq -r '.derivations[].inputs.drvs | keys[]' 2>/dev/null || true
}

has_drv() {
  local escaped
  escaped=$(printf '%s' "$2" | sed 's/[^A-Za-z0-9_-]/\\&/g')
  grep -Eq -- "(^|/)[0-9a-z]{32}-$escaped(-[0-9][^/]*)?\.drv$" <<<"$1"
}

if ! root=$(git rev-parse --show-toplevel 2>/dev/null); then
  echo "kiwari doctor: run it inside the project's Git repository; Kiwari only works on projects kept in Git." >&2
  exit 2
fi
cd "$root"

legacy=false
[ -f checks/playbook.yml ] && legacy=true
[ -f AGENTS.md ] && grep -qix '## Playbook' AGENTS.md && legacy=true
[ -f flake.lock ] && jq -e '.nodes.root.inputs.playbook' flake.lock >/dev/null 2>&1 && legacy=true
[ -f flake.nix ] && grep -Eq '^[[:space:]]*playbook[[:space:]]*=' flake.nix && legacy=true
if $legacy; then
  fail "migration" "This project still uses the old playbook names; run kiwari migrate."
  exit 1
fi

system=$(nix eval --impure --raw --expr builtins.currentSystem)

alias=""
if [ -f flake.lock ]; then
  alias=$(jq -r '.nodes as $n | $n.root.inputs | to_entries[] | select(.key != "kiwari" and (.value | type) == "string" and ($n[.value].original.repo | IN("dev-templates", "kiwari"))) | .key' flake.lock | head -n 1)
fi
kiwari_section=""
if [ -f AGENTS.md ]; then
  kiwari_section=$(awk '
    started && /^## / {exit}
    started {print; next}
    tolower($0) == "## kiwari" {started = 1; print}' AGENTS.md)
fi
floating=false
input_name=""
if [ -f flake.lock ] && [ "$(jq -r '.nodes.root.inputs.kiwari // empty' flake.lock)" != "" ]; then
  input_name=kiwari
  stuck=$(jq -r '.nodes as $n | $n.root.inputs.kiwari | select(type == "string") | $n[.].original
    | if .rev then "pinned to revision \(.rev)"
      elif .type == "github" and .repo != "kiwari" then "read from \(.owner)/\(.repo)"
      else empty end' flake.lock)
  if [ -n "$stuck" ]; then
    fail "flake input" "The Kiwari input is $stuck, so nix flake update kiwari cannot bring in a newer Kiwari. Set its url to $KIWARI_URL in flake.nix and lock it again."
  else
    pass "flake input: kiwari is locked in flake.lock"
  fi
elif [ -n "$alias" ]; then
  input_name=$alias
  fail "flake input" "Kiwari is locked as input $alias; rename it to kiwari in flake.nix and flake.lock, as the bootstrap skill's wire.md shows, so every Kiwari command and skill resolves it."
elif grep -qsF "$KIWARI_URL -- agents" <<<"$kiwari_section"; then
  floating=true
  note "no flake input" "Every Kiwari command here runs the newest published version from $KIWARI_URL, so nothing needs updating and nothing pins it; add the Kiwari flake input when a run must be repeatable."
else
  fail "flake input" "Add Kiwari as a flake input named kiwari and lock it; every other piece runs the version that lock pins. A project that should not carry the input runs nix run $KIWARI_URL -- agents adopt instead, and every command then runs the newest published version."
fi

if [ -n "$input_name" ]; then
  expected_pointer="nix run --inputs-from . $input_name -- agents"
else
  expected_pointer="nix run $KIWARI_URL -- agents"
fi
if [ -n "$kiwari_section" ] && ! grep -qsF "$expected_pointer" <<<"$kiwari_section"; then
  fail "instructions" "AGENTS.md's Kiwari pointer does not run the Kiwari version this project uses; it must run '$expected_pointer show'. Delete its Kiwari section and run kiwari agents adopt, so the pointer matches how this project resolves Kiwari."
elif [ -n "$kiwari_section" ]; then
  pass "instructions: AGENTS.md points at kiwari agents show"
else
  fail "instructions" "Run kiwari agents adopt, then delete the paragraphs AGENTS.md copied from Kiwari, so the instructions agents read come from the Kiwari version this project runs instead of an old copy."
fi

if [ -f AGENTS.md ]; then
  agents_bytes=$(wc -c < AGENTS.md | tr -d '[:space:]')
  agents_byte_budget=8192
  if [ "$agents_bytes" -gt "$agents_byte_budget" ]; then
    note "instructions size" "AGENTS.md is $agents_bytes bytes, over the $agents_byte_budget-byte advisory budget. Keep root instructions lean; kiwari agents rules says what to cut."
  else
    pass "instructions size: AGENTS.md is $agents_bytes bytes"
  fi
  if [ -n "${KIWARI_AGENTS:-}" ] && [ -f "$KIWARI_AGENTS" ]; then
    copied=$(shared_prose_matches "$KIWARI_AGENTS" AGENTS.md)
    copied_count=${copied%%$'\t'*}
    copied_lines=${copied#*$'\t'}
    if [ "${copied_count:-0}" -gt 0 ]; then
      note "instructions shared prose" "$copied_count paragraph(s) in AGENTS.md match the locked starter/agents/AGENTS.md (lines $copied_lines). Delete the copied paragraphs and keep this project's overrides; kiwari agents show prints the locked version."
    fi
  fi
  read -ra skill_dirs <<<"${KIWARI_SKILLS:-}"
  for dir in "${skill_dirs[@]}"; do
    while IFS= read -r -d '' skill_file; do
      copied=$(shared_prose_matches "$skill_file" AGENTS.md)
      copied_count=${copied%%$'\t'*}
      if [ "${copied_count:-0}" -gt 0 ]; then
        note "instructions skill prose" "${copied_count} paragraph(s) in AGENTS.md (lines ${copied#*$'\t'}) copy the $(basename "$dir") skill's ${skill_file#"$dir"/}. Delete them and name the skill instead, so the copy cannot drift from the version this project runs."
      fi
    done < <(find "$dir" -name '*.md' -print0)
  done
  delivery=$(delivery_lines AGENTS.md | cut -f1 | paste -sd, | sed 's/,/, /g')
  if [ -n "$delivery" ]; then
    note "instructions delivery" "AGENTS.md gives delivery steps on line(s) $delivery. Delivery belongs to the shared instructions and the kata skill, and a pipeline step reading this file cannot tell those lines are not for it. Delete them, or start the paragraph with \"When you start a change for the person:\" as kiwari agents rules says."
  fi
fi

if ! $floating; then
  check_names=$(nix eval --json ".#checks.$system" --apply builtins.attrNames 2>/dev/null | jq -r '.[]' || true)
  lint_check=""
  for name in $check_names; do
    if has_drv "$(input_drvs ".#checks.$system.$name")" lint; then
      lint_check=$name
      break
    fi
  done
  if [ -n "$lint_check" ]; then
    pass "flake checks: checks.$system.$lint_check runs kiwari lint"
  else
    fail "flake checks" "Add a check that runs kiwari lint over the project, so nix flake check fails on a finding and no change merges past a lesson."
  fi

fi

if [ -f flake.nix ]; then
  if nix eval --raw ".#formatter.$system.name" >/dev/null 2>&1; then
    pass "formatter: flake exports a formatter for nix fmt"
  else
    note "formatter" "The flake has no formatter output, so nix fmt cannot format files when a turn ends. Add a treefmt formatter and a checks.formatting check as Kiwari's skills/kiwari-bootstrap/references/wire.md shows."
  fi
fi

shell_inputs=$(input_drvs ".#devShells.$system.default")
if $floating; then
  :
elif has_drv "$shell_inputs" tools; then
  pass "dev shell: tools carries kiwari and the Kiwari tools"
else
  fail "dev shell" "Put inputs.kiwari.packages.\${system}.tools on the default dev shell in place of the separate Kiwari packages, and run kiwari open with the project's languages from its hook, so a tool Kiwari adds or changes arrives with the lock."
fi

if ! $floating; then
  turn_name=$(nix eval --raw ".#packages.$system.turn-check.name" 2>/dev/null || true)
  case "$turn_name" in
    turn-check) pass "end of turn: packages.$system.turn-check is turn-check" ;;
    "") fail "end of turn" "Expose turn-check as packages.$system.turn-check, so every harness runs the end-of-turn check when an agent turn ends." ;;
    *) pass "end of turn: packages.$system.turn-check is this project's own check, $turn_name" ;;
  esac

fi

if command -v harness >/dev/null 2>&1; then
  pass "harness: harness runs the end-of-turn check when an agent turn ends"
else
  fail "harness" "Enable programs.kiwari from this flake's homeManagerModules.default in the system configuration, so every coding agent runs the end-of-turn check at the end of its turn and sees the rules while it edits."
fi

if [ -f .claude/settings.json ] && jq -e '[.hooks.Stop[]?.hooks[]?.command] | any(. == "nix run .#turn-check")' .claude/settings.json >/dev/null 2>&1; then
  fail "end of turn: Claude Code" "Remove the Stop hook running nix run .#turn-check from .claude/settings.json; harness already runs it, so the check would run twice."
fi

if [ -f .no-mistakes.yaml ]; then
  if $floating; then
    if grep -qF "$KIWARI_URL -- lint" .no-mistakes.yaml; then
      pass "pipeline: .no-mistakes.yaml runs the newest kiwari lint"
    else
      fail "pipeline" "Make the pipeline's lint command run nix run $KIWARI_URL -- lint, so the Kiwari checks gate every change."
    fi
  elif grep -q 'nix flake check' .no-mistakes.yaml; then
    pass "pipeline: .no-mistakes.yaml runs nix flake check"
  else
    fail "pipeline" "Make the pipeline's lint command run nix flake check from a clean worktree, so the Kiwari checks gate every change."
  fi
  step_budget=2048
  if oversized=$(yq -o=json . .no-mistakes.yaml | jq -r --argjson budget "$step_budget" '
    [paths(type == "string") as $path | select($path[-1] == "instructions")
      | {path: ($path | map(tostring) | join(".")), bytes: (getpath($path) | utf8bytelength)}
      | select(.bytes > $budget) | "\(.path) (\(.bytes) bytes)"] | join(", ")'); then
    if [ -n "$oversized" ]; then
      note "pipeline instructions size" "$oversized in .no-mistakes.yaml exceed the $step_budget-byte advisory budget per step. Point the step at a skill or a command by name instead of carrying the procedure, as kiwari agents rules says."
    else
      pass "pipeline instructions size: every step's instructions are within $step_budget bytes"
    fi
  else
    note "pipeline instructions size" "Could not read .no-mistakes.yaml as YAML, so its step instructions were not measured."
  fi
elif $floating; then
  fail "pipeline" "Add a .no-mistakes.yaml whose lint command runs nix run $KIWARI_URL -- lint, so the Kiwari checks gate every change."
else
  fail "pipeline" "Add a pipeline configuration whose lint command runs nix flake check from a clean worktree without an approved .envrc."
fi

if [ -f .no-mistakes.yaml ] && [[ "$(git rev-parse --path-format=absolute --git-common-dir)" != */.no-mistakes/* ]]; then
  if git remote get-url no-mistakes >/dev/null 2>&1; then
    pass "pipeline gate: the no-mistakes remote is set up"
  else
    note "pipeline gate" "This clone has no no-mistakes remote, so kata submit cannot submit a change. Run no-mistakes init once in the project, after origin is set."
  fi
fi

github_repo=""
origin=$(git remote get-url origin 2>/dev/null || true)
if [[ "$origin" =~ ^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)([[:alnum:]_.-]+/[[:alnum:]_.-]+)$ ]]; then
  github_repo=${BASH_REMATCH[2]%.git}
fi
if [ -n "$github_repo" ]; then
  if [ -z "${KIWARI_SELF-}" ] || [ ! -x "$KIWARI_SELF" ]; then
    note "protection: not verified" "The kiwari command is not available here, so GitHub repository protection on $github_repo was not checked. Run kiwari protect --status once kiwari is available."
  else
    protect_status=0
    protect_output=$(timeout 60 "$KIWARI_SELF" protect --status 2>&1) || protect_status=$?
    if [ "$protect_status" -eq 0 ]; then
      pass "protection: $(tail -n 1 <<<"$protect_output")"
    elif grep -qE '^kiwari: Could not read repository settings|^kiwari: Could not read the default branch|^Protection blocker: .*inaccessible or unsupported' <<<"$protect_output"; then
      note "protection: not verified" "$protect_output
GitHub repository protection on $github_repo could not be fully checked (offline, not logged in, no access, or unsupported settings). Run kiwari protect --status when GitHub is reachable; the project is not fully adopted until it passes."
    elif grep -qE '^kiwari: |multiple Kiwari PR protection rulesets' <<<"$protect_output"; then
      fail "protection" "$protect_output
Preview it with kiwari protect; each required check must succeed on the same recent pull request head before a repository admin runs kiwari protect --apply (add --team for a team repository), then verify with kiwari protect --status."
    else
      note "protection: not verified" "$protect_output
GitHub repository protection on $github_repo could not be checked (offline, not logged in, or no access to its rulesets). Run kiwari protect --status when GitHub is reachable; the project is not fully adopted until it passes."
    fi
  fi
else
  note "protection: not verified" "origin is not a GitHub repository, so GitHub repository protection was not checked. Point origin at github.com and run kiwari protect --status to verify a GitHub project."
fi

legacy_copy=false
if [ -f checks/sgconfig.yml ]; then
  upstream_ids=" $(rule_files "$KIWARI_RULES" | while read -r rule_file; do rule_id "$rule_file"; done | tr '\n' ' ') "
  while read -r rule_file; do
    [ -n "$rule_file" ] || continue
    if [ -n "$(rule_meta "$rule_file" kiwari)" ] || [[ "$upstream_ids" == *" $(rule_id "$rule_file") "* ]]; then
      legacy_copy=true
      break
    fi
  done < <(local_rule_files)
fi

if [ -f checks/kiwari.yml ]; then
  pass "rules: checks/kiwari.yml names the Kiwari baseline this project takes"
  rules_status=$("$KIWARI_TOOL_RULES" status --tsv)
  while IFS=$'\t' read -r state id _ detail; do
    case "$state" in
      copy) fail "rule $id" "$detail." ;;
      off-untaken) fail "rule $id" "$detail." ;;
      off-behind) fail "rule $id" "$detail." ;;
      off-retired) fail "rule $id" "$detail." ;;
      off) note "rule $id" "$detail" ;;
      missing) note "rule $id" "$detail, or leave it out." ;;
    esac
  done <<<"$rules_status"
elif [ -f checks/sgconfig.yml ] && $legacy_copy; then
  fail "rules" "This project carries copies of Kiwari's rules. Run kiwari rules migrate and commit the result: it deletes the copies never changed here, names the ones that were, switches off with their reasons the ones disabled here, and names the rest of the baseline in checks/kiwari.yml so they run from the locked Kiwari."
elif [ -f checks/sgconfig.yml ]; then
  note "rules" "checks/sgconfig.yml runs only this project's own rules; run kiwari rules migrate to name the Kiwari baseline in checks/kiwari.yml, keeping these rules."
else
  fail "rules" "Run kiwari rules add and commit checks/kiwari.yml, which names the languages whose kiwari rules this project runs."
fi

covered=$(for rule in $(active_rule_files); do rule_language "$rule"; done | sort -u)
for lang in $(project_languages); do
  if ! grep -qx "$lang" <<<"$covered"; then
    gap "lessons: $lang" "No rule covers $lang yet, here or in Kiwari; run kiwari fit for the lessons and a reference rule to start from."
  fi
done

while IFS= read -r file; do
  id=$(integration_field "$file" id)
  status=$(integration_field "$file" status)
  package=$(integration_field "$file" package)
  if has_drv "$shell_inputs" "$package"; then
    pass "integration $id ($status): $package is on the dev shell"
    ready=$(integration_field "$file" ready)
    if [ -n "$ready" ] && [ ! -e "$ready" ]; then
      note "integration $id: not set up" "$(integration_field "$file" setup)"
    fi
  elif integration_applies "$file"; then
    offer "integration $id ($status)" "$(integration_field "$file" offer) Bootstrap's Integrate step asks the person whether to take it."
  fi
done < <(integration_files)

if [ "$failures" -gt 0 ]; then
  printf '\n%s piece(s) to fix, %s gap(s) to report, %s integration(s) to offer; %s passed.\n' "$failures" "$gaps" "$offers" "$passes"
  exit 1
fi
printf '\nWiring complete; %s passed, %s gap(s) to report, %s integration(s) to offer.\n' "$passes" "$gaps" "$offers"
