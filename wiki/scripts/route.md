# route.py

> The router: sorts every change in the Tracker into buckets (ready, waiting on you, on a brief, on a design, on a dependency, …), finds the critical path and proposes a parallel wave. Writes nothing.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`route`](../skills/route.md) lane, [`ship-change`](../skills/ship-change.md) (to resolve its input), the [`ship`](../skills/ship.md) integrator (to pick a wave), [`session-start.sh`](session-start.md) (the first lines at session start) |
| Reads | The router mirror `<git common dir>/groovio/tracker.json`, the archive folder `openspec/changes/archive/` |
| Writes | Nothing |
| Tests | [`tests/test_route.py`](../../tests/test_route.py) |
| Source | [`scripts/route.py`](../../scripts/route.py) |

## Usage

```sh
python3 -I scripts/route.py [--repo DIR] [--mirror FILE] [--parallel N] [--json] [--change ID]
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |
| `--mirror FILE` | Read this mirror instead of the one in the git common dir. |
| `--parallel N` | The wave size to propose. Default 1. |
| `--json` | Machine-readable output instead of the report. |
| `--change ID` | Only this change: one JSON line with its bucket. |

## How it decides

- A change is **done** when the Tracker says `archived` or `rejected`, or when `openspec/changes/archive/` holds a folder for it (`YYYY-MM-DD-<id>`). The archive folder counts on its own, so a Tracker that lags behind does not block dependants.
- Only a `proposed` change can start. Any other state that is not done, in progress or at a gate counts as **paused** and is never offered.
- A startable change goes to the first bucket that blocks it, in this order: a dependency not done (**waiting on a dependency**; a dependency missing from the Tracker is also a **graph error**), no brief, an open `decision` Inbox row naming it (**waiting on you**), a board not drawn (**waiting on design**). Nothing blocks it → **ready**.
- Every bucket is ordered by priority (the best `P0`–`P3` of its requirements, `P1` when none), then by the Tracker's wave column, then by Tracker order. The **wave** takes ready changes in that order that share no capability, requirement or board with one already taken, up to `--parallel`.
- The **critical path** is the longest chain of open changes linked by `Depends on`.
- A mirror written before 1.0 (schema 1, Slovak labels) is read as well.

## Output

Without `--json`: the report in the project's language, the same lines the [`route`](../skills/route.md) lane prints. Its buckets are described there.

When ready changes have a `Forecast` cell in the Tracker (the mirror's `forecast`), a line after Parallel sums the dollar amounts in those cells (ui key `route.forecast`):

```text
Forecast:     ready ≈ $5.50 (2 of 3 with a forecast) — /readiness before a wave
```

The line is left out when no ready change has a priced Forecast cell. It is not in the `--json` output.

With `--json`:

```json
{
 "buckets": {"ready": ["add-export"], "brief": [], "decision": ["add-sync"], "design": [],
             "deps": ["add-share"], "in_progress": [], "gate": [], "paused": [], "missing": []},
 "wave": ["add-export"],
 "criticalPath": ["add-sync", "add-share"],
 "designAhead": {"add-share": ["B-07"]},
 "levels": {"1": ["add-export", "add-sync"], "2": ["add-share"]},
 "orphans": [],
 "decisions": {"add-sync": ["IN-012"]},
 "verify": [["IN-015", ["add-login"]]]
}
```

`deps` is "waiting on a dependency", `missing` the graph errors, `decisions` the open `decision` rows per change, `verify` the open `verify` rows with the changes they name.

With `--change ID`: `{"bucket": "<bucket>", "id": "<id>", …}`, or `{"bucket": "archived-or-unknown", "id": "<id>"}`.

## Related

- [`mirror.py`](mirror.md) builds the mirror this script reads.
- [`readiness.py`](readiness.md) imports the router for a wave's parallel set.
- [Cost](../cost.md): where the Forecast cells come from.
- [Files the plugin keeps](../files.md): where the mirror lives.
