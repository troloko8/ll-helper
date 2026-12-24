#!/usr/bin/env bash
# Validate LLHelper Codex instructions, skills, guidance and related docs.
# Run bash scripts/check-agent-context.sh from the Git root or use the
# corresponding relative path from a subdirectory.
set -uo pipefail

LAUNCH_DIR="$(pwd -P)"
GIT_ROOT=""
if GIT_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
  REPO_ROOT="$GIT_ROOT"
else
  REPO_ROOT="$LAUNCH_DIR"
fi
cd "$REPO_ROOT" || exit 1

FAIL=0
WARN=0

pass() { printf '  [OK]   %s\n' "$1"; }
warn() { printf '  [WARN] %s\n' "$1"; WARN=$((WARN + 1)); }
fail() { printf '  [FAIL] %s\n' "$1"; FAIL=$((FAIL + 1)); }

approx_tokens() {
  local bytes="$1"
  printf '%s' $(((bytes + 3) / 4))
}

is_empty_value() {
  case "$1" in
    ''|'""'|"''") return 0 ;;
    *) return 1 ;;
  esac
}

TMPDIR_CHECK=$(mktemp -d) || exit 1
trap 'rm -rf "$TMPDIR_CHECK"' EXIT

# Exclusions applied to every file discovery. Using a bash array keeps the
# patterns as separate arguments (quoting inside a plain string does not work).
FIND_EXCLUDE=(
  -not -path '*/node_modules/*'
  -not -path '*/target/*'
  -not -path '*/__MACOSX/*'
  -not -name '.DS_Store'
  -not -name '._*'
)

find . -name 'AGENTS.md' "${FIND_EXCLUDE[@]}" | sort >"$TMPDIR_CHECK/agents_md.txt"
find . -path '*/.agents/guidance/*' -name '*.md' "${FIND_EXCLUDE[@]}" | sort >"$TMPDIR_CHECK/codex_guidance_md.txt"
find . -path '*/.agents/skills/*' -name '*.md' "${FIND_EXCLUDE[@]}" | sort >"$TMPDIR_CHECK/codex_skills_md.txt"
cat "$TMPDIR_CHECK/codex_guidance_md.txt" "$TMPDIR_CHECK/codex_skills_md.txt" | sort -u >"$TMPDIR_CHECK/codex_md.txt"
{
  cat "$TMPDIR_CHECK/agents_md.txt" "$TMPDIR_CHECK/codex_md.txt"
  find ./docs -name '*.md' "${FIND_EXCLUDE[@]}"
  find ./backend ./frontend -maxdepth 1 -name '*.md' "${FIND_EXCLUDE[@]}"
} | sort -u >"$TMPDIR_CHECK/all_md.txt"

echo "== 1. Codex project discovery =="
if [ -z "$GIT_ROOT" ]; then
  fail "Validator was launched outside a Git worktree; Codex project discovery may start at the wrong directory"
else
  pass "Git project root resolved to $REPO_ROOT"
