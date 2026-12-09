#!/bin/bash
# Runs a project's checks in order and prints one verdict line per step, so the
# caller reads a few lines instead of the logs. Works for any project type: the
# steps are the project's own commands from its ship: block.
#
#   ship-check.sh [--logs DIR] [--env-error REGEX] [--no-retry] [--retry NAME=COMMAND]...
#                 [--timeout S] STEP...
#   ship-check.sh scope <base> <glob>
#
# STEP is NAME=COMMAND, or NAME!=COMMAND for an exclusive step. Every step runs
# under ship-lock.sh: a plain step takes one of the repo's check slots
# (`ship.slots`, shared by every worktree and session), an exclusive one waits
# until the machine is free of other checks. Each step runs with `bash -c` in
# the current directory, with SHIP_SLOT and SHIP_CPUS set by the lock.
#
# A red step runs once more (unless --no-retry): green the second time is
# "flaky" and counts as passed. `--retry NAME=COMMAND` makes that second run a
# different command, e.g. only the failed tests of the first run; it must be
# red itself when the first run never reached the tests (a build error), or a
# broken step passes as flaky. A red step
# whose output matches --env-error is "env": the machine is not ready (a
# permission dialog, a locked screen, a missing device); it is never retried,
# the user has to act. Stops at the first red or env step.
#
# Time on a verdict line is the run itself; time spent waiting for a slot is
# printed apart ("waited 3m10s for a slot"), so a queue never looks like slow
# tests.
#
# Exit: 0 pass (flaky included), 1 red, 3 env, 75 slot not acquired, 64 usage.
#
# `scope` prints the names (no directory, no extension) of the files changed
# since <base> that match <glob>, comma-separated, for steps that can run a
# subset (e.g. only the UI test files a change added or touched).
set -u
here=$(cd "$(dirname "$0")" && pwd)

if [ "${1:-}" = scope ]; then
  [ $# -eq 3 ] || { echo "usage: ship-check.sh scope <base> <glob>" >&2; exit 64; }
  base=$2
  glob=$3
  out=
  while IFS= read -r f; do
    [ -n "$f" ] && [ -e "$f" ] || continue
    # shellcheck disable=SC2254
    case $f in
      $glob)
        n=${f##*/}
        n=${n%.*}
        case ",$out," in *",$n,"*) ;; *) out="${out:+$out,}$n" ;; esac ;;
    esac
  done < <(git diff --name-only "$base"...HEAD 2>/dev/null)
  printf '%s\n' "$out"
  exit 0
fi

logs=
env_re=
retry=1
retries=
timeout=${SHIP_LOCK_TIMEOUT:-3600}
while [ $# -gt 0 ]; do
  case $1 in
    --logs) logs=$2; shift 2 ;;
    --env-error) env_re=$2; shift 2 ;;
    --no-retry) retry=0; shift ;;
    --retry) retries="$retries$2"$'\n'; shift 2 ;;
    --timeout) timeout=$2; shift 2 ;;
    --) shift; break ;;
    -*) echo "ship-check: unknown option $1" >&2; exit 64 ;;
    *) break ;;
  esac
done
[ $# -gt 0 ] || { echo "usage: ship-check.sh [--logs DIR] [--env-error REGEX] [--no-retry] [--retry NAME=COMMAND]... [--timeout S] NAME[!]=COMMAND..." >&2; exit 64; }
logs=${logs:-${TMPDIR:-/tmp}/ship-check.$$}
mkdir -p "$logs" || exit 64

run() { # exclusive command logfile
  if [ "$1" = 1 ]; then
    "$here/ship-lock.sh" run --timeout "$timeout" -- bash -c "$2" > "$3" 2>&1
  else
    "$here/ship-lock.sh" run --shared --timeout "$timeout" -- bash -c "$2" > "$3" 2>&1
  fi
}

mmss() { printf '%dm%02ds' $(($1 / 60)) $(($1 % 60)); }
waited() { sed -n 's/^ship-lock: acquired after \([0-9][0-9]*\)s$/\1/p' "$@" 2>/dev/null | awk '{s += $1} END {print s + 0}'; }
# Run time without the wait, then the wait apart: took <start> <log>...
took() {
  local start=$1 w s
  shift
  w=$(waited "$@")
  s=$(( $(date +%s) - start - w ))
  [ $s -lt 0 ] && s=0
  mmss $s
  [ "$w" -gt 0 ] && printf ' (waited %s for a slot)' "$(mmss "$w")"
}
retry_cmd() { # name
  printf '%s' "$retries" | sed -n "s/^$1=//p" | head -n 1
}

env_line() { [ -n "$env_re" ] && grep -Em1 -- "$env_re" "$1" | cut -c1-200; }

flaky=
for step in "$@"; do
  case $step in *=*) ;; *) echo "ship-check: a step is NAME=COMMAND, got: $step" >&2; exit 64 ;; esac
  name=${step%%=*}
  cmd=${step#*=}
  excl=0
  case $name in *!) excl=1; name=${name%!} ;; esac
  log="$logs/$name.log"
  rm -f "$logs/$name.retry.log"
  start=$(date +%s)
  run "$excl" "$cmd" "$log"
  rc=$?
  if [ $rc -eq 75 ] && grep -q '^ship-lock: not acquired' "$log"; then
    echo "$name: no slot in ${timeout}s ($("$here/ship-lock.sh" status | tr '\n' ' '))"
    echo "verdict: lock"
    exit 75
  fi
  if [ $rc -eq 0 ]; then
    echo "$name: pass $(took "$start" "$log")"
    continue
  fi
  hit=$(env_line "$log")
  if [ -n "$hit" ]; then
    echo "$name: env — $hit — $log"
    echo "verdict: env"
    exit 3
  fi
  if [ "$retry" = 1 ]; then
    log2="$logs/$name.retry.log"
    cmd2=$(retry_cmd "$name")
    run "$excl" "${cmd2:-$cmd}" "$log2"
    rc2=$?
    if [ $rc2 -eq 75 ] && grep -q '^ship-lock: not acquired' "$log2"; then
      echo "$name: red, and no slot in ${timeout}s for the retry ($("$here/ship-lock.sh" status | tr '\n' ' ')) — first run: $log"
      echo "verdict: lock"
      exit 75
    fi
    if [ $rc2 -eq 0 ]; then
      echo "$name: flaky (red, then green on retry) $(took "$start" "$log" "$log2") — first run: $log"
      flaky="$flaky $name"
      continue
    fi
    log=$log2
    hit=$(env_line "$log")
    if [ -n "$hit" ]; then
      echo "$name: env — $hit — $log"
      echo "verdict: env"
      exit 3
    fi
  fi
  echo "$name: red $(took "$start" "$logs/$name.log" "$logs/$name.retry.log") — $log"
  tail -n 15 "$log" | sed 's/^/    /'
  echo "verdict: red"
  exit 1
done
echo "verdict: pass${flaky:+ (flaky:$flaky)}"
exit 0
