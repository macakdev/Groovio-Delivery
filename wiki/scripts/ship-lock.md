# ship-lock.sh

> Check slots: lets at most `ship.slots` heavy commands run at once across every worktree and session of a repo, and gives an exclusive step the machine to itself.

| | |
|---|---|
| Kind | bash 3.2 |
| Called by | [`ship-check.sh`](ship-check.md) (every step); the [`ship`](../skills/ship.md) integrator, [`ship-change`](../skills/ship-change.md), [`fix`](../skills/fix.md), [`verify`](../skills/verify.md) (`ship.device` when `ship.heavy` matches it) and [`ship-worker`](../agents/ship-worker.md) for an ad-hoc heavy command; the refusal of [`heavy-gate.py`](heavy-gate.md) and the context of [`session-start.sh`](session-start.md) name it |
| Reads | `slots:` in `openspec/config.yaml` at the top of the checkout; `$SHIP_SLOTS`, `$SHIP_LOCK_TIMEOUT`, `$SHIP_SLOT`; the `owner` files of the lock directories |
| Writes | In the git common dir: `groovio-ship.lock/` (the exclusive lock) and `groovio-ship.slot.<i>/` (one per slot), each with an `owner` file (`pid`, `cmd`, `cwd`, `since`). Removed when the command ends |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `ship-lock.sh`) |
| Source | [`scripts/ship-lock.sh`](../../scripts/ship-lock.sh) |

## Usage

```sh
scripts/ship-lock.sh run [--shared] [--slots N] [--timeout SECONDS] -- COMMAND [ARGS...]
scripts/ship-lock.sh status
```

| Subcommand or option | Meaning |
|---|---|
| `run` | Wait for a slot, run the command in it, release the slot when it ends. |
| `--shared` | Take one of N slots. Without it the command is **exclusive**: it waits until no other command holds a slot. |
| `--slots N` | The number of slots. Default: `$SHIP_SLOTS`, else `slots:` in `openspec/config.yaml`, else 1. A value that is not a positive number means 1. |
| `--timeout SECONDS` | How long to wait for a slot. Default: `$SHIP_LOCK_TIMEOUT`, else 3600. |
| `--` | Ends the options. Options are also ended by the first word that is not one. |
| `status` | Who holds what: `free`, or per lock directory `held <name>:` or `stale <name>:` followed by its owner lines. |

The command gets two variables:

- `SHIP_SLOT`: the slot number, 0 to N−1 (0 for an exclusive command). A check that starts a server takes its port from it.
- `SHIP_CPUS`: the cores its slot may use. All of them for an exclusive command, cores ÷ N (at least 1) for a shared one.

## How it decides

- The lock directories live in the git common dir, so every worktree of the repo and every session sees the same slots.
- A lock is taken with `mkdir`. A directory whose owner process is dead (`kill -0` fails) is taken over. A directory without an `owner` file counts as alive for 30 seconds after it appeared (another process is still writing it), then as dead.
- **Shared:** while the exclusive lock is held or queued, it waits. Then it takes the first free slot 0…N−1. If an exclusive command queued between the check and the take, it gives the slot back and waits again.
- **Exclusive:** it takes the exclusive lock first. From then on no new shared command starts. Then it takes every slot in order, waiting for each one to drain.
- It polls every 2 seconds. On stderr it prints `ship-lock: waiting for <holder's command>` once, and `ship-lock: acquired after <S>s` when it had to wait.
- **Nesting:** a command that already runs inside a slot (`SHIP_SLOT` is set) runs directly, without a second slot. A check script started by a check script never deadlocks.
- **Signals:** INT, TERM or HUP to the script go on to the command as TERM. The slot is released only after the command has ended.
- Process groups are not used: Claude Code's sandbox refuses `setpgid`.

## Output

`status` while a worker runs its checks:

```
held slot.0:
  pid=51234
  cmd=bash -c npm run ci
  cwd=<project>/.claude/worktrees/add-export
  since=2026-11-20T09:12:03+0100
```

While waiting (stderr):

```
ship-lock: waiting for bash -c make ui-flows
ship-lock: acquired after 184s
```

## Exit codes

| Code | Meaning |
|---|---|
| the command's | The command ran; its own exit code is passed through. |
| 75 | No slot was acquired within the timeout (`ship-lock: not acquired in <S>s`). |
| 64 | Usage: unknown subcommand, or no command after `run`. |
| 2 | Not in a git repository. |
| 143 | Stopped by a signal. |

## Related

- [`ship-check.sh`](ship-check.md): runs a project's checks, each step under this lock.
- [`heavy-gate.py`](heavy-gate.md): refuses a heavy command that skips the lock.
- [`ship-reap.sh`](ship-reap.md): stops what a dead worker left running.
- [Built for a shared machine](../shared-machine.md) and [Files the plugin keeps](../files.md).
