# Scripts

> Everything deterministic in the plugin is a script in `scripts/`: Python with the standard library only, or bash 3.2. The model runs them and decides on their output; it never parses the doc or composes writes itself.

Python scripts run as `python3 -I <plugin root>/scripts/<name>.py`. `-I` keeps the environment and the current directory out of the import path. Inside Claude Code the plugin root is in the SessionStart context ("Plugin scripts: …"). From a checkout of the plugin, run them as `scripts/<name>`.

## The product doc

| Script | What it does |
|---|---|
| [`groovio_lib.py`](groovio_lib.md) | The shared library: git paths, the `ship:` block, labels of the project's language, the doc snapshot, Markdown tables |
| [`doc-snapshot.py`](doc-snapshot.md) | Keeps the doc as local Markdown (a Claude Doc through a hook), diffs it since the last pull, stamps the sync state |
| [`mirror.py`](mirror.md) | Builds the router's mirror from the snapshot |
| [`pack.py`](pack.md) | Builds the context pack of one change: everything a builder needs, in one file |
| [`doc-ops.py`](doc-ops.md) | Writes a table cell or a row: into the file (Markdown doc) or as the exact connector call (Claude Doc) |
| [`language.py`](language.md) | The project's language, its labels, and checks of locale files |

## Routing and checks

| Script | What it does |
|---|---|
| [`route.py`](route.md) | The router: buckets, critical path, parallel wave |
| [`preflight.py`](preflight.md) | Everything a lane checks before it starts, in one JSON document |
| [`change-check.py`](change-check.md) | The self-check of one change, before code and before archive |
| [`project-check.py`](project-check.md) | Is the project up to date with the plugin? |
| [`init.py`](init.md) | Detects the stack and writes the setup for `/init` |
| [`decisions.py`](decisions.md) | The decision page: collects what waits on you, shows it on one local page, hands your answers to the session |
| [`readiness.py`](readiness.md) | What a wave would stop on, change by change; the wave's answers kept for `/ship-wave` |
| [`genesis.py`](genesis.md) | Renders a genesis definition and plan as doc tabs, gates the architecture decisions, checks the plan against the doc |

## The shared machine

| Script | What it does |
|---|---|
| [`ship-lock.sh`](ship-lock.md) | Check slots and the exclusive lock, shared by every worktree and session |
| [`ship-check.sh`](ship-check.md) | Runs a check step in a slot and classifies the result |
| [`heavy-gate.py`](heavy-gate.md) | Hook: refuses a heavy command outside a slot |
| [`worktree-gate.py`](worktree-gate.md) | Hook: keeps a worker inside its worktree and pack |
| [`ship-reap.sh`](ship-reap.md) | Stops servers and browsers a dead worker left behind |
| [`ship-clean.sh`](ship-clean.md) | Removes the context pack of an archived change, and nothing else |
| [`wave-preflight.sh`](wave-preflight.md) | Checks the project and the allow rules before a wave |

## Hooks of the automatic mode

| Script | What it does |
|---|---|
| [`session-start.sh`](session-start.md) | Tells a new session the project's state |
| [`mark-archive.sh`](mark-archive.md) | Marks a doc push as pending after `openspec archive` |
| [`stop-doc-push.sh`](stop-doc-push.md) | Keeps Claude going once for the silent `/doc-push` |

The two gates above are hooks too. All of them: [Hooks](../hooks.md).

## Measuring

| Script | What it does |
|---|---|
| [`usage.py`](usage.md) | What the ship workers cost per change, and the budget check before a spawn |
| [`forecast.py`](forecast.md) | The forecast of a change, the model router, the actual cost against the forecast, calibration |
| [`retro.py`](retro.md) | Session and git metrics for `/delivery-retro` |
