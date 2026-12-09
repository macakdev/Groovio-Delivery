#!/bin/bash
# Processes left in a worktree: test runners, browsers, preview servers and
# shells whose working directory is inside <dir>, or whose command line names
# it. A worker that died (a frozen session, a restart) leaves them running;
# they hold ports and slots' worth of CPU nobody waits for.
#
#   ship-reap.sh [--kill] <dir>...
#
# Lists "pid command" per process. With --kill: TERM, up to 5 s, then KILL for
# what is left. Never touches itself or its own ancestors. Only the integrator
# runs it, and only on worktrees of its own wave (or on .claude/worktrees when
# no worker of any session is alive).
#
# Exit: 0 (nothing found, a list printed without --kill, or everything stopped),
#       1 something survived --kill, 64 usage.
set -u
kill=0
[ "${1:-}" = --kill ] && { kill=1; shift; }
[ $# -gt 0 ] || { echo "usage: ship-reap.sh [--kill] <dir>..." >&2; exit 64; }

dirs=
for d in "$@"; do
  [ -d "$d" ] || continue
  dirs="$dirs$(cd "$d" && pwd -P)"$'\n'
done
[ -n "$dirs" ] || exit 0

# Our own process and its ancestors are never candidates.
self=" $$ "
p=$PPID
while [ -n "$p" ] && [ "$p" -gt 1 ] 2>/dev/null; do
  self="$self$p "
  p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')
done

under() { # path → 0 when inside one of the dirs
  local d
  while IFS= read -r d; do
    [ -n "$d" ] || continue
    case $1 in "$d"|"$d"/*) return 0 ;; esac
  done <<< "$dirs"
  return 1
}

found=
# Working directory inside a dir.
pid=
while IFS= read -r line; do
  case $line in
    p*) pid=${line#p} ;;
    n*) under "${line#n}" && found="$found$pid"$'\n' ;;
  esac
done < <(lsof -nP -d cwd -Fpn 2>/dev/null)
# Command line naming a dir (servers started from the worktree's node_modules, etc.).
while IFS= read -r d; do
  [ -n "$d" ] || continue
  while read -r pid cmd; do
    case $cmd in *"$d"/*|*"$d") found="$found$pid"$'\n' ;; esac
  done < <(ps -axo pid=,command= 2>/dev/null)
done <<< "$dirs"

pids=
for p in $(printf '%s' "$found" | sort -un); do
  case $self in
    *" $p "*) ;;
    *) kill -0 "$p" 2>/dev/null && pids="$pids $p" ;;
  esac
done
[ -n "$pids" ] || exit 0

for p in $pids; do
  printf '%s %s\n' "$p" "$(ps -o command= -p "$p" 2>/dev/null | cut -c1-140)"
done
[ $kill = 1 ] || exit 0

kill -TERM $pids 2>/dev/null
i=0
while [ $i -lt 10 ]; do
  alive=
  for p in $pids; do kill -0 "$p" 2>/dev/null && alive="$alive $p"; done
  [ -n "$alive" ] || exit 0
  sleep 0.5
  i=$((i + 1))
done
kill -KILL $alive 2>/dev/null
sleep 0.5
left=
for p in $alive; do kill -0 "$p" 2>/dev/null && left="$left $p"; done
[ -z "$left" ] && exit 0
echo "ship-reap: still running:$left" >&2
exit 1
