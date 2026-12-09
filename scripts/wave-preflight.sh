#!/bin/bash
# What a wave would trip over, checked before anything is claimed, so a wave
# does not stop at night on a refused rebase. Run in the main checkout.
#
#   wave-preflight.sh <base branch>
#
# Prints one line per problem and, for missing permission rules, the JSON to
# add to .claude/settings.local.json. Also lists workers left from an earlier
# run (.claude/ship/*/report.json still running, proposed or at a gate) and processes
# still running in .claude/worktrees/ (ship-reap.sh).
# Exit: 0 nothing missing (left-over workers are information, not a problem),
#       1 something is missing, 2 not a git repository, 64 usage.
set -u
base=${1:-}
[ -n "$base" ] || { echo "usage: wave-preflight.sh <base branch>" >&2; exit 64; }
here=$(cd "$(dirname "$0")" && pwd)
root=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "wave-preflight: not in a git repository" >&2; exit 2; }
cd "$root" || exit 2
missing=0

# 1. Worktrees and context packs must be ignored, or the main checkout is never clean.
for p in .claude/worktrees/x .claude/ship/x; do
  git check-ignore -q "$p" || { echo "gitignore: add ${p%x} to .gitignore"; missing=1; }
done

# 2. Clean main checkout on the base branch.
branch=$(git rev-parse --abbrev-ref HEAD)
[ "$branch" = "$base" ] || { echo "branch: the main checkout is on $branch, not $base"; missing=1; }
[ -z "$(git status --porcelain)" ] || { echo "clean: the main checkout has uncommitted changes (git status)"; missing=1; }

# 3. Allow rules for the integration commands. The integrator and the workers run
#    git in a worktree as `git -C <worktree> …` (a `cd` into another directory
#    followed by git prompts even with a rule). A matching rule is resolved before
#    the auto-mode classifier, so a rebase does not wait on a refusal at night.
need='Bash(git -C * rebase *)
Bash(git -C * add *)
Bash(git -C * commit *)
Bash(git merge --ff-only *)
Bash(git worktree *)
Bash(git branch -d *)
Bash(openspec archive *)'
have=$(for f in .claude/settings.json .claude/settings.local.json "$HOME/.claude/settings.json"; do
  [ -f "$f" ] && jq -r '.permissions.allow[]? // empty' "$f" 2>/dev/null
done)
covered() { # rule
  local r=$1 inner prefix
  printf '%s\n' "$have" | grep -qxF -- "$r" && return 0
  printf '%s\n' "$have" | grep -qxE 'Bash|Bash\(\*\)|Bash\(git \*\)|Bash\(git:\*\)' && case $r in "Bash(git"*) return 0 ;; esac
  inner=${r#Bash(}
  inner=${inner%)}
  prefix=${inner% \*}
  printf '%s\n' "$have" | grep -qxF -- "Bash($prefix:*)"
}
absent=
while IFS= read -r r; do
  covered "$r" || absent="$absent$r"$'\n'
done <<< "$need"
if [ -n "$absent" ]; then
  missing=1
  echo "permissions: these integration commands have no allow rule:"
  printf '%s' "$absent" | sed 's/^/  /'
  echo "  add to .claude/settings.local.json:"
  printf '%s' "$absent" | jq -R . | jq -s '{permissions: {allow: .}}' | sed 's/^/  /'
  git check-ignore -q .claude/settings.local.json ||
    echo "  .claude/settings.local.json is not ignored: add it to .git/info/exclude first, or the checkout is no longer clean"
fi

# 4. Workers left from an earlier run (information: the integrator resumes them).
for f in .claude/ship/*/report.json; do
  [ -f "$f" ] || continue
  st=$(jq -r '.status // empty' "$f" 2>/dev/null)
  case $st in
    running|proposed|gate)
      echo "worker: $(jq -r '"\(.change) \(.status), tasks \(.tasks.done // "?")/\(.tasks.total // "?"), agent \(.agentId // "?"), since \(.startedAt // "?")"' "$f")" ;;
  esac
done

# 5. Processes still running in worktrees (information: test runners, browsers
#    and servers of a worker that died hold ports and CPU; the integrator stops
#    them with ship-reap.sh --kill once it knows no live worker owns them).
if [ -d .claude/worktrees ]; then
  "$here/ship-reap.sh" .claude/worktrees | sed 's/^/process: /'
fi

exit $missing
