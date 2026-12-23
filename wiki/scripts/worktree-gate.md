# worktree-gate.py

> Keeps a `ship-worker` subagent inside its own worktree and context pack: refuses its writes, `cd` and `git` anywhere else. Every other session and agent passes untouched.

| | |
|---|---|
| Kind | Hook: PreToolUse (Edit\|Write\|MultiEdit\|NotebookEdit\|Bash). Python, standard library |
| Called by | Claude Code through [`hooks/hooks.json`](../../hooks/hooks.json) before every file write and Bash call. The boundaries it enforces are written in [`ship-worker`](../agents/ship-worker.md) |
| Reads | The hook input on stdin (`agent_type`, `agent_id`, `transcript_path`, `tool_name`, `tool_input`); the worker's description beside the transcript, `.claude/ship/*/report.json`; `Product doc:` in the project's `CLAUDE.md`; `$CLAUDE_PROJECT_DIR` (else the input's `cwd`); the shell parser of [`heavy-gate.py`](heavy-gate.md) |
| Writes | Nothing. Prints a deny decision on stdout when it refuses |
| Tests | [`tests/test_heavy_gate.py`](../../tests/test_heavy_gate.py) (the `worktree_gate` cases) |
| Source | [`scripts/worktree-gate.py`](../../scripts/worktree-gate.py) |

## Usage

Claude Code runs it with the tool call on stdin:

```sh
printf '%s' '{"agent_type":"groovio-delivery:ship-worker","tool_name":"Bash","tool_input":{"command":"git status"}}' | CLAUDE_PROJECT_DIR=<project> python3 -I scripts/worktree-gate.py
```

It has no options. What it returns to Claude Code:

- **Allow** (prints nothing, exit 0): the caller is not a ship-worker, or the call stays inside the allowed places, or the path cannot be resolved.
- **Refuse** (exit 0 with JSON on stdout): a `PreToolUse` decision `deny` whose reason says where a worker may work.

## How it decides

- It acts only when the input's `agent_type` ends in `ship-worker`. The integrator, the reviewer, other agents and other sessions are never touched. When `agent_type` is missing, everything passes.
- The allowed places are the worker's own `<project>/.claude/worktrees/<id>/` and `<project>/.claude/ship/<id>/` (its worktree and context pack), compared after resolving symlinks. Which change a worker builds is known from the hook input's `agent_id`: the description it was spawned with (`ship <id>`), kept by Claude Code beside the session's transcript, else the `agentId` in a pack's `report.json`. When neither says it, every worktree and pack is allowed.
- **Edit, Write, MultiEdit, NotebookEdit:** an absolute path outside the allowed places is refused (the main checkout, `/tmp`, anywhere). Inside a worktree, two paths are refused too, because only the integrator writes them: the worktree's top-level `CLAUDE.md`, and the Markdown doc folder named by `Product doc:` in the project's `CLAUDE.md`. A relative path passes.
- **Bash**, per simple command (split as in [`heavy-gate.py`](heavy-gate.md), looking into `bash -c`, `sh -c` and `zsh -c`):
  - `cd <absolute path>` outside the allowed places is refused. A relative `cd` or one with `$` passes and counts as "in place".
  - `git -C <absolute path>` outside the allowed places is refused.
  - `git` without `-C` is refused unless an allowed `cd` came before it in the same call: on its own it would run in the main checkout.
  - `git push`, `git merge`, `git rebase` and `openspec archive` are refused anywhere: they are the integrator's steps.
  - `> file` and `>> file` with an absolute path in the main checkout, or in another change's worktree or pack, are refused. A path outside the project (a log in a temporary folder) passes.
  - Everything else passes, a plugin script without `cd` included.
- It is a guard against slips, not a sandbox: a file written by a program (`tee`, `cp`, a script) or through a variable is not seen. The [`ship-worker`](../agents/ship-worker.md) prompt forbids those.

## Output

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
 "permissionDecisionReason": "A wave worker works only in its worktree and pack (git status is outside). Files: an absolute path under .claude/worktrees/<id>/ or .claude/ship/<id>/. Shell: `cd <worktree> && …`; git always as `git -C <worktree> …`. If the task really needs something outside, that is a gate for the integrator, not a workaround."}}
```

For a refused `CLAUDE.md` or doc file inside the worktree, the part in brackets reads `<path> (only the integrator writes CLAUDE.md and the product doc) is outside`.

## Related

- [`ship-worker`](../agents/ship-worker.md): the boundaries in full.
- [`ship`](../skills/ship.md): how the integrator sets up worktrees and packs.
- [Hooks](../hooks.md) and [Built for a shared machine](../shared-machine.md).
