#!/bin/bash
# SessionStart (doc-sync, automatic mode): tells Claude the project has a
# product doc, then first whether the project is outdated against the plugin,
# then in which language it works, how many product commits /doc-push has not
# written back since pushedCommit (ship.doc_state), where the plugin's scripts
# are, whether ship.heavy keeps heavy commands in check slots, how many
# decisions and verifications wait on the user and the router's first 8 lines
# (from the mirror), whether CLAUDE.md is over (or close to) its budget, and
# which /ship-wave workers were left running. Silent in a
# project without a "Product doc:" line. Written to the model in English; the
# model speaks to the user in the project's language.
input=$(cat)
dir=${CLAUDE_PROJECT_DIR:-$(printf '%s' "$input" | jq -r '.cwd // empty')}
dir=${dir:-$PWD}

doc=$(sed -n 's/^Product doc:[[:space:]]*//p' "$dir/CLAUDE.md" 2>/dev/null | head -n 1)
[ -n "$doc" ] || exit 0

case $doc in
  http://*|https://*) folder= ;;
  *) folder=${doc%/} ;;
esac
# Commits that change only the state file (and, for a Markdown doc, its folder)
# are /doc-pull and /doc-push themselves, not product work.
state_rel=$(sed -n "s/^[[:space:]]*doc_state:[[:space:]]*['\"]\{0,1\}\([^'\"#[:space:]]*\).*/\1/p" "$dir/openspec/config.yaml" 2>/dev/null | head -n 1)
state_rel=${state_rel:-.claude/doc-state.json}
pushed=$(jq -r '.pushedCommit // empty' "$dir/$state_rel" 2>/dev/null)
if [ -n "$pushed" ] && git -C "$dir" rev-parse -q --verify "$pushed^{commit}" >/dev/null 2>&1; then
  n=0
  for c in $(git -C "$dir" log --no-merges --format=%H "$pushed..HEAD"); do
    product=0
    for f in $(git -C "$dir" diff-tree --no-commit-id --name-only -r "$c"); do
      [ "$f" = "$state_rel" ] && continue
      [ -n "$folder" ] && case $f in "$folder"/*) continue ;; esac
      product=1
    done
    [ "$product" = 1 ] && n=$((n + 1))
  done
else
  n="unknown ($state_rel has no valid pushedCommit)"
fi

case $doc in
  http://*|https://*) backend=claude-docs ;;
  *) backend=markdown ;;
esac
printf 'The project has a product doc: %s (%s). The doc-sync skill applies, automatic mode.\n' "$doc" "$backend"

# Outdated project (older plugin, config of an older version, doc schema, missing
# .gitignore lines, competing skills): printed first, offered an upgrade; lanes that
# write stop on it in their preflight (skill upgrade), the quiet doc-push excepted.
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  found=$(python3 -I "$CLAUDE_PLUGIN_ROOT/scripts/project-check.py" --repo "$dir" 2>/dev/null)
  stale=$(printf '%s\n' "$found" | grep -v '^notice:')
  if [ -n "$stale" ]; then
    printf 'THE PROJECT IS OUTDATED against the plugin:\n%s\nTell the user in your first answer. Lanes that change something stop and ask before it is fixed.\n' "$stale"
    case $stale in
      *outdated:*) printf 'Offer /groovio-delivery:upgrade.\n' ;;
    esac
    case $stale in
      *blocking:*) printf 'Only the user migrates a doc on an old schema: /groovio-delivery:doc-migrate --dry-run, then for real.\n' ;;
    esac
  fi
  printf '%s\n' "$found" | sed -n 's/^notice:.*/&. No lane stops on this./p'
fi

printf 'Unsynced product commits: %s.\n' "$n"

if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  lang=$(python3 -I "$CLAUDE_PLUGIN_ROOT/scripts/language.py" lang --repo "$dir" 2>/dev/null)
  [ -n "$lang" ] && printf 'Project language: %s. Speak to the user in it and write the doc and the OpenSpec artifacts in it; the doc'"'"'s labels are in preflight.py (key vocab).\n' "$lang"
  printf 'Plugin scripts: %s/scripts (preflight.py, doc-snapshot.py, mirror.py, route.py, pack.py, doc-ops.py, decisions.py, change-check.py, project-check.py, language.py, ship-check.sh, ship-lock.sh, ship-reap.sh, wave-preflight.sh, retro.py, usage.py).\n' "$CLAUDE_PLUGIN_ROOT"
  if [ "$backend" = claude-docs ]; then
    printf 'The doc is read through a snapshot: export tabs as markdown (export, format "markdown"); the hook stores them and returns one line to the context. Never read the doc'"'"'s tables as XML; scripts parse them (doc-sync › Snapshot).\n'
  else
    printf 'The doc is the Markdown folder %s in the repo, one file per tab; scripts read it directly and doc-ops.py writes it; the main thread commits it on the base branch (doc-sync › Markdown doc).\n' "$doc"
  fi
