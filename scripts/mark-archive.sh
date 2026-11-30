#!/bin/bash
# PostToolUse on Bash (doc-sync, automatic mode): a command with
# "openspec archive" leaves .claude/.doc-push-pending, which the Stop hook
# turns into a silent /doc-push. Only in a project with a product doc.
input=$(cat)
case $(printf '%s' "$input" | jq -r '.tool_input.command // empty') in
  *"openspec archive"*) ;;
  *) exit 0 ;;
esac

dir=${CLAUDE_PROJECT_DIR:-$(printf '%s' "$input" | jq -r '.cwd // empty')}
dir=${dir:-$PWD}
grep -q '^Product doc:' "$dir/CLAUDE.md" 2>/dev/null || exit 0

mkdir -p "$dir/.claude" && touch "$dir/.claude/.doc-push-pending"
