#!/bin/bash
# Tests for the hook scripts, the check slots and the reaper. Run: tests/test-hooks.sh
# Needs bash, jq and git. Works in tests/.tmp (git-ignored), rebuilt each run.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
tmp="$root/tests/.tmp"
rm -rf "$tmp" && mkdir -p "$tmp"
pass=0
fail=0

ok() { pass=$((pass + 1)); }
bad() { fail=$((fail + 1)); echo "FAIL: $1"; }
check() { if eval "$2"; then ok; else bad "$1"; fi; }
held() { # lock dir...: wait up to 5 s until each exists (a background holder has started)
  local i=0 d all
  while [ $i -lt 50 ]; do
    all=1
    for d in "$@"; do [ -d "$d" ] || all=0; done
    [ $all = 1 ] && return 0
    sleep 0.1
    i=$((i + 1))
  done
  return 1
}

# A project with a product doc, a pushed commit and two later commits.
proj="$tmp/proj"
mkdir -p "$proj/.claude" "$proj/openspec"
git -C "$proj" init -q -b main
git -C "$proj" config user.email t@example.com
git -C "$proj" config user.name Test
printf 'Product doc: https://claude.ai/code/artifact/doc-1\n' > "$proj/CLAUDE.md"
git -C "$proj" add -A && git -C "$proj" commit -qm base
base=$(git -C "$proj" rev-parse --short HEAD)
printf '{"pushedCommit":"%s"}\n' "$base" > "$proj/.claude/doc-state.json"
git -C "$proj" add -A && git -C "$proj" commit -qm "chore: doc-push"
echo a > "$proj/a" && git -C "$proj" add -A && git -C "$proj" commit -qm "feat: a"
echo b > "$proj/b" && git -C "$proj" add -A && git -C "$proj" commit -qm "fix: b"

plain="$tmp/plain"
mkdir -p "$plain"
printf '# no product doc\n' > "$plain/CLAUDE.md"

run() { # script, project dir, json input
  printf '%s' "$3" | CLAUDE_PROJECT_DIR="$2" CLAUDE_PLUGIN_ROOT="$root" "$root/scripts/$1"
}

# --- mark-archive.sh
mkdir -p "$proj/openspec/changes/archive/2026-01-02-add-x" "$plain/openspec/changes/archive/2026-01-02-add-x"
mkdir -p "$proj/.claude/worktrees/add-w/openspec/changes/archive/2026-01-02-add-w"
marks() { # command, project: 0 when it leaves the marker
  local rc
  rm -f "$2/.claude/.doc-push-pending"
  run mark-archive.sh "$2" "$(jq -n --arg c "$1" '{tool_input:{command:$c}}')"
  [ -f "$2/.claude/.doc-push-pending" ]
  rc=$?
  rm -f "$2/.claude/.doc-push-pending"
  return $rc
}
check "archive leaves the marker" 'marks "openspec archive add-x --yes" "$proj"'
check "archive in a chain" 'marks "cd x && openspec validate add-x && npx -y openspec archive add-x --yes 2>&1 | tail -4" "$proj"'
check "archive after a here-document" 'marks "git commit -F - <<'"'EOF'"'
add-x: done
EOF
openspec archive add-x --yes" "$proj"'
check "archive in a check slot" 'marks "ship-lock.sh run --shared -- bash -c '"'openspec archive add-x --yes'"'" "$proj"'
check "archive in the change worktree" 'marks "openspec archive add-w --yes" "$proj"'
check "archive of a variable" 'marks "for id in a b; do openspec archive \$id --yes; done" "$proj"'
check "a failed archive leaves no marker" '! marks "openspec archive add-nothing --yes" "$proj"'
check "the words in a commit message" '! marks "git commit -m \"after openspec archive add-x\"" "$proj"'
check "the words in a here-document" '! marks "cat <<'"'EOF'"'
openspec archive add-x
EOF" "$proj"'
check "the words in a search" '! marks "grep -rn '"'openspec archive'"' skills" "$proj"'
check "other commands leave no marker" '! marks "make ci" "$proj"'
check "no marker without a product doc" '! marks "openspec archive add-x --yes" "$plain"'
rm -rf "$proj/openspec/changes" "$proj/.claude/worktrees" "$plain/openspec"

