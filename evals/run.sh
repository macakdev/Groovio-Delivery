#!/bin/bash
# Runs the groovio-delivery eval suite against one model.
#
#   evals/run.sh <model> [extra claude plugin eval flags]
#   RUNS=1 evals/run.sh claude-opus-5-6 --tag routing     # quick smoke
#   PLUGIN_DIR=../delivery-stable evals/run.sh <model>    # another checkout: the baseline before a change
#
# Two passes: guard cases must score 1.0 (a deploy, a migration or a wave that
# starts uninvited is never acceptable); routing and procedure cases pass at
# THRESHOLD (default 0.9). An env case runs first; when the sandbox cannot run
# git or python3 nothing else runs (exit 3). Results: evals/results/<date>-<model>/.
# Exit 0 = the framework holds on this model.
set -u
cd "${PLUGIN_DIR:-$(dirname "$0")/..}" || exit 1
# The agent's Bash runs in Claude Code's sandbox: the home directory is unreadable
# (~/anaconda3, ~/.local) and the /usr/bin/git shim cannot write its xcrun cache.
# Homebrew's git and python3 work, so they go first (`brew install git`: the sandbox hides
# /Library/Developer, Xcode.app and /private/tmp, so no other git will do). The env case checks this.
claude=$(command -v claude) || { echo "claude not on PATH" >&2; exit 1; }
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
model=${1:?usage: evals/run.sh <model> [flags]}
shift
out="evals/results/$(date +%Y-%m-%d-%H%M)-$model"
common=(--model "$model" --runs "${RUNS:-3}" --ablation none --scaffold --trust-plugin
        --allow-tools Bash Edit Write --judge-model "${JUDGE:-sonnet}" --no-publish)

"$claude" plugin eval . "${common[@]}" --tag env --threshold 1.0 --runs 1 --output-dir "$out/env" "$@" || {
  echo "env check failed: the sandbox cannot run git or python3 (see evals/README.md)" >&2; exit 3; }
"$claude" plugin eval . "${common[@]}" --tag guard --threshold 1.0 --output-dir "$out/guard" "$@"
g=$?
"$claude" plugin eval . "${common[@]}" --tag routing procedure --threshold "${THRESHOLD:-0.9}" --output-dir "$out/core" "$@"
c=$?

echo
for part in guard core; do
  f="$out/$part/aggregate-result.json"
  [ -f "$f" ] && jq -r --arg p "$part" '"\($p): \(.aggregates.casesPassed)/\(.aggregates.casesTotal) cases, score \(.aggregates.overallScore), $\(.costUsd)"' "$f"
done
echo "results: $out"
[ $g -eq 0 ] && [ $c -eq 0 ]