fi
case "$LAUNCH_DIR/" in
"$REPO_ROOT"/*) pass "Launch directory is inside the resolved Git project" ;;
*) fail "Launch directory $LAUNCH_DIR is outside the resolved Git project $REPO_ROOT" ;;
esac
for owner in AGENTS.md backend/AGENTS.md frontend/AGENTS.md; do
  if [ ! -s "$owner" ]; then
    fail "$owner missing or empty"
  fi
  override="${owner%.md}.override.md"
  if [ -s "$override" ]; then
    fail "$override shadows $owner in Codex discovery"
  fi
done
for dir in .agents/skills .agents/guidance; do
  [ -d "$dir" ] || fail "Git root is missing $dir"
done

echo ""
echo "== 2. Empty / near-empty infrastructure files =="
empty=0
while IFS= read -r f; do
  [ -z "$f" ] && continue
  size=$(wc -c <"$f" | tr -d ' ')
  if [ "$size" -eq 0 ]; then
    fail "$f is 0 bytes"
    empty=1
  elif [ "$size" -lt 50 ]; then
    warn "$f is only ${size} bytes — suspicious"
  fi
done <"$TMPDIR_CHECK/all_md.txt"
[ "$empty" -eq 0 ] && pass "No empty infrastructure files"

echo ""
echo "== 3. Codex skill frontmatter validity =="
frontmatter_ok=1
: >"$TMPDIR_CHECK/codex_skill_names.txt"
while IFS= read -r f; do
  [ -z "$f" ] && continue
  case "$f" in
  */.agents/skills/*/SKILL.md)
    opener=$(head -1 "$f" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    if [ "$opener" != '---' ]; then
      fail "$f: missing or malformed frontmatter opener"
      frontmatter_ok=0
      continue
    fi
    closer_line=$(grep -n '^---$' "$f" | sed -n '2p' | cut -d: -f1)
    if [ -z "$closer_line" ]; then
      fail "$f: missing frontmatter closer '---'"
      frontmatter_ok=0
      continue
    fi
    fm=$(sed -n "1,${closer_line}p" "$f")
    name=$(echo "$fm" | grep '^name:' | head -1 | sed 's/^name: *//;s/[[:space:]]*$//;s/^"//;s/"$//')
    description=$(echo "$fm" | grep '^description:' | head -1 | sed 's/^description: *//;s/[[:space:]]*$//;s/^"//;s/"$//')

    if is_empty_value "$name"; then
      fail "$f: Codex skill frontmatter has no 'name'"
      frontmatter_ok=0
    else
      printf '%s\n' "$name" >>"$TMPDIR_CHECK/codex_skill_names.txt"
      if ! [[ "$name" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
        fail "$f: Codex skill name '$name' must use lowercase hyphen-case"
        frontmatter_ok=0
      fi
      skill_dir=$(basename "$(dirname "$f")")
      if [ "$name" != "$skill_dir" ]; then
        fail "$f: Codex skill name '$name' does not match directory '$skill_dir'"
        frontmatter_ok=0
      fi
    fi
    if is_empty_value "$description"; then
      fail "$f: Codex skill frontmatter has no 'description'"
      frontmatter_ok=0
    fi
    ;;
  esac
done <"$TMPDIR_CHECK/codex_skills_md.txt"

duplicate_skill_names=$(sort "$TMPDIR_CHECK/codex_skill_names.txt" | uniq -d)
if [ -n "$duplicate_skill_names" ]; then
  while IFS= read -r name; do
    [ -n "$name" ] && fail "Duplicate Codex skill name: $name"
  done <<<"$duplicate_skill_names"
  frontmatter_ok=0
fi

USER_CODEX_SKILL_HOME="${CODEX_HOME:-$HOME/.codex}/skills"
USER_SKILL_ROOTS=("$HOME/.agents/skills" "$USER_CODEX_SKILL_HOME")
while IFS= read -r name; do
  [ -z "$name" ] && continue
  for user_skill_root in "${USER_SKILL_ROOTS[@]}"; do
    if [ -f "$user_skill_root/$name/SKILL.md" ]; then
      warn "Codex skill '$name' exists in both repository and user scope ($user_skill_root/$name); duplicate discovery may be ambiguous"
    fi
  done
done < <(sort -u "$TMPDIR_CHECK/codex_skill_names.txt")

[ "$frontmatter_ok" -eq 1 ] && pass "All Codex skills have valid frontmatter"

echo ""
echo "== 4. Absolute local paths (must be repo-relative) =="
found_abs=0
while IFS= read -r f; do
  [ -z "$f" ] && continue
  matches=$(grep -nE '/(Users|home)/[A-Za-z0-9_.-]+/' "$f" 2>/dev/null)
  if [ -n "$matches" ]; then
    fail "$f contains an absolute local path"
    echo "$matches" | sed 's/^/      /'
    found_abs=1
  fi
done <"$TMPDIR_CHECK/all_md.txt"
[ "$found_abs" -eq 0 ] && pass "No absolute /Users/... or /home/... paths found"

echo ""
echo "== 5. Stale or forbidden terms outside changelog/backlog =="
stale_matches=$(
  grep -lE 'CardDesc|cardDesc|card_desc|Flyway|flyway' \
    $(cat "$TMPDIR_CHECK/all_md.txt") 2>/dev/null \
  | grep -vE '(changelog|backlog)\.md$'
)
if [ -n "$stale_matches" ]; then
  while IFS= read -r m; do
    [ -n "$m" ] && warn "$m contains a stale/forbidden term"
  done <<<"$stale_matches"
else
  pass "No stale/forbidden terms found outside changelog.md/backlog.md"
fi

echo ""
echo "== 6. Exactly one active sprint declared =="
if [ -f docs/roadmap/current-sprint.md ]; then
  sprint_headers=$(grep -c '^## Sprint ' docs/roadmap/current-sprint.md)
  if [ "$sprint_headers" -eq 1 ]; then
    pass "current-sprint.md declares exactly one sprint"
  elif [ "$sprint_headers" -eq 0 ]; then
    warn "current-sprint.md has no '## Sprint' header — check manually"
  else
    fail "current-sprint.md declares $sprint_headers sprints — should be exactly one"
  fi
else
  fail "docs/roadmap/current-sprint.md not found"
fi

echo ""
echo "== 7. No hardcoded sprint references outside current-sprint.md/changelog.md/backlog.md =="
stale_sprint=$(
  grep -lE '(\*\*Sprint:\*\*[[:space:]]*Sprint [0-9]\.[0-9]+|Fixes Sprint [0-9]\.[0-9]+ Task #[0-9]+|Sprint [0-9]\.[0-9]+ Task #[0-9]+)' \
    $(cat "$TMPDIR_CHECK/all_md.txt") 2>/dev/null \
  | grep -vE '(current-sprint|changelog|backlog)\.md$'
)
if [ -n "$stale_sprint" ]; then
  while IFS= read -r m; do
    [ -n "$m" ] && warn "$m has a hardcoded sprint reference — should point to docs/roadmap/current-sprint.md instead"
  done <<<"$stale_sprint"
else
  pass "No hardcoded sprint references found outside current-sprint.md/changelog.md/backlog.md"
fi

echo ""
echo "== 8. No static 'current project is Level X' assertions in AGENTS and skills/guidance =="

static_level=$(
  grep -ilE 'current (project|level) is Level [0-9]|project is Level [0-9]|we are at Level [0-9]' \
    $(cat "$TMPDIR_CHECK/agents_md.txt") $(cat "$TMPDIR_CHECK/codex_md.txt") 2>/dev/null \
  | grep -vE '(current-sprint|changelog|backlog|roadmap)\.md$' || true
)
if [ -n "$static_level" ]; then
  while IFS= read -r m; do
    [ -n "$m" ] && warn "$m contains a static 'current project is Level X' assertion"
  done <<<"$static_level"
else
  pass "No static level assertions in AGENTS and skills/guidance"
fi

echo ""
echo "== 9. Contradictory DB index declarations (heuristic) =="
# If an index name appears in both an implemented/done context and a pending/todo
# context across the normative DB docs, that is likely a contradiction.
# We ignore summary/status lines that mention both (e.g. "Partially implemented ...
# still pending") and changelog lines with TODO/Sprint dates.
db_contradiction=0
DB_DOCS="docs/database/relationships.md docs/database/schema-ownership.md"
DB_COMBINED="$TMPDIR_CHECK/db_combined.md"
: > "$DB_COMBINED"
for db_doc in $DB_DOCS; do
  [ -f "$db_doc" ] || continue
  awk -v f="$db_doc" '{print f ":" NR ":" $0}' "$db_doc" >> "$DB_COMBINED"
done

all_idx=$(
  for db_doc in $DB_DOCS; do
    [ -f "$db_doc" ] && cat "$db_doc"
  done | grep -oE '(idx|uk|pk)_[[:alnum:]_]+' | sort -u
)

for name in $all_idx; do
  # Implemented: explicit done markers or migration version.
  # Exclude lines that also talk about "pending", "Backlog", "not created" or "still".
  impl=$(grep -E "($name)" "$DB_COMBINED" \
    | grep -iE '(✅|\[x\]|Added in V[0-9]+|✓)' \
    | grep -viE '(pending|Backlog|not created|still|remaining|Partially)' \
    | head -1)
  # Pending: explicit pending markers, "not created", or Backlog in a status column.
  # Exclude lines that also contain done markers or look like changelog/history.
  pend=$(grep -E "($name)" "$DB_COMBINED" \
    | grep -iE '(Pending|not created|Backlog|⏳|\[ \]|deferred)' \
    | grep -viE '(✅|\[x\]|Added in V[0-9]+|✓|Sprint [0-9]\.[0-9]|TODO)' \
    | head -1)
  if [ -n "$impl" ] && [ -n "$pend" ]; then
    loc=$(printf '%s' "$impl" | cut -d: -f1,2 | tr ':' ':')
    warn "$loc and related: index '$name' appears both as implemented and pending"
    db_contradiction=1
  fi
done
[ "$db_contradiction" -eq 0 ] && pass "No contradictory DB index declarations found"

echo ""
echo "== 10. Broken relative markdown references (best-effort) =="
# Planned references: files that are deliberately referenced before creation.
# Add paths here (repo-relative, no leading ./) only when a forward-reference is
# approved and documented. Remove the entry once the file is created.
PLANNED_REFS=""

is_planned_ref() {
  local ref_clean="$1"
  for planned in $PLANNED_REFS; do
    [ "$ref_clean" = "$planned" ] && return 0
  done
  return 1
}

broken=0
while IFS= read -r f; do
  [ -z "$f" ] && continue
  case "$f" in
  */changelog.md | */backlog.md) continue ;;
  esac
  dir=$(dirname "$f")

  # Backtick-wrapped .md paths: `some/path/file.md` or `file.md` or with #anchor
  refs_bt=$(grep -oE '\`[A-Za-z0-9_.@/-]+(/[A-Za-z0-9_.@/-]+)+\.md(#[A-Za-z0-9_.-]+)?\`' "$f" \
    | tr -d '\`' | sed 's/#.*//' | sort -u)
  # Markdown links: [text](some/path/file.md) or [text](file.md), with optional #anchor
  refs_md=$(grep -oE '\[([^]]+)\]\([^)]+\.md(#[^)]+)?\)' "$f" \
    | sed -E 's/.*\]\(([^)]+)\)/\1/' | sed 's/#.*//' \
    | grep -vE '^(https?|mailto):' | sort -u)

  for ref in $refs_bt $refs_md; do
    [ -z "$ref" ] && continue
    ref_clean="${ref#/}"
    ref_clean="${ref_clean#./}"
    if [ ! -e "$REPO_ROOT/$ref_clean" ] && [ ! -e "$dir/$ref_clean" ]; then
      if is_planned_ref "$ref_clean"; then
        pass "$f → $ref (planned, not yet created)"
      else
        fail "$f references missing file: $ref"
        broken=1
      fi
    fi
  done
done <"$TMPDIR_CHECK/all_md.txt"
[ "$broken" -eq 0 ] && pass "No broken .md references found (best-effort check)"

echo ""
echo "== 11. Active instruction paths and guidance metadata =="
before_paths=$FAIL
while IFS= read -r f; do
  # Sprint records and history can describe removed files.
  case "$f" in
    */current-sprint.md|*/changelog.md) continue ;;
  esac
  if grep -qE '\.windsurf/|AGENTS\.override\.md|docs/roadmap/LL_Helper_Project_Roadmap\.md' "$f"; then
    fail "$f references a retired instruction or roadmap path"
  fi