fi

if CLAUDE_PROJECT_DIR="$dir" python3 -I "$CLAUDE_PLUGIN_ROOT/scripts/heavy-gate.py" --pattern >/dev/null 2>&1; then
  printf 'Heavy commands (ship.heavy: full test runs, builds, browsers) run only in a check slot, shared by every worktree and session: through ship-check.sh, or "%s/scripts/ship-lock.sh" run --shared -- bash -c '"'"'<command>'"'"'. The hook refuses the bare command.\n' "${CLAUDE_PLUGIN_ROOT:-<plugin>}"
fi

common=$(git -C "$dir" rev-parse --git-common-dir 2>/dev/null)
case $common in /*) ;; ?*) common="$dir/$common" ;; esac
mirror="$common/groovio/tracker.json"
if [ -n "$common" ] && [ -f "$mirror" ]; then
  # Schema 2 holds keys (decision, new); a schema 1 mirror from before 1.0 holds Slovak labels.
  d=$(jq '[.inbox[]? | select((.type == "decision" or .type == "rozhodnutie") and (.state == "new" or .state == "nové"))] | length' "$mirror" 2>/dev/null)
  [ -n "$d" ] && [ "$d" != "0" ] && printf 'Decisions waiting on the user: %s (/decide).\n' "$d"
  v=$(jq '[.inbox[]? | select((.type == "verify" or .type == "overenie") and ([.state] | inside(["done", "rejected", "hotové", "zamietnuté"]) | not))] | length' "$mirror" 2>/dev/null)
  [ -n "$v" ] && [ "$v" != "0" ] && printf 'Verifications waiting on the user (a device, playing it, time): %s (/verify).\n' "$v"
  # Where things stand, from the mirror as it is (it may be older than the doc): saves the first "where are we?".
  if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
    state=$(python3 -I "$CLAUDE_PLUGIN_ROOT/scripts/route.py" --repo "$dir" 2>/dev/null | head -n 8)
    [ -n "$state" ] && printf 'State from the mirror (may be older than the doc):\n%s\n' "$state"
  fi
fi


budget=$(sed -n 's/^[[:space:]]*claude_md_budget:[[:space:]]*\([0-9][0-9]*\).*/\1/p' "$dir/openspec/config.yaml" 2>/dev/null | head -n 1)
if [ -n "$budget" ]; then
  size=$(wc -c < "$dir/CLAUDE.md" | tr -d ' ')
  if [ "$size" -gt "$budget" ]; then
    printf 'CLAUDE.md has %s B, the budget is %s B: move what single changes taught into their specs.\n' "$size" "$budget"
  elif [ $((budget - size)) -lt 1500 ]; then
    printf 'CLAUDE.md has %s of %s B (less than 1.5 kB left): before the next change, move what single changes taught into their specs once, not bit by bit with every change.\n' "$size" "$budget"
  fi
fi

# Workers of /ship-wave do not survive the session that started them. A report
# still running or at a gate is a worker to resume, unless its agent is alive
# (this hook also runs after a compaction, when the workers still run). A
# proposed report is never waited on: its propose worker ended on purpose and
# the change needs a fresh apply worker.
for f in "$dir"/.claude/ship/*/report.json; do
  [ -f "$f" ] || continue
  st=$(jq -r '.status // empty' "$f" 2>/dev/null)
  line=$(jq -r '"\(.change) (\(.status), tasks \(.tasks.done // "?")/\(.tasks.total // "?"), since \(.startedAt // "?"))"' "$f" 2>/dev/null)
  case $st in
    running|gate)
      printf 'Wave worker in progress: %s. If its agent is not alive (ListAgents; after a restart it never is), /ship-wave takes it over with resume, otherwise wait for it.\n' "$line" ;;
    proposed)
      printf 'Wave worker in progress: %s. The proposal is done: /ship-wave starts a new worker with resume: apply; do not wait for the old one.\n' "$line" ;;
  esac
done
exit 0
