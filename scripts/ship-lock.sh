#!/bin/bash
# Check slots: how many heavy commands (full test suites, builds, browsers) may
# run at once across every worktree and every session of a repo, and an
# exclusive mode for steps that need the machine to themselves (UI flows that
# take keyboard focus, timing suites, benchmarks).
#
#   ship-lock.sh run [--shared] [--slots N] [--timeout SECONDS] -- <command> [args...]
#   ship-lock.sh status
#
# Without --shared the command is exclusive: it waits until no other command
# holds a slot and no shared command may start meanwhile. With --shared it
# takes one of N slots. N: --slots, else $SHIP_SLOTS, else `slots:` in the
# repo's openspec/config.yaml, else 1.
#
# The slots live in the git common dir, so every worktree of a repo shares
# them. The command gets SHIP_SLOT (0..N-1: a check that starts a server takes
# its port from it) and SHIP_CPUS (the cores its slot may use: all of them for
# an exclusive command, cores/N for a shared one). A command that already runs
# inside a slot (SHIP_SLOT set) runs directly, so nesting never deadlocks.
#
# On stderr: "ship-lock: waiting for <holder>" once, and
# "ship-lock: acquired after <S>s" when it had to wait.
#
# Exit code: the command's, or 75 when no slot was acquired in time; 2 not a git
# repository, 64 usage, 143 stopped by a signal while waiting.
set -u

common_dir() {
  local common
  common=$(git rev-parse --git-common-dir 2>/dev/null) || { echo "ship-lock: not in a git repository" >&2; exit 2; }
  (cd "$common" && pwd)
}

holder_alive() { # dir
  local pid made now
  if [ ! -f "$1/owner" ]; then
    # Just created by another process that has not written its owner yet:
    # alive for 30 s after the directory appeared.
    made=$(stat -f %m "$1" 2>/dev/null || stat -c %Y "$1" 2>/dev/null || echo 0)
    now=$(date +%s)
    [ $((now - made)) -lt 30 ]
    return
  fi
  pid=$(sed -n 's/^pid=//p' "$1/owner" 2>/dev/null)
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

held() { [ -d "$1" ] && holder_alive "$1"; }

# Take a lock directory, or take it over when its holder died.
take() { # dir
  if mkdir "$1" 2>/dev/null; then
    write_owner "$1"
    return 0
  fi
  if ! holder_alive "$1"; then
    rm -rf "$1"
    if mkdir "$1" 2>/dev/null; then
      write_owner "$1"
      return 0
    fi
  fi
  return 1
}

write_owner() {
  printf 'pid=%s\ncmd=%s\ncwd=%s\nsince=%s\n' "$$" "$cmd_line" "$PWD" "$(date '+%Y-%m-%dT%H:%M:%S%z')" > "$1/owner"
}

holder_cmd() { sed -n 's/^cmd=//p' "$1/owner" 2>/dev/null | cut -c1-120; }

config_slots() {
  local top
  top=$(git rev-parse --show-toplevel 2>/dev/null) || return
  sed -n 's/^[[:space:]]*slots:[[:space:]]*\([0-9][0-9]*\).*/\1/p' "$top/openspec/config.yaml" 2>/dev/null | head -n 1
}

cpus() {
  sysctl -n hw.ncpu 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2
}

cmd=${1:-}
shift || true
COMMON=$(common_dir) || exit 2
EXCL="$COMMON/groovio-ship.lock"
SLOT="$COMMON/groovio-ship.slot"

case $cmd in
  status)
    found=0
    for d in "$EXCL" "$SLOT".*; do
      [ -d "$d" ] || continue
      found=1
      name=${d##*/groovio-ship.}
      [ "$name" = lock ] && name=exclusive
      if holder_alive "$d"; then echo "held $name:"; else echo "stale $name:"; fi
      sed 's/^/  /' "$d/owner" 2>/dev/null
    done
    [ $found = 1 ] || echo "free"
    exit 0 ;;
  run) ;;
  *) echo "usage: ship-lock.sh run [--shared] [--slots N] [--timeout S] -- <command...> | status" >&2; exit 64 ;;
esac

timeout=${SHIP_LOCK_TIMEOUT:-3600}
shared=0
slots=
while [ $# -gt 0 ]; do
  case $1 in
    --timeout) timeout=$2; shift 2 ;;
    --shared) shared=1; shift ;;
    --slots) slots=$2; shift 2 ;;
    --) shift; break ;;
    *) break ;;
  esac
done
[ $# -gt 0 ] || { echo "ship-lock: no command" >&2; exit 64; }
cmd_line="$*"

# Already inside a slot (a check script run by a check script): no second slot.
if [ -n "${SHIP_SLOT:-}" ]; then
  "$@"
  exit $?
fi

slots=${slots:-${SHIP_SLOTS:-$(config_slots)}}
case $slots in ''|*[!0-9]*|0) slots=1 ;; esac

mine= # held lock directories, one per line
release() {
  local d
  printf '%s\n' "$mine" | while IFS= read -r d; do [ -n "$d" ] && rm -rf "$d"; done
  mine=
}
trap 'release' EXIT
trap 'release; exit 143' INT TERM HUP

waited=0
announced=0
wait_step() { # holder dir
  if [ $announced -eq 0 ]; then
    echo "ship-lock: waiting for $(holder_cmd "$1")" >&2
    announced=1
  fi
  if [ "$waited" -ge "$timeout" ]; then
    echo "ship-lock: not acquired in ${timeout}s" >&2
    exit 75
  fi
  sleep 2
  waited=$((waited + 2))
}

if [ $shared = 1 ]; then
  # A pending or running exclusive command goes first; then any free slot.
  while :; do
    if held "$EXCL"; then wait_step "$EXCL"; continue; fi
    got=
    i=0
    while [ $i -lt "$slots" ]; do
      if take "$SLOT.$i"; then got=$i; break; fi
      i=$((i + 1))
    done
    if [ -n "$got" ]; then
      # An exclusive command may have queued between the check and the take.
      if held "$EXCL"; then rm -rf "$SLOT.$got"; wait_step "$EXCL"; continue; fi
      mine="$SLOT.$got"
      break
    fi
    wait_step "$SLOT.0"
  done
  n=$(cpus)
  export SHIP_SLOT=$got SHIP_CPUS=$(( n / slots > 0 ? n / slots : 1 ))
else
  # Queue first (no new shared command starts), then drain every slot in order.
  until take "$EXCL"; do wait_step "$EXCL"; done
  mine="$EXCL"
  i=0
  while [ $i -lt "$slots" ]; do
    if take "$SLOT.$i"; then
      mine="$mine
$SLOT.$i"
      i=$((i + 1))
    else
      wait_step "$SLOT.$i"
    fi
  done
  export SHIP_SLOT=0 SHIP_CPUS=$(cpus)
fi
[ "$waited" -gt 0 ] && echo "ship-lock: acquired after ${waited}s" >&2

# The slot is held while the command lives: a signal to this script goes on to
# the command, and the slot is released only after it has ended.
child=
stop() {
  if [ -n "$child" ]; then
    kill -TERM "$child" 2>/dev/null
    wait "$child" 2>/dev/null
  fi
  release
  exit 143
}
trap stop INT TERM HUP
"$@" <&0 &
child=$!
wait "$child"
rc=$?
child=
exit $rc