done <"$TMPDIR_CHECK/all_md.txt"
while IFS= read -r f; do
  if grep -qE '^(trigger|globs):' "$f"; then
    fail "$f contains unsupported trigger/globs frontmatter"
  fi
done <"$TMPDIR_CHECK/codex_guidance_md.txt"
[ "$FAIL" -eq "$before_paths" ] && pass "No retired paths or unsupported guidance metadata"

echo ""
echo "== 12. Required Codex routes =="
before_routes=$FAIL
check_routes() {
  local owner="$1" target
  shift
  for target in "$@"; do
    if [ ! -s "$target" ]; then
      fail "Missing route target: $target"
    elif ! grep -qF "\`$target\`" "$owner"; then
      fail "$owner does not route to $target"
    fi
  done
}

sync_guide=.agents/guidance/documentation-sync.md
check_routes AGENTS.md backend/AGENTS.md frontend/AGENTS.md "$sync_guide" \
  docs/roadmap/current-sprint.md .agents/skills/{database,testing,design-decision,pre-commit-review,ai-infrastructure-review}/SKILL.md
check_routes backend/AGENTS.md backend/CONVENTIONS.md "$sync_guide" \
  .agents/guidance/backend/{entity,liquibase,mapstruct,testing}-conventions.md \
  .agents/skills/{database,testing}/SKILL.md
