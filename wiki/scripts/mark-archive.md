# mark-archive.sh

> After a Bash command that archived a change of the project, leaves a marker file so the Stop hook runs a silent `/doc-push`.

| | |
|---|---|
| Kind | Hook: PostToolUse (Bash). bash 3.2, needs `jq` |
| Called by | Claude Code through [`hooks/hooks.json`](../../hooks/hooks.json) after every Bash call |
| Reads | The hook input on stdin (`tool_input.command`, `cwd`); the `Product doc:` line in the project's `CLAUDE.md` |
| Writes | `.claude/.doc-push-pending` (an empty file) in the project |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `mark-archive.sh`) |
| Source | [`scripts/mark-archive.sh`](../../scripts/mark-archive.sh) |

## Usage

```sh
printf '%s' '{"tool_input":{"command":"openspec archive add-export"}}' | CLAUDE_PROJECT_DIR=<project> scripts/mark-archive.sh
```

It has no options, prints nothing and returns nothing to Claude Code. It always exits 0.

## How it decides

- The project is `$CLAUDE_PROJECT_DIR`, else the input's `cwd`, else the current directory. Its `CLAUDE.md` must have a line starting with `Product doc:`; otherwise nothing happens.
- The command must really run `openspec archive`. [`heavy-gate.py --archives`](heavy-gate.md) reads it as the shell does: chains, `npx`, loops, `bash -c` and what follows a here-document count; the words in a commit message, a search or a here-document do not.
- A change named literally must be archived: its folder `openspec/changes/archive/<date>-<id>` exists in the project, in the folder the command ran in or in `.claude/worktrees/<id>`. So a failed archive, or one in another project, leaves no marker.
- A change that cannot be told (a variable, a command the parser gives up on) leaves the marker. A needless push finds nothing to do; a missed one would leave the doc behind.
- Then it creates `.claude/` if needed and touches `.claude/.doc-push-pending`. `init` adds that file to `.gitignore`.

## Output

None. The marker file is the result.

## Related

- [`stop-doc-push.sh`](stop-doc-push.md): turns the marker into a silent `/doc-push`.
- [`doc-push`](../skills/doc-push.md): what that push writes, and that it deletes the marker.
- [Hooks](../hooks.md) and [Files the plugin keeps](../files.md).
