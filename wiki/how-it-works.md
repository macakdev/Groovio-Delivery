# How it works

> A sentence of yours becomes a requirement and a brief in the product doc; the router says when it is ready; a lane builds it as an OpenSpec change, proves it and merges it into your base branch; the doc is told what happened.

## The delivery line

```mermaid
flowchart LR
    You["You: a sentence,<br/>a decision, a check"] --> Doc
    Doc["Product doc<br/>Requirements · Decisions · Tracker · Briefs · Inbox"]
    Doc -- snapshot + mirror --> Route["route<br/>what is ready"]
    Route --> One["ship-change<br/>one change, this session"]
    Route --> Wave["ship-wave<br/>workers in worktrees"]
    One --> Base["base branch<br/>archived spec, merged code"]
    Wave -- integrator, one at a time --> Base
    Base -- doc-push --> Doc
```

1. **Capture.** You say "I want export to PDF". [`doc-sync`](skills/doc-sync.md) writes a requirement `R-NNN` with acceptance criteria, a brief with its size, a Tracker row in state `proposed` (with a cost forecast) and an Inbox row. No code changes yet. See [Product doc](product-doc.md). A product that does not exist yet starts with [`genesis`](skills/genesis.md) instead: four researchers, a critic and one checkpoint with you, then the skeleton with its check command and a planned first phase in the doc.
2. **Route.** [`route`](skills/route.md) reads the doc through scripts and sorts every change: ready, waiting on you, on a brief, on a design, on another change.
3. **Decide and design.** What waits on you goes through [`decide`](skills/decide.md); a missing screen through [`design`](skills/design.md). Before a wave, [`readiness`](skills/readiness.md) finds everything a worker would stop on, settles it with you in one sitting (including gates answered in advance) and says what the wave will cost.
4. **Build.** [`ship-change`](skills/ship-change.md) builds one ready change in this session. [`ship-wave`](skills/ship-wave.md) builds several side by side. Either way the change is an [OpenSpec](https://github.com/Fission-AI/OpenSpec) change: proposal, design, tasks and spec deltas, written from the brief.
5. **Prove.** Before archive the change passes the full checks, shows evidence when you can see it, and passes a fresh reviewer when it needs one. See [Gates, evidence and review](gates-and-review.md).
6. **Merge.** The change's actual cost is written next to its forecast (`## Cost` in `design.md`, see [Cost](cost.md)), then it is archived and fast-forwarded into your local base branch. Nothing is pushed.
7. **Write back.** [`doc-push`](skills/doc-push.md) runs on its own after an archive and updates the Tracker, the requirements and the Inbox.
8. **Afterwards.** [`verify`](skills/verify.md) asks for the checks only you can do; [`release`](skills/release.md) cuts a release.

## Lanes and routing

Every lane is a skill with a fixed procedure ([Skills](skills/README.md)). Claude picks a lane from what you say: each skill's `when_to_use` line lists the phrases that start it, in English and Slovak, and the evals check that the right phrases start the right lane and the wrong ones don't ([Evals and tests](evals-and-tests.md)). You can always type the lane by name.

A lane:

- starts with [`preflight.py`](scripts/preflight.md), which stops it when the project lacks something it needs (a `Product doc:` line, a required `ship:` key) and reports a project that is behind the plugin;
- reads the doc only through the snapshot and the scripts, never by reading tables itself;
- stops and names what is missing instead of guessing.

## Scripts parse, the model decides

Everything deterministic is a script: parsing the doc ([`mirror.py`](scripts/mirror.md), [`pack.py`](scripts/pack.md)), routing ([`route.py`](scripts/route.md)), writing cells and rows ([`doc-ops.py`](scripts/doc-ops.md)), the self-check ([`change-check.py`](scripts/change-check.md)), locks ([`ship-lock.sh`](scripts/ship-lock.md)), forecasts, the model router and actual cost ([`forecast.py`](scripts/forecast.md)), the readiness audit ([`readiness.py`](scripts/readiness.md)), checking and rendering a genesis plan ([`genesis.py`](scripts/genesis.md)). The model reads their output and decides. This keeps the context small: the doc costs about 2k characters of context instead of the 200–400k it took to read the tabs directly.

## Two ways to build

| | `ship-change` | `ship-wave` |
|---|---|---|
| Changes | One | Every ready change, N at a time (`ship.parallel`) |
| Who builds | This session | `ship-worker` subagents, each in its own git worktree |
| Context | This session's | A fresh one per worker, from a 5–9 kB context pack |
| Integration | In place | The integrator (main thread), one change at a time |
| Start | `/groovio-delivery:ship-change <id>` or "ship the next one" | Only when asked: `/groovio-delivery:ship-wave` |

### A wave

- **Integrator.** The main thread. It claims the changes in the doc, builds a context pack for each ([`pack.py`](scripts/pack.md)), creates a worktree and spawns workers. Then it integrates finished changes one at a time: rebase, full checks in a slot, evidence and review, archive, fast-forward into the base. It is the only writer of the doc, the base branch and `CLAUDE.md`.
- **Workers.** Two [`ship-worker`](agents/ship-worker.md) runs per change, one after the other, on the model the router picks ([Cost](cost.md)). The first proposes and stops at `proposed`; a fresh one applies, verifies and stops before archive. Workers never rebase, merge, archive or touch the doc: their prompt says so, and [`worktree-gate.py`](scripts/worktree-gate.md) enforces the part that matters most, refusing writes, `cd` and git outside `.claude/worktrees/` and `.claude/ship/`.
- **Resume.** Each worker keeps a `report.json` in its pack. A session that restarts finds the workers left running (SessionStart lists them), and `/groovio-delivery:ship-wave` resumes them.

Details: the [`ship`](skills/ship.md) reference skill.

## One writer

Only one actor writes each shared thing:

| Thing | Writer |
|---|---|
| The product doc and the Design canvas | The main thread (the integrator in a wave) |
| The base branch | The main thread, by fast-forward |
| A change branch during a wave | Its worker |
| `CLAUDE.md` | The main thread |

A Markdown doc is committed by the main thread on the base branch. Workers and reviewers never edit the doc folder.

## Hooks

The doc hooks act only in a project whose `CLAUDE.md` has a `Product doc:` line; the two gates act on `ship.heavy` and on workers. Together they tell a new session where things stand, refuse heavy commands outside a slot, keep workers in their worktrees, store Claude Doc exports as Markdown and trigger the silent `/doc-push` after an archive. See [Hooks](hooks.md).