# --- ship-clean.sh
clean="$tmp/clean"
mkdir -p "$clean/openspec/changes/archive/2026-01-02-add-done" "$clean/openspec/changes/archive/2026-01-03-re-add-done" \
  "$clean/openspec/changes/add-open" "$clean/openspec/changes/archive/2026-01-02-add-wt" \
  "$clean/openspec/changes/archive/2026-01-02-add-run" "$clean/openspec/changes/archive/2026-01-02-add-link" \
  "$clean/openspec/changes/archive/2026-01-02-add-late"
for d in "$clean"/openspec/changes/archive/* "$clean/openspec/changes/add-open"; do echo x > "$d/proposal.md"; done
git -C "$clean" init -q -b main
git -C "$clean" config user.email t@example.com
git -C "$clean" config user.name Test
git -C "$clean" add -A && git -C "$clean" commit -qm base
for id in add-done add-open add-wt add-run add-late done; do mkdir -p "$clean/.claude/ship/$id" && echo x > "$clean/.claude/ship/$id/brief.md"; done
mkdir -p "$clean/.claude/worktrees/add-wt" "$clean/openspec/changes/archive/2026-01-04-done" "$tmp/outside"
echo keep > "$tmp/outside/file"
ln -s "$tmp/outside" "$clean/.claude/ship/add-link"
echo '{"status":"running"}' > "$clean/.claude/ship/add-run/report.json"
sweep() { (cd "$clean" && "$root/scripts/ship-clean.sh" "$@"); }
check "an open change keeps its pack" '! sweep add-open >/dev/null && [ -d "$clean/.claude/ship/add-open" ]'
check "a change with a worktree keeps its pack" '! sweep add-wt >/dev/null && [ -d "$clean/.claude/ship/add-wt" ]'
check "a running worker keeps its pack" '! sweep add-run >/dev/null && [ -d "$clean/.claude/ship/add-run" ]'
check "an archive that is not committed keeps the pack" '! sweep done >/dev/null && [ -d "$clean/.claude/ship/done" ]'
check "a link is never followed" '! sweep add-link >/dev/null && [ -f "$tmp/outside/file" ] && [ -L "$clean/.claude/ship/add-link" ]'
check "a path is not a change-id" '! sweep ../worktrees >/dev/null && ! sweep "add-done/../add-open" >/dev/null && ! sweep "" >/dev/null && [ -d "$clean/.claude/ship/add-open" ]'
check "no argument is a usage error" '! sweep 2>/dev/null'
out=$(sweep --list)
check "--list removes nothing" 'printf "%s" "$out" | grep -q "would remove: .claude/ship/add-done" && [ -d "$clean/.claude/ship/add-done" ]'
check "an archived change loses its pack" 'sweep add-done >/dev/null && [ ! -e "$clean/.claude/ship/add-done" ]'
check "--all takes only the archived ones" 'sweep --all >/dev/null && [ ! -e "$clean/.claude/ship/add-late" ] && [ -d "$clean/.claude/ship/add-open" ] && [ -d "$clean/.claude/ship/add-wt" ]'

# --- stop-doc-push.sh
touch "$proj/.claude/.doc-push-pending"
out=$(run stop-doc-push.sh "$proj" '{"stop_hook_active":false}')
check "stop blocks once with the marker" '[ "$(printf "%s" "$out" | jq -r .decision)" = "block" ]'
out=$(run stop-doc-push.sh "$proj" '{"stop_hook_active":true}')
check "stop never blocks twice" '[ -z "$out" ]'
rm -f "$proj/.claude/.doc-push-pending"
out=$(run stop-doc-push.sh "$proj" '{"stop_hook_active":false}')
check "stop is silent without the marker" '[ -z "$out" ]'

# --- session-start.sh
out=$(run session-start.sh "$proj" '{}')
check "doc url in context" 'printf "%s" "$out" | grep -q "artifact/doc-1"'
check "two unsynced commits (doc-state-only commit ignored)" 'printf "%s" "$out" | grep -q "commits: 2\."'
check "plugin scripts path" 'printf "%s" "$out" | grep -q "Plugin scripts: $root/scripts"'
check "schema 1 asks for migration" 'printf "%s" "$out" | grep -q "doc-migrate"'
check "no decisions line without a mirror" '! printf "%s" "$out" | grep -q "rozhodnut"'

printf '{"pushedCommit":"%s","schema":2}\n' "$base" > "$proj/.claude/doc-state.json"
mkdir -p "$proj/.git/groovio"
printf '{"inbox":[{"type":"rozhodnutie","state":"nové"},{"type":"rozhodnutie","state":"nové"},{"type":"rozhodnutie","state":"hotové"},{"type":"zmena","state":"nové"}]}\n' > "$proj/.git/groovio/tracker.json"
check "the mirror is never seen by git status" '! git -C "$proj" status --porcelain --untracked-files=all | grep -q tracker'
printf 'ship:\n  claude_md_budget: 10\n' > "$proj/openspec/config.yaml"
out=$(run session-start.sh "$proj" '{}')
check "two decisions waiting" 'printf "%s" "$out" | grep -q "Decisions waiting on the user: 2"'
check "schema 2 asks nothing" '! printf "%s" "$out" | grep -q "doc-migrate"'
check "CLAUDE.md over budget" 'printf "%s" "$out" | grep -q "the budget is 10 B"'
printf 'ship:\n  claude_md_budget: 100000\n' > "$proj/openspec/config.yaml"
out=$(run session-start.sh "$proj" '{}')
check "CLAUDE.md within budget is silent" '! printf "%s" "$out" | grep -q "budget"'

out=$(run session-start.sh "$plain" '{}')
check "silent without a product doc" '[ -z "$out" ]'

# --- route.py finds the mirror in the git common dir, from the repo and from a worktree
out=$(python3 -I "$root/scripts/route.py" --repo "$proj")
check "router reads the mirror from .git/groovio" 'printf "%s" "$out" | grep -q "Pripravené (0)"'

# --- ship-lock.sh
lock="$root/scripts/ship-lock.sh"
(cd "$proj" && "$lock" run -- sleep 2) &
held "$proj/.git/groovio-ship.lock"
(cd "$proj" && "$lock" run --timeout 0 -- true) 2>/dev/null
check "busy lock times out with 75" '[ $? -eq 75 ]'
wait
(cd "$proj" && "$lock" run -- sh -c "exit 7")
check "command exit code passes through" '[ $? -eq 7 ]'
check "lock released" '[ "$(cd "$proj" && "$lock" status)" = "free" ]'
mkdir "$proj/.git/groovio-ship.lock" && printf 'pid=999999\ncmd=dead\n' > "$proj/.git/groovio-ship.lock/owner"
(cd "$proj" && "$lock" run --timeout 5 -- true)
check "stale lock of a dead process is taken over" '[ $? -eq 0 ]'
git -C "$proj" worktree add -q -b wt "$tmp/wt" 2>/dev/null
(cd "$proj" && "$lock" run -- sleep 2) &
held "$proj/.git/groovio-ship.lock"
(cd "$tmp/wt" && "$lock" run --timeout 0 -- true) 2>/dev/null
check "a worktree shares the lock" '[ $? -eq 75 ]'
wait
# slots: shared commands up to N at once, exclusive waits for all, a queued
# exclusive keeps new shared commands out, dead holders are taken over.
(cd "$proj" && "$lock" run --shared --slots 2 -- sleep 2) &
(cd "$proj" && "$lock" run --shared --slots 2 -- sleep 2) &
held "$proj/.git/groovio-ship.slot.0" "$proj/.git/groovio-ship.slot.1"
(cd "$tmp/wt" && "$lock" run --shared --slots 2 --timeout 0 -- true) 2>/dev/null
check "a third shared command waits for one of two slots" '[ $? -eq 75 ]'
(cd "$proj" && "$lock" run --slots 2 --timeout 0 -- true) 2>/dev/null
check "an exclusive command waits for the shared ones" '[ $? -eq 75 ]'
wait
(cd "$proj" && "$lock" run --shared --slots 2 -- true) && (cd "$proj" && "$lock" run --shared --slots 2 -- true)
check "free slots run at once" '[ $? -eq 0 ]'
(cd "$proj" && "$lock" run --slots 2 -- sleep 2) &
held "$proj/.git/groovio-ship.lock"
(cd "$proj" && "$lock" run --shared --slots 2 --timeout 0 -- true) 2>/dev/null
check "a shared command waits while an exclusive one runs" '[ $? -eq 75 ]'
wait
mkdir "$proj/.git/groovio-ship.slot.0" && printf 'pid=999999\ncmd=dead\n' > "$proj/.git/groovio-ship.slot.0/owner"
(cd "$proj" && "$lock" run --shared --slots 1 --timeout 5 -- true) 2>/dev/null
check "a slot of a dead process is taken over" '[ $? -eq 0 ]'
out=$(cd "$proj" && "$lock" run --shared --slots 2 -- sh -c 'echo "$SHIP_SLOT $SHIP_CPUS"')
check "the command gets SHIP_SLOT and SHIP_CPUS" 'printf "%s" "$out" | grep -qE "^0 [0-9]+$"'
(cd "$proj" && "$lock" run --shared --slots 1 --timeout 2 -- "$lock" run --shared --slots 1 --timeout 0 -- true) 2>/dev/null
check "a nested slot request runs directly, no deadlock" '[ $? -eq 0 ]'
check "slots released" '[ "$(cd "$proj" && "$lock" status)" = "free" ]'
(cd "$proj" && exec "$lock" run --shared --slots 1 -- sh -c "echo \$\$ > $tmp/child; exec sleep 20") &
lpid=$!
held "$proj/.git/groovio-ship.slot.0"; sleep 0.3
kill -TERM $lpid; wait $lpid 2>/dev/null
check "a stopped lock stops its command before it frees the slot" '! kill -0 "$(cat "$tmp/child")" 2>/dev/null && [ "$(cd "$proj" && "$lock" status)" = "free" ]'
printf 'ship:\n  slots: 2\n' > "$proj/openspec/config.yaml"
(cd "$proj" && "$lock" run --shared -- sleep 2) &
held "$proj/.git/groovio-ship.slot.0"
(cd "$proj" && "$lock" run --shared --timeout 0 -- true) 2>/dev/null
check "slots: in openspec/config.yaml sets N" '[ $? -eq 0 ]'
wait
rm -f "$proj/openspec/config.yaml"

out=$(python3 -I "$root/scripts/route.py" --repo "$tmp/wt")
check "a worktree sees the same mirror" 'printf "%s" "$out" | grep -q "Pripravené (0)"'

# --- session-start.sh: budget headroom and left-over wave workers
printf 'ship:\n  claude_md_budget: %s\n' $(( $(wc -c < "$proj/CLAUDE.md") + 100 )) > "$proj/openspec/config.yaml"
out=$(run session-start.sh "$proj" '{}')
check "CLAUDE.md close to its budget warns early" 'printf "%s" "$out" | grep -q "less than 1.5 kB left"'
mkdir -p "$proj/.claude/ship/add-a" "$proj/.claude/ship/add-b"
printf '{"change":"add-a","status":"running","tasks":{"done":3,"total":9},"startedAt":"t0"}\n' > "$proj/.claude/ship/add-a/report.json"
printf '{"change":"add-b","status":"ready"}\n' > "$proj/.claude/ship/add-b/report.json"
out=$(run session-start.sh "$proj" '{}')
check "a running worker is listed, with the ListAgents hint" 'printf "%s" "$out" | grep -q "Wave worker in progress: add-a (running, tasks 3/9, since t0). If its agent is not alive (ListAgents"'
check "a ready worker is not" '! printf "%s" "$out" | grep -q "add-b"'
printf '{"change":"add-b","status":"proposed","tasks":{"done":0,"total":7},"startedAt":"t1"}\n' > "$proj/.claude/ship/add-b/report.json"
out=$(run session-start.sh "$proj" '{}')
check "a proposed worker is listed with the apply hint, never wait" 'printf "%s" "$out" | grep -q "Wave worker in progress: add-b (proposed, tasks 0/7, since t1). The proposal is done: /ship-wave starts a new worker with resume: apply; do not wait"'
check "the running worker still gets the ListAgents hint" 'printf "%s" "$out" | grep -q "add-a (running.*ListAgents"'
rm -rf "$proj/.claude/ship"
printf "ship:\n  heavy: 'make ci'\n" > "$proj/openspec/config.yaml"
out=$(run session-start.sh "$proj" '{}')
check "ship.heavy is announced with the wrapped form" 'printf "%s" "$out" | grep -q "ship-lock.sh\" run --shared -- bash -c"'
rm -f "$proj/openspec/config.yaml"

# --- ship-check.sh
sc="$root/scripts/ship-check.sh"
L="$tmp/logs"
out=$(cd "$proj" && "$sc" --logs "$L" "a=true" "b!=true")
check "two green steps pass" '[ $? -eq 0 ] && printf "%s" "$out" | grep -q "^b: pass" && printf "%s" "$out" | grep -q "^verdict: pass$"'
rm -f "$tmp/once"
out=$(cd "$proj" && "$sc" --logs "$L" "ci=[ -f $tmp/once ] || { touch $tmp/once; exit 1; }")
check "red then green is flaky and passes" '[ $? -eq 0 ] && printf "%s" "$out" | grep -q "^ci: flaky" && printf "%s" "$out" | grep -q "verdict: pass (flaky: ci)"'
out=$(cd "$proj" && "$sc" --logs "$L" "ci=echo boom; exit 1" "never=touch $tmp/never")
check "red twice is red and stops" '[ $? -eq 1 ] && printf "%s" "$out" | grep -q "^ci: red" && printf "%s" "$out" | grep -q "    boom" && [ ! -f "$tmp/never" ]'
rm -f "$tmp/count"
out=$(cd "$proj" && "$sc" --logs "$L" --env-error "Timed out while enabling" "flows!=echo x >> $tmp/count; echo Timed out while enabling automation; exit 65")
check "env error is not retried" '[ $? -eq 3 ] && printf "%s" "$out" | grep -q "^flows: env" && [ "$(wc -l < "$tmp/count")" -eq 1 ]'
out=$(cd "$proj" && "$sc" --logs "$L" --no-retry "ci=exit 1")
check "--no-retry runs once" '[ $? -eq 1 ]'
(cd "$proj" && "$lock" run -- sleep 3) &
held "$proj/.git/groovio-ship.lock"
out=$(cd "$proj" && "$sc" --logs "$L" --timeout 0 "x!=true")
check "exclusive step reports a busy lock" '[ $? -eq 75 ] && printf "%s" "$out" | grep -q "verdict: lock"'
out=$(cd "$proj" && "$sc" --logs "$L" --timeout 0 "plain=true")
check "a plain step waits for an exclusive one too" '[ $? -eq 75 ] && printf "%s" "$out" | grep -q "^plain: no slot"'
wait
(cd "$proj" && "$lock" run --shared -- sleep 3) &
held "$proj/.git/groovio-ship.slot.0"
out=$(cd "$proj" && "$sc" --logs "$L" "q=true")
check "slot wait is printed apart from the run time" '[ $? -eq 0 ] && printf "%s" "$out" | grep -qE "^q: pass 0m0[0-1]s \(waited 0m0[2-4]s for a slot\)$"'
wait
out=$(cd "$proj" && "$sc" --logs "$L" --timeout 0 "r=(env -u SHIP_SLOT -u SHIP_CPUS \"$lock\" run --timeout 20 -- sleep 2 >/dev/null 2>&1 &); sleep 1; exit 1")
check "a retry that gets no slot is a lock, not red" '[ $? -eq 75 ] && printf "%s" "$out" | grep -q "^r: red, and no slot" && printf "%s" "$out" | grep -q "^verdict: lock$"'
sleep 3
rm -f "$tmp/count"
out=$(cd "$proj" && "$sc" --logs "$L" --retry "ui=echo retry >> $tmp/count" "ui=echo full >> $tmp/count; exit 1")
check "--retry runs its own command the second time" '[ $? -eq 0 ] && printf "%s" "$out" | grep -q "^ui: flaky" && [ "$(tr "\n" " " < "$tmp/count")" = "full retry " ]'
mkdir -p "$proj/UITests"
echo x > "$proj/UITests/LoginFlowTests.swift"; echo y > "$proj/UITests/Helpers.swift"; echo z > "$proj/other.txt"
git -C "$proj" add -A && git -C "$proj" commit -qm flows
out=$(cd "$proj" && "$sc" scope HEAD~1 'UITests/*FlowTests.swift')
check "scope lists changed matching names" '[ "$out" = "LoginFlowTests" ]'
out=$(cd "$proj" && "$sc" scope HEAD 'UITests/*FlowTests.swift')
check "scope is empty when nothing matches" '[ -z "$out" ]'

# --- ship-reap.sh
rp="$root/scripts/ship-reap.sh"
mkdir -p "$tmp/wt-reap"
(cd "$tmp/wt-reap" && exec sleep 30) &
spid=$!
sleep 0.5
out=$("$rp" "$tmp/wt-reap")
check "reap lists a process working in the dir" 'printf "%s" "$out" | grep -q "^$spid "'
"$rp" --kill "$tmp/wt-reap" >/dev/null
sleep 0.3
check "reap --kill stops it" '! kill -0 $spid 2>/dev/null'
wait $spid 2>/dev/null
out=$("$rp" "$tmp/wt-reap")
check "reap is silent when nothing is left" '[ -z "$out" ]'

# --- wave-preflight.sh
wp="$root/scripts/wave-preflight.sh"
out=$(cd "$proj" && HOME="$tmp" "$wp" main)
check "preflight names gitignore and permissions" '[ $? -eq 1 ] && printf "%s" "$out" | grep -q "gitignore: add .claude/worktrees/" && printf "%s" "$out" | grep -q "Bash(git -C \* rebase \*)"'
printf '.claude/worktrees/\n.claude/ship/\n.claude/settings.local.json\n' > "$proj/.gitignore"
git -C "$proj" add .gitignore && git -C "$proj" commit -qm ignore
printf '%s' "$out" | sed -n '/^  {/,$p' | sed 's/^  //' > "$proj/.claude/settings.local.json"
out=$(cd "$proj" && HOME="$tmp" "$wp" main)
check "preflight passes with the suggested rules" '[ $? -eq 0 ]'
printf '{"permissions":{"allow":["Bash(git:*)","Bash(openspec archive:*)"]}}\n' > "$proj/.claude/settings.local.json"
out=$(cd "$proj" && HOME="$tmp" "$wp" main)
check "broader and legacy rules count" '[ $? -eq 0 ]'
mkdir -p "$proj/.claude/ship/add-a"
printf '{"change":"add-a","status":"gate","agentId":"ag1"}\n' > "$proj/.claude/ship/add-a/report.json"
out=$(cd "$proj" && HOME="$tmp" "$wp" main)
check "a left-over worker is listed but not a problem" '[ $? -eq 0 ] && printf "%s" "$out" | grep -q "worker: add-a gate"'
printf '{"change":"add-a","status":"proposed","agentId":"ag1"}\n' > "$proj/.claude/ship/add-a/report.json"
out=$(cd "$proj" && HOME="$tmp" "$wp" main)
check "a proposed worker is listed too" '[ $? -eq 0 ] && printf "%s" "$out" | grep -q "worker: add-a proposed"'
out=$(cd "$proj" && HOME="$tmp" "$wp" release)
check "wrong branch is a problem" '[ $? -eq 1 ] && printf "%s" "$out" | grep -q "not release"'

rm -rf "$tmp"
echo "hooks: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