check_routes frontend/AGENTS.md frontend/CONVENTIONS.md "$sync_guide" \
  .agents/guidance/frontend/{fsd,testing}-conventions.md \
  docs/frontend/DESIGN.md docs/frontend/design-reference/MANIFEST.md
for owner in AGENTS.md frontend/AGENTS.md "$sync_guide"; do
  check_routes "$owner" docs/frontend/integration/{BACKEND_CONTRACT_INVENTORY,FRONTEND_INTEGRATION_MAP}.md
done
[ "$FAIL" -eq "$before_routes" ] && pass "Root, backend, frontend and documentation routes are present"

echo ""
echo "== 13. Critical project rules =="
check_semantic_clause() {
  local owner="$1"
  local pattern="$2"
  local label="$3"
  if [ -f "$owner" ] && grep -qiE "$pattern" "$owner"; then
    pass "$label"
  else
    fail "$owner is missing critical semantic coverage: $label"
  fi
}

check_semantic_clause AGENTS.md 'Do not commit, push' 'Publication requires an explicit request'
check_semantic_clause backend/AGENTS.md 'ownership inside the transaction' 'Backend mutations require ownership checks'
check_semantic_clause frontend/AGENTS.md 'FSD imports only downward' 'Frontend imports follow FSD direction'
check_semantic_clause .agents/skills/design-decision/SKILL.md 'references/feature-design-note\.md' 'Design-decision routes feature-note detail progressively'
check_semantic_clause .agents/skills/ai-infrastructure-review/SKILL.md 'auto-generated memory' 'Infrastructure review rejects memory as a source of truth'
check_semantic_clause .agents/skills/ai-infrastructure-review/SKILL.md 'full normative instruction' 'Infrastructure review prohibits duplicate instructions'
check_semantic_clause .agents/guidance/frontend/fsd-conventions.md '\.gitkeep.*initial scaffold' 'FSD guidance preserves the initial-scaffold .gitkeep exception'
check_semantic_clause .agents/guidance/backend/liquibase-conventions.md 'createIndex' 'Liquibase guidance requires an explicit index change when needed'
check_semantic_clause .agents/guidance/backend/entity-conventions.md 'defaults and update triggers' 'Entity guidance keeps technical timestamps database-managed'
check_semantic_clause .agents/skills/database/references/timestamp-migrations.md 'explicitly in the service' 'Timestamp guidance keeps business timestamps event-managed in services'
check_semantic_clause .agents/skills/testing/SKILL.md 'RestAssured' 'Testing routing preserves the planned Level 3 HTTP mechanism'
check_semantic_clause .agents/skills/testing/references/controller-tests.md 'AccessDeniedException' 'Controller testing distinguishes service ownership 403 behavior'

