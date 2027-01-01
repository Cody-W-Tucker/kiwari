kiwari_project_root() {
  git rev-parse --show-toplevel 2>/dev/null || pwd -P
}

kiwari_cache_dir() {
  local dir=${XDG_CACHE_HOME:-${HOME:-/nonexistent}/.cache}/kiwari/sgconfig tmpdir
  kiwari_cache=
  if [ -n "${kiwari_cache_dir_fallback:-}" ]; then
    kiwari_cache=$kiwari_cache_dir_fallback
    return 0
  fi
  if mkdir -p "$dir" 2>/dev/null && [ -w "$dir" ]; then
    kiwari_cache=$dir
    return 0
  fi
  echo "kiwari: cannot write sgconfig cache directory: $dir; using a temporary cache" >&2
  kiwari_cache_dir_fallback=
  for tmpdir in "${TMPDIR:-/tmp}" /tmp; do
    [ -n "$tmpdir" ] && [ -d "$tmpdir" ] && [ -w "$tmpdir" ] || continue
    if kiwari_cache_dir_fallback=$(mktemp -d "$tmpdir/kiwari-sgconfig.XXXXXX" 2>/dev/null) &&
      [ -n "$kiwari_cache_dir_fallback" ] && [ -d "$kiwari_cache_dir_fallback" ] && [ -w "$kiwari_cache_dir_fallback" ]; then
      break
    fi
    kiwari_cache_dir_fallback=
  done
  [ -n "$kiwari_cache_dir_fallback" ] || return 1
  trap '[ -z "${kiwari_cache_dir_fallback:-}" ] || rm -rf -- "$kiwari_cache_dir_fallback"' EXIT
  kiwari_cache=$kiwari_cache_dir_fallback
}

