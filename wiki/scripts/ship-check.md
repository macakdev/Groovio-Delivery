# ship-check.sh

> Runs a project's checks in order, each in a check slot, and prints one verdict line per step: pass, flaky, red or env. The caller reads a few lines instead of the logs.

| | |
|---|---|
| Kind | bash 3.2 |
| Called by | The [`ship`](../skills/ship.md) integrator, [`ship-change`](../skills/ship-change.md), [`fix`](../skills/fix.md) and [`ship-worker`](../agents/ship-worker.md) (full checks, and `scope` for UI tests); the refusal of [`heavy-gate.py`](heavy-gate.md) and the context of [`session-start.sh`](session-start.md) name it |
| Reads | The steps given on the command line (the project's own commands from its `ship:` block); for `scope`, `git diff` against the base |
| Writes | One log per step in the logs folder: `<name>.log`, and `<name>.retry.log` for a second run |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `ship-check.sh`) |
| Source | [`scripts/ship-check.sh`](../../scripts/ship-check.sh) |

## Usage

```sh
scripts/ship-check.sh [--logs DIR] [--env-error REGEX] [--no-retry] [--retry NAME=COMMAND]... [--timeout S] STEP...
scripts/ship-check.sh scope BASE GLOB
```

| Option or argument | Meaning |
|---|---|
| `STEP` | `NAME=COMMAND` takes one shared slot; `NAME!=COMMAND` is exclusive (waits until no other check runs). Each runs with `bash -c` in the current directory. |
| `--logs DIR` | Where the logs go. Default: `$TMPDIR/ship-check.<pid>`. |
| `--env-error REGEX` | Output that means the machine is not ready (a permission dialog, a locked screen, a missing device): such a red step is `env`. |
| `--no-retry` | A red step is not run a second time. |
| `--retry NAME=COMMAND` | The second run of step NAME is this command instead (for example only the tests that failed). Repeatable. |
| `--timeout S` | How long each step waits for a slot. Default: `$SHIP_LOCK_TIMEOUT`, else 3600. |
| `scope BASE GLOB` | Prints the names (no folder, no extension) of files changed since BASE that match GLOB, comma-separated. |

A typical call from a worker (`<pack>` is its context pack, `.claude/ship/<id>`):

```sh
cd <worktree> && "<plugin>/scripts/ship-check.sh" --logs "<pack>/logs" --env-error "Timed out while enabling automation" "ci=make ci" "ui!=make ui-smoke"
```

## How it decides

- Steps run in the order given. Each goes through [`ship-lock.sh`](ship-lock.md) `run`, shared or exclusive, and gets `SHIP_SLOT` and `SHIP_CPUS`.
- **pass:** exit 0.
- **env:** a red step whose log has a line matching `--env-error`. It is never retried: the user has to act.
- **flaky:** red, then green on the second run. It counts as passed and is named in the verdict.
- **red:** red twice (or once with `--no-retry`). The last 15 lines of its log are printed.
- A `--retry` command must itself fail when the first run never reached the tests (a build error), or a broken step passes as flaky.
- It stops at the first red or env step; later steps do not run.
- **lock:** a run got no slot in time, the first or the retry (`<name>: red, and no slot … for the retry`). The queue is not mistaken for a red check.
- The time on a line is the run itself. Time spent waiting for a slot is printed apart, so a queue never looks like slow tests.
- `scope` uses `git diff --name-only BASE...HEAD` (changes since the merge base), keeps files that still exist and match GLOB (a shell `case` pattern, where `*` also matches `/`), and drops duplicate names.

## Output

```
ci: pass 4m12s (waited 1m30s for a slot)
ui: flaky (red, then green on retry) 6m40s — first run: .claude/ship/add-export/logs/ui.log
verdict: pass (flaky: ui)
```

A red step:

```
ci: red 3m05s — .claude/ship/add-export/logs/ci.retry.log
    FAIL tests/export.test.ts › writes a CSV
    …
verdict: red
```

Other endings: `flows: env — Timed out while enabling automation — <log>` with `verdict: env`, and `ci: no slot in 3600s (<lock status>)` with `verdict: lock`.

`scope HEAD~3 'UITests/*FlowTests.swift'` prints `LoginFlowTests,ExportFlowTests`, or an empty line.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Pass (flaky steps included). |
| 1 | Red. |
| 3 | Env: the machine is not ready. |
| 75 | No slot acquired in time. |
| 64 | Usage: no steps, an unknown option, a step without `=`, or a logs folder that cannot be made. |

## Related

- [`ship-lock.sh`](ship-lock.md): the slots each step runs in.
- [`ship`](../skills/ship.md) and [`ship-worker`](../agents/ship-worker.md): which steps a wave runs, and when.
- [Configuration](../configuration.md): `ship.ci`, `ship.ci_exclusive`, `ship.env_error`, `ship.ui`, `ship.slots`.
