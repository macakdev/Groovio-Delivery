#!/bin/bash
# PostToolUse on Bash (doc-sync, automatic mode): a command that archived a
# change of this project leaves .claude/.doc-push-pending, which the Stop hook
# turns into a silent /doc-push. Only in a project with a product doc.
#
# The words "openspec archive" in a message, a search or a file are not an
# archive: heavy-gate.py --archives reads the command. A change named literally
# must then be in openspec/changes/archive of the project, of the folder the
# command ran in or of the change's worktree. When the change cannot be told
# (a variable, a command the parser gives up on), the marker is left: a
# needless push finds nothing to do, a missed one leaves the doc behind.
input=$(cat)
case $input in
  *openspec*archive*) ;;
  *) exit 0 ;;
esac
command=$(printf '%s' "$input" | jq -r '.tool_input.command // empty')
case $command in
  *openspec*archive*) ;;
  *) exit 0 ;;
esac

cwd=$(printf '%s' "$input" | jq -r '.cwd // empty')
dir=${CLAUDE_PROJECT_DIR:-$cwd}
dir=${dir:-$PWD}
grep -q '^Product doc:' "$dir/CLAUDE.md" 2>/dev/null || exit 0

here=$(cd "$(dirname "$0")" && pwd)
ids=$(printf '%s' "$command" | python3 -I "$here/heavy-gate.py" --archives) || ids='?'

archived() { # change-id
  local root f
  for root in "$dir" "$cwd" "$dir/.claude/worktrees/$1"; do
    [ -n "$root" ] || continue
    for f in "$root"/openspec/changes/archive/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-"$1"; do
      [ -d "$f" ] && return 0
    done
  done
  return 1
}

for id in $(printf '%s' "$ids" | tr '?' '_'); do
  if [ "$id" = _ ] || archived "$id"; then
    mkdir -p "$dir/.claude" && touch "$dir/.claude/.doc-push-pending"
    exit 0
  fi
done
exit 0
