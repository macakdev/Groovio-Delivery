# ship-reap.sh

> The reaper: lists, and with `--kill` stops, the processes a dead worker left in a worktree (test runners, browsers, preview servers, shells).

| | |
|---|---|
| Kind | bash 3.2 |
| Called by | The [`ship`](../skills/ship.md) integrator (left-over workers and processes before a wave, cleanup after each change); [`ship-wave`](../skills/ship-wave.md) names it; [`wave-preflight.sh`](wave-preflight.md) (list only, on `.claude/worktrees`) |
| Reads | The process table: `lsof -d cwd` (working directories) and `ps` (command lines) |
| Writes | Nothing. With `--kill` it sends signals |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `ship-reap.sh`) |
| Source | [`scripts/ship-reap.sh`](../../scripts/ship-reap.sh) |

## Usage

```sh
scripts/ship-reap.sh [--kill] DIR...
```

| Option | Meaning |
|---|---|
| `DIR…` | The folders to look in, usually `.claude/worktrees/<id>` or `.claude/worktrees`. A folder that does not exist is skipped. |
| `--kill` | Stop what was found: TERM, wait up to 5 seconds, then KILL what is left. Must come first. |

Who runs it: only the integrator, and only on worktrees of its own wave, or on `.claude/worktrees` when no worker of any session is alive. A worker never stops a process it did not start.

## How it decides

- A process is a candidate when its working directory is inside one of the folders, or when its command line names one of them (a server started from the worktree's `node_modules`, for example). Paths are compared after resolving symlinks.
- The script itself and all its ancestors are never candidates.
- Processes are found by working directory and command line, not by process group: Claude Code's sandbox refuses `setpgid`.

## Output

One line per process found, `pid command` (the command cut at 140 characters):

```
51234 node <project>/.claude/worktrees/add-export/node_modules/.bin/vite preview --port 4401
51240 /bin/zsh -c npm run smoke
```

Nothing is printed when nothing is found. With `--kill`, a process that survives KILL is named on stderr: `ship-reap: still running: 51234`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Nothing found, or only listed (no `--kill`), or everything stopped. |
| 1 | Something survived `--kill`. |
| 64 | Usage: no folder given. |

## Related

- [`wave-preflight.sh`](wave-preflight.md): prints these lines as `process:` before a wave.
- [`ship-lock.sh`](ship-lock.md): a left-over process holds no slot, but it still takes a slot's worth of CPU and its ports.
- [Built for a shared machine](../shared-machine.md) and [Troubleshooting](../troubleshooting.md).