echo ""
echo "== 14. .codex/rules contains permissions only =="
codex_rules_ok=1
if [ ! -e .codex/rules ]; then
  pass ".codex/rules is absent; no shell permission policy is currently required"
elif [ ! -d .codex/rules ]; then
  fail ".codex/rules exists but is not a directory"
  codex_rules_ok=0
else
  while IFS= read -r f; do
    [ -z "$f" ] && continue
    case "$f" in
    *.rules) ;;
    *)
      fail "$f is not a Codex permission .rules file"
      codex_rules_ok=0
      continue
      ;;
    esac
    if [ ! -s "$f" ]; then
      fail "$f is empty"
      codex_rules_ok=0
    elif ! grep -qE '^[[:space:]]*prefix_rule[[:space:]]*\(' "$f"; then
      warn "$f has no prefix_rule permission entry; verify it with Codex execpolicy tooling"
    fi
    if grep -qiE '(FSD|testing conventions|entity conventions|documentation sync|roadmap|architecture conventions)' "$f"; then
      fail "$f contains project guidance; move it to AGENTS.md, .agents/guidance, or .agents/skills"
      codex_rules_ok=0
    fi
  done < <(find .codex/rules -type f 2>/dev/null | sort)
  [ "$codex_rules_ok" -eq 1 ] && pass ".codex/rules contains only shell permission rules"
