#!/bin/bash
# Stop (doc-sync, automatic mode): while .claude/.doc-push-pending exists,
# keep Claude going once to run a silent /doc-push. stop_hook_active is true
# when Claude already continues because of a Stop hook, so it blocks once.
input=$(cat)
dir=${CLAUDE_PROJECT_DIR:-$(printf '%s' "$input" | jq -r '.cwd // empty')}
dir=${dir:-$PWD}

[ -f "$dir/.claude/.doc-push-pending" ] || exit 0
[ "$(printf '%s' "$input" | jq -r '.stop_hook_active // false')" = "false" ] || exit 0

jq -cn '{decision: "block", reason: "Run a silent /doc-push (doc-sync, automatic mode), then delete .claude/.doc-push-pending."}'
