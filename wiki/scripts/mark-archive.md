# mark-archive.sh

> After a Bash command with `openspec archive`, leaves a marker file so the Stop hook runs a silent `/doc-push`.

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

- The command text must contain `openspec archive`. Nothing else is looked at: not the exit code, not whether the archive happened.
- The project is `$CLAUDE_PROJECT_DIR`, else the input's `cwd`, else the current directory. Its `CLAUDE.md` must have a line starting with `Product doc:`; otherwise nothing happens.
- Then it creates `.claude/` if needed and touches `.claude/.doc-push-pending`. `init` adds that file to `.gitignore`.

## Output

None. The marker file is the result.

## Related

- [`stop-doc-push.sh`](stop-doc-push.md): turns the marker into a silent `/doc-push`.
- [`doc-push`](../skills/doc-push.md): what that push writes, and that it deletes the marker.
- [Hooks](../hooks.md) and [Files the plugin keeps](../files.md).
