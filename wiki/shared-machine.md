# A shared machine

> Parallel agents are only useful while your computer keeps up. Heavy commands queue for a small number of check slots shared by every worktree and session of the repo; a hook refuses the ones that skip the queue; workers stay in their own worktrees; leftovers of a dead worker are stopped.

The rule came from a measured failure: eight parallel workers without coordination pushed the load to 185 on a 14-core machine, and a 5-minute smoke suite took 35 minutes.

## Check slots

[`ship-lock.sh`](scripts/ship-lock.md) keeps `ship.slots` slots (default 1) in the git common dir, so the main checkout, every worktree and every session of the repo share them.

- **Shared** (`--shared`): the command takes one of the slots.
- **Exclusive** (the default): the command waits until no slot is held, and no shared command starts meanwhile. For steps that need the machine to themselves: UI flows that take the keyboard, timing suites, benchmarks.
- Each command gets `SHIP_SLOT` (0 … N-1, for its port) and `SHIP_CPUS` (all cores when exclusive, cores ÷ N when shared).
- A command already inside a slot runs directly, so nesting never deadlocks.
- No slot within the timeout → exit 75.

`ship-lock.sh status` shows who holds what.

[`ship-check.sh`](scripts/ship-check.md) runs every check step of a lane inside a slot and sorts the result: `pass`; `flaky` (failed, passed on the rerun); `red`; `env` (the machine was not ready, by `ship.env_error`).

Which steps are exclusive is configuration: `ship.ci_exclusive: true` for a `ship.ci` with timing suites, `exclusive: true` on a `ship.hooks` entry, `focus: true` on one that takes the keyboard, mouse or screen (you are asked once: now, later or skip). See [Configuration](configuration.md).

## The heavy-command gate

[`heavy-gate.py`](scripts/heavy-gate.md) is a PreToolUse hook on Bash. With `ship.heavy` set (a regular expression for the commands that load the machine), a matching command that is not run through `ship-lock.sh` or `ship-check.sh` is refused, and the refusal names the wrapped form that works. So ad-hoc runs by you, `/fix` or any other session queue too.

```yaml
heavy: 'make (ci|ui-smoke|bench)|xcodebuild test'
```

The regex is matched at the start of each simple command in a Bash call. Without the key the hook does nothing. A command it cannot parse is let through. [`init`](skills/init.md) checks a new regex against your real commands with `heavy-gate.py --test`: it must refuse builds and full test runs, and let lint, read-only and install commands through.

## The worktree gate

[`worktree-gate.py`](scripts/worktree-gate.md) is a PreToolUse hook that acts only inside a [`ship-worker`](agents/ship-worker.md) (by the hook input's agent type). It refuses:

- edits and writes of files outside `.claude/worktrees/` and `.claude/ship/`;
- `cd <absolute path>` or `git -C <path>` outside them;
- `git` without `-C` when no allowed `cd` came before it in the same call.

The integrator, other agents and other sessions are never touched. Anything it cannot resolve (relative paths, variables) is let through.

## The reaper

A worker that dies (a frozen session, a restart) can leave test runners, browsers and preview servers running. [`ship-reap.sh`](scripts/ship-reap.md) lists the processes whose working directory is inside a worktree, or whose command line names it, and with `--kill` stops them (TERM, then KILL after 5 s). It finds them by working directory and command line, never by process group: Claude Code's sandbox refuses `setpgid`. Only the integrator runs it, on the worktrees of its own wave.

## Before a wave

[`wave-preflight.sh`](scripts/wave-preflight.md) checks the project before a wave starts, including the allow rules for the commands the integrator and workers run. A command shape that needs a permission prompt stalls a wave for hours, so missing rules are named up front.