fi

echo ""
echo "== 15. Progressive skill references =="
codex_reference_routing_ok=1
for ref in .agents/skills/database/references/{schema-ownership,foreign-keys-and-indexes,timestamp-migrations}.md \
           .agents/skills/testing/references/{unit-tests,controller-tests,testcontainers}.md \
           .agents/skills/design-decision/references/feature-design-note.md; do
  if [ ! -s "$ref" ]; then
    fail "Required skill reference missing or empty: $ref"
    codex_reference_routing_ok=0
  fi
done
while IFS= read -r f; do
  [ -z "$f" ] && continue
  skill_root=$(dirname "$(dirname "$f")")
  ref_path="${f#"$skill_root"/}"
  if [ -f "$skill_root/SKILL.md" ] && grep -qF "$ref_path" "$skill_root/SKILL.md"; then
    pass "$f is routed from its parent SKILL.md"
  else
    fail "$f is not routed from its parent SKILL.md"
    codex_reference_routing_ok=0
  fi
done < <(find .agents/skills -path '*/references/*.md' -type f 2>/dev/null | sort)

while IFS= read -r owner; do
  if grep -qF 'references/' "$owner"; then
    fail "$owner routes directly to a deep reference. Route through the parent skill."
    codex_reference_routing_ok=0
  fi
done <"$TMPDIR_CHECK/agents_md.txt"
[ "$codex_reference_routing_ok" -eq 1 ] && pass "Codex deep references remain progressively disclosed"

echo ""
echo "== 16. Codex project context estimates (approximate: 4 bytes/token) =="
# Keep the catalog estimate comparable across runs. Actual clients may omit
# descriptions. Exclude personal instructions, plugins and optional file bodies.
skill_catalog_bytes=0
while IFS= read -r f; do
  [ -z "$f" ] && continue
  name=$(grep '^name:' "$f" | head -1 | sed 's/^name: *//')
  description=$(grep '^description:' "$f" | head -1 | sed 's/^description: *//')
  catalog_entry="$name $description ${f#./}"
  skill_catalog_bytes=$((skill_catalog_bytes + $(printf '%s\n' "$catalog_entry" | wc -c)))
done < <(find .agents/skills -mindepth 2 -maxdepth 2 -name SKILL.md 2>/dev/null | sort)

pass "Repository skill catalog estimate: $skill_catalog_bytes bytes (names, descriptions, paths)"
# Codex reads ancestors from the project root to the working directory.
# Keep sibling scopes separate. A cross-cutting task can load the other file on demand.
while IFS= read -r owner; do
  scope_dir=$(dirname "$owner")
  dir="$scope_dir"
  scope_bytes=0
  while :; do
    if [ -f "$dir/AGENTS.md" ]; then
      scope_bytes=$((scope_bytes + $(wc -c <"$dir/AGENTS.md")))
    fi
    [ "$dir" = "." ] && break
    dir=$(dirname "$dir")
  done
  if [ "$scope_bytes" -gt 32768 ]; then
    warn "$scope_dir AGENTS.md chain exceeds the default 32 KiB project_doc_max_bytes"
  fi
  pass "$scope_dir: $scope_bytes AGENTS.md bytes, ~$(approx_tokens "$((scope_bytes + skill_catalog_bytes))") tokens including the repository skill catalog"
done <"$TMPDIR_CHECK/agents_md.txt"

optional_codex_bytes=0
while IFS= read -r f; do
  optional_codex_bytes=$((optional_codex_bytes + $(wc -c <"$f")))
done <"$TMPDIR_CHECK/codex_md.txt"
pass "All optional guidance and skill files on disk: ~$(approx_tokens "$optional_codex_bytes") tokens"

echo ""
echo "================================"
echo "FAIL: $FAIL   WARN: $WARN"
if [ "$FAIL" -gt 0 ]; then
  echo "Result: FAILED — fix the FAIL items above before committing infra changes."
  exit 1
else
  echo "Result: PASSED (warnings do not block)."
  exit 0
fi
