# stop-doc-push.sh

> While a doc push is pending, keeps Claude going once more when it wants to stop, to run a silent `/doc-push`.

| | |
|---|---|
| Kind | Hook: Stop. bash 3.2, needs `jq` |
| Called by | Claude Code through [`hooks/hooks.json`](../../hooks/hooks.json) whenever Claude is about to stop |
| Reads | The hook input on stdin (`stop_hook_active`, `cwd`); whether `.claude/.doc-push-pending` exists |
| Writes | Nothing. The model deletes the marker after the push |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `stop-doc-push.sh`) |
| Source | [`scripts/stop-doc-push.sh`](../../scripts/stop-doc-push.sh) |

## Usage

```sh
printf '%s' '{"stop_hook_active":false}' | CLAUDE_PROJECT_DIR=<project> scripts/stop-doc-push.sh
```

It has no options and always exits 0. What it returns to Claude Code:

- **Let Claude stop** (prints nothing): there is no `.claude/.doc-push-pending`, or `stop_hook_active` is true.
- **Block the stop** (prints JSON): `decision` is `block`, and the `reason` tells Claude to run a silent `/doc-push` and delete the marker.

## How it decides

- The project is `$CLAUDE_PROJECT_DIR`, else the input's `cwd`, else the current directory.
- `stop_hook_active` is true when Claude already continues because of a Stop hook. The script then lets it stop, so it blocks at most once in a row and can never loop.
- It does not check `Product doc:` itself: [`mark-archive.sh`](mark-archive.md) writes the marker only in a project that has one.
- When the marker is not deleted, the next stop with `stop_hook_active` false blocks again.

## Output

```json
{"decision":"block","reason":"Run a silent /doc-push (doc-sync, automatic mode), then delete .claude/.doc-push-pending."}
```

## Related

- [`mark-archive.sh`](mark-archive.md): writes the marker after `openspec archive`.
- [`doc-push`](../skills/doc-push.md) and [`doc-sync`](../skills/doc-sync.md) (automatic mode).
- [Hooks](../hooks.md).