kiwari_baseline_sgconfig() {
  local root=$1 cache key dir work file
  local -a baseline dirs
  mapfile -t baseline < <(baseline_rule_files)
  mapfile -t dirs < <(local_rule_dirs | while read -r file; do
    case "$file" in
      /*) echo "$file" ;;
      *) echo "$root/$file" ;;
    esac
  done)
  key=$({
    echo "$KIWARI_RULES"
    echo "$KIWARI_LANGUAGES"
    printf 'baseline %s\n' "${baseline[@]}"
    printf 'local %s\n' "${dirs[@]}"
  } | sha256sum | cut -c1-16)
  kiwari_baseline_config=
  kiwari_cache_dir || return 1
  cache=$kiwari_cache
  [ -n "$cache" ] && [ -d "$cache" ] && [ -w "$cache" ] || return 1
  dir=$cache/$key
  if [ ! -f "$dir/sgconfig.yml" ]; then
    work=$(mktemp -d "$cache/.$key.XXXXXX") || return 1
    if [ -z "$work" ] || [ ! -d "$work" ]; then
      [ -z "$work" ] || rm -rf -- "$work"
      return 1
    fi
    mkdir -p "$work/rules" || {
      rm -rf -- "$work"
      return 1
    }
    for file in "${baseline[@]}"; do
      [ -n "$file" ] || continue
      install -Dm644 "$file" "$work/rules/${file#"$KIWARI_RULES"/}" || {
        rm -rf -- "$work"
        return 1
      }
    done
    {
      echo "$KIWARI_LANGUAGES"
      echo 'ruleDirs:'
      jq -nr --arg path "$dir/rules" '"  - " + ($path | tojson)'
      for file in "${dirs[@]}"; do
        [ -n "$file" ] && jq -nr --arg path "$file" '"  - " + ($path | tojson)'
      done
    } >"$work/sgconfig.yml" || {
      rm -rf -- "$work"
      return 1
    }
    mv -T "$work" "$dir" 2>/dev/null || rm -rf -- "$work"
  fi
  [ -n "$dir" ] && [ -f "$dir/sgconfig.yml" ] || return 1
  kiwari_baseline_config=$dir/sgconfig.yml
}

kiwari_sgconfig() {
  local root rules config previous_pwd status=0
  sg_args=(--custom-languages allow --config)
  root=$(kiwari_project_root)
  rules="$root/checks/rules"
  if [ -f "$root/checks/kiwari.yml" ] ||
    { [ -d "$rules/blood" ] && cmp -s "$root/checks/sgconfig.yml" "$KIWARI_LOCAL_SGCONFIG"; }; then
    previous_pwd=$PWD
    cd "$root" || return 1
    kiwari_baseline_sgconfig "$root" || status=$?
    cd "$previous_pwd" || return 1
    [ "$status" -eq 0 ] || return 1
    config=$kiwari_baseline_config
    [ -n "$config" ] && [ -f "$config" ] || return 1
  elif [ -f "$root/checks/sgconfig.yml" ]; then
    if [ -d "$rules" ]; then
      sg_args=(--config)
      config=$root/checks/sgconfig.yml
    else
      config=$KIWARI_EMPTY_SGCONFIG
    fi
  elif [ -z "$(rule_files "$rules")" ] || diff -rq "$rules" "$KIWARI_RULES" >/dev/null 2>&1; then
    config=$KIWARI_SGCONFIG
  else
    config=$(mktemp -t kiwari-sgconfig.XXXXXX.yml)
    jq -n --arg base "$KIWARI_RULES" --arg local "$rules" -r '"ruleDirs: " + ([$base, $local] | tojson)' >"$config"
    echo "$KIWARI_LANGUAGES" >>"$config"
  fi
  sg_args+=("$config")
}

kiwari_check_declaration() {
  local root=$1 status=0 file language id reason hash line rest
  local -A upstream_ids upstream_languages upstream_language_of declared_languages_here
  [ -f "$root/checks/kiwari.yml" ] || return 0
  if ! declaration_readable "$root/checks/kiwari.yml"; then
    echo "checks/kiwari.yml: no readable languages list, so no Kiwari rule would run. Write languages: with one '- name' line per language." >&2
    return 1
  fi
  while read -r file; do
    [ -n "$file" ] || continue
    upstream_ids[$(rule_id "$file")]=1
    upstream_languages[$(rule_language "$file")]=1
    upstream_language_of[$(rule_id "$file")]=$(rule_language "$file")
  done < <(rule_files "$KIWARI_RULES")
  while read -r file; do
    [ -n "$file" ] || continue
    id=$(rule_id "$file")
    if [ -n "${upstream_ids[$id]:-}" ]; then
      echo "$file: $id is Kiwari's rule, and a copy here stops updates to it reaching this project. Delete the copy with its tests so Kiwari's runs, and send what it changes home with kiwari-request-feature; a rule only this project needs gets its own id." >&2
      status=1
    fi
  done < <(cd "$root" && local_rule_files)
  while read -r language; do
    [ -n "$language" ] || continue
    if [ -z "${upstream_languages[$language]:-}" ]; then
      echo "checks/kiwari.yml: the locked Kiwari has no rules for $language, so naming it takes nothing. Remove it, or write this project's own rules for it in checks/rules." >&2
      status=1
    fi
  done < <(cd "$root" && declared_languages)
  while read -r language; do
    [ -n "$language" ] && declared_languages_here[$language]=1
  done < <(cd "$root" && declared_languages)
  while IFS= read -r line; do
    [ -n "$line" ] || continue
    id=${line%%$'\t'*}
    rest=${line#*$'\t'}
    hash=${rest##*$'\t'}
    reason=${rest%$'\t'*}
    [ -n "$id" ] || continue
    if [ -z "${upstream_ids[$id]:-}" ]; then
      echo "checks/kiwari.yml: $id is switched off, but the locked Kiwari has no such rule; it was renamed or retired. Remove the line." >&2
      status=1
    elif [ -z "${declared_languages_here[${upstream_language_of[$id]}]:-}" ]; then
      echo "checks/kiwari.yml: $id is switched off, but this project does not take ${upstream_language_of[$id]}; kiwari rules add ${upstream_language_of[$id]} takes it first, or remove the line." >&2
      status=1
    elif [ -z "${reason//[[:space:]]/}" ]; then
      echo "checks/kiwari.yml: $id is switched off without saying why. Give the reason this project does not want it, so the next agent and Kiwari can read the choice." >&2
      status=1
    fi
  done < <(cd "$root" && declared_off)
  return "$status"
}

kiwari_check_rules() {
  local root rules tests file severity reason enabled=0 config output snapshotted status=0
  root=$(kiwari_project_root)
  rules="$root/checks/rules"
  tests="$root/checks/tests"
  kiwari_check_declaration "$root" || status=1
  while read -r file; do
    [ -n "$file" ] || continue
    severity=$(rule_severity "$file")
    reason=$(rule_meta "$file" disabled)
    if [ "$severity" = off ] && [ -z "$reason" ]; then
      echo "${file#"$root"/}: severity off switches the rule off without saying why. Add metadata.disabled with the reason this project does not want it, so the next agent and Kiwari can read the choice." >&2
      status=1
    elif [ -n "$reason" ] && [ "$severity" != off ]; then
      echo "${file#"$root"/}: metadata.disabled says the rule is off, but its severity is ${severity:-unset}. Set severity: off, or remove disabled to turn it back on." >&2
      status=1
    elif [ "$severity" != off ]; then
      enabled=1
    fi
  done < <(rule_files "$rules")
  if [ "$enabled" -eq 1 ] && [ -d "$tests" ]; then
    config=$(mktemp -t kiwari-sgtest.XXXXXX.yml)
    jq -nr --arg rules "$rules" --arg tests "$tests" '"ruleDirs: " + ([$rules] | tojson) + "\ntestConfigs: " + ([{testDir: $tests}] | tojson)' >"$config"
    echo "$KIWARI_LANGUAGES" >>"$config"
    if ! output=$(ast-grep test --custom-languages allow --skip-snapshot-tests --config "$config" 2>&1); then
      if ! grep -q 'No test cases were run' <<<"$output" || grep -q 'matched no rule' <<<"$output"; then
        printf '%s\n' "$output" >&2
        echo "A rule in checks/rules no longer passes its tests in checks/tests. Fix the rule or the cases; a test whose rule was deleted goes with it." >&2
        status=1
      fi
    fi
    snapshotted=$(find "$tests/__snapshots__" -maxdepth 1 -type f -name '*-snapshot.yml' 2>/dev/null |
      sed 's|.*/||; s/-snapshot\.yml$//; s/[][\\.^$*+?(){}|]/\\&/g' | paste -sd '|' -)
    if [ -n "$snapshotted" ] && ! output=$(ast-grep test --custom-languages allow --config "$config" --filter "^($snapshotted)$" 2>&1); then
      printf '%s\n' "$output" >&2
      echo "A rule's output no longer matches its snapshot in checks/tests/__snapshots__. Fix the rule, or, when the new output is right, update the snapshot with ast-grep test --config $config --update-all." >&2
      status=1
    fi
  fi
  return "$status"
}
