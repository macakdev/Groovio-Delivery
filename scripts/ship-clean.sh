#!/bin/bash
# Removes the context pack of an archived change: .claude/ship/<id>/ in the
# main checkout, nothing else. Run it as a command of its own, last: a refused
# or failed removal must never take a doc write, a stamp or a commit with it.
#
#   ship-clean.sh <change-id> ...   the packs of these changes
#   ship-clean.sh --all             every pack whose change is archived
#   ship-clean.sh --list            what --all would remove; removes nothing
#
# A pack is removed only when all of this holds, else the line says why not:
#   - the id is a change-id and .claude/ship/<id> is a real folder, not a link;
#   - the change is archived in the commit the main checkout is on
#     (openspec/changes/archive/<date>-<id>) and not open in openspec/changes/;
#   - no worktree of the change is left in .claude/worktrees/<id>;
#   - its report.json does not say `running`.
#
# Prints one line per pack: `removed: …`, `would remove: …` or `kept: … — why`.
# Exit: 0 nothing refused, 1 a named pack was kept, 2 not a git repository, 64 usage.
set -u
usage() { echo "usage: ship-clean.sh <change-id> ... | --all | --list" >&2; exit 64; }
[ $# -gt 0 ] || usage

common=$(git rev-parse --git-common-dir 2>/dev/null) || { echo "ship-clean: not in a git repository" >&2; exit 2; }
main=$(cd "$common/.." && pwd -P) || exit 2
packs="$main/.claude/ship"

why_not() { # change-id: prints why its pack stays, nothing when it may go
  local id=$1 pack="$packs/$1"
  printf '%s\n' "$id" | grep -qE '^[a-z0-9]+(-[a-z0-9]+)*$' || { echo "not a change-id"; return; }
  [ ! -L "$main/.claude" ] && [ ! -L "$packs" ] && [ ! -L "$pack" ] || { echo "a symbolic link, not a folder"; return; }
  [ -d "$pack" ] || { echo "no such pack"; return; }
  [ ! -e "$main/openspec/changes/$id" ] || { echo "the change is still open"; return; }
  git -C "$main" ls-tree --name-only HEAD openspec/changes/archive/ 2>/dev/null |
    grep -qE "^openspec/changes/archive/[0-9]{4}-[0-9]{2}-[0-9]{2}-$id\$" || { echo "the change is not archived"; return; }
  [ ! -e "$main/.claude/worktrees/$id" ] || { echo "its worktree is still there"; return; }
  [ "$(jq -r '.status // empty' "$pack/report.json" 2>/dev/null)" != running ] || { echo "its worker is still running"; return; }
}

dry=0
named=1
case $1 in
  --all | --list)
    [ $# -eq 1 ] || usage
    [ "$1" = --list ] && dry=1
    named=0
    set --
    for d in "$packs"/*/; do
      [ -d "$d" ] && set -- "$@" "$(basename "$d")"
    done ;;
  -*) usage ;;
esac

rc=0
for id in "$@"; do
  why=$(why_not "$id")
  if [ -n "$why" ]; then
    echo "kept: $id — $why"
    [ $named = 1 ] && rc=1
  elif [ $dry = 1 ]; then
    echo "would remove: .claude/ship/$id"
  elif rm -r "$packs/$id"; then
    echo "removed: .claude/ship/$id"
  else
    echo "kept: $id — it could not be removed"
    rc=1
  fi
done
exit $rc
