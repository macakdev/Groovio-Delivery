# Files the plugin keeps

> Everything the plugin writes in your project: what is committed, what is ignored, and what lives inside the git directory where every worktree shares it.

## In the repo

| Path | Git | Written by | Holds |
|---|---|---|---|
| `CLAUDE.md` | committed | [`init`](skills/init.md), the main thread | The `Product doc:` and `Design canvas:` lines, rules and commands. Workers never edit it; they leave a `## For CLAUDE.md` section in `design.md` for the integrator. |
| `openspec/config.yaml` | committed | `init`, [`upgrade`](skills/upgrade.md) | The `ship:` block ([Configuration](configuration.md)) |
| `openspec/changes/<id>/` | committed | The builder | The change being built: `proposal.md`, `design.md`, `tasks.md`, spec deltas |
| `openspec/changes/archive/YYYY-MM-DD-<id>/` | committed | `openspec archive` | An archived change; the router's proof that it is done |
| `openspec/specs/<capability>/spec.md` | committed | `openspec archive` | Current behaviour |
| `product/` (or your folder) | committed | `init`, the lanes through [`doc-ops.py`](scripts/doc-ops.md), you | A Markdown product doc: one file per tab ([Product doc](product-doc.md)) |
| `.claude/doc-state.json` | committed | [`doc-snapshot.py`](scripts/doc-snapshot.md) `stamp`, only on the base branch by the main thread | The doc's URL or folder, per-tab revisions (a Markdown doc: modification times), `pulledAt`, `pushedCommit`, `schema` |
| `.claude/groovio-locale.json` | committed | `init` | Your language's labels, when it is not built in ([Languages](languages.md)) |
| `.claude/.doc-push-pending` | ignored | [`mark-archive.sh`](scripts/mark-archive.md) | Marker: an archive waits for the quiet `/doc-push` |
| `.claude/worktrees/<id>/` | ignored | The integrator | A worker's git worktree |
| `.claude/ship/<id>/` | ignored | See below | The context pack and state of one change |
| `docs/delivery-retro/<date>-retro.md` | your choice | [`delivery-retro`](skills/delivery-retro.md) | A retro report (default folder; `--out` changes it). Not committed unless you ask. |

### `.claude/ship/<id>/`

| File | Written by | Holds |
|---|---|---|
| `brief.md` | [`pack.py`](scripts/pack.md) | The context pack: the Tracker row, the brief, the requirements and criteria, the decisions they cite, the boards, the gates, the `ship:` block |
| `boards/` | The integrator or `ship-change` | The board files of the change (canvas files, or images without a canvas) |
| `report.json` | [`ship-worker`](agents/ship-worker.md), the integrator | The worker's state (`proposed`, `ready`, `gate`, `failed`), tasks, evidence, notes. It outlives the session, which is how a wave resumes. |
| `review.json` | [`ship-reviewer`](agents/ship-reviewer.md) | The review verdict and findings |
| `forecast.json` | [`forecast.py`](scripts/forecast.md) `estimate --freeze`, at the claim | The change's forecast, written once and never revised; the `## Cost` section measures the actual cost against it |
| `logs/` | [`ship-check.sh`](scripts/ship-check.md) | Check logs of the worker and of the integration |

## Inside the git directory

`<git common dir>` is shared by the main checkout and every worktree and is never committed, so these need no `.gitignore` line.

| Path | Written by | Holds |
|---|---|---|
| `groovio/tracker.json` | [`mirror.py`](scripts/mirror.md) | The router's mirror: every Tracker row as keys, priorities, drawn boards, open Inbox rows. A cache, rebuilt when stale. |
| `groovio/doc/` | The [snapshot hook](hooks.md#the-snapshot-hook), `doc-snapshot.py mark` | Claude Doc: each exported tab as `<tab id>.md` with its `.meta.json`, and `tables.json` (table ids for writes). Both backends: `seen/`, the tabs as of the last pull. |
| `groovio/ba/<date>/` | [`business-analyst`](skills/business-analyst.md) | One analysis run: `draft.md`, `evidence.md`, `critique.md`, data you supplied, pulled reviews |
| `groovio/genesis/<date>/` | [`genesis`](skills/genesis.md) | One genesis run: `intake.md`, `state.json`, the researchers' `market.md`, `scope.md`, `architecture.md`, `design.md`, `draft.md`, `critique.md`, `definition.json` (what the doc got after the checkpoint, each decision with what it blocks), `doc.json` (the doc as the planner reads it), `plan.json`, `forecast.json`, your input files |
| `groovio/readiness/<date>/` | [`readiness`](skills/readiness.md) | One readiness run: `packs/<id>/brief.md` for the auditors, their `audit-<n>.json` |
| `groovio/readiness.json` | [`readiness.py`](scripts/readiness.md) `record` | The wave's answers (focus, the 5-hour cap) with a fingerprint of its briefs; read by `readiness.py check` before a wave |
| `groovio-ship.lock`, `groovio-ship.slot*` | [`ship-lock.sh`](scripts/ship-lock.md) | The exclusive lock and the check slots |

## Outside the project

The plugin reads, never writes:

- Claude Code's session transcripts, for [`usage.py`](scripts/usage.md) and [`retro.py`](scripts/retro.md);
- the list of installed plugins, for [`project-check.py`](scripts/project-check.md) `--all`.

## Cleaning up

- After a wave integrates a change, the integrator stops what the worker left running ([`ship-reap.sh`](scripts/ship-reap.md)), then removes its worktree, its change branch and, after the doc push, its `.claude/ship/<id>/` ([`ship-clean.sh`](scripts/ship-clean.md), which touches only archived changes).
- The mirror and the snapshot are caches: deleting `<git common dir>/groovio/` loses nothing but the business-analysis runs; the next lane rebuilds the rest.
