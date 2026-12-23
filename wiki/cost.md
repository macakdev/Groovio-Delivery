# Cost

> What a change costs in model usage, how the plugin forecasts it before the build and measures it after, and the levers it gives you: which model a worker runs on, a budget checked before every spawn, and forecasts that calibrate themselves on what your changes really cost.

## Where the money goes

Measure it, it differs by how you work: `python3 -I scripts/usage.py --roles` splits the price of a project's sessions into the main thread (by lane), workers, reviewers and other agents ([`usage.py`](scripts/usage.md)). In seven of nine measured projects the main thread took more than half of it, because its context is large and is read again on every call. What keeps it down: waves instead of inline builds, `/clear` between lanes, and `ship.fresh_session` for long waves ([Configuration](configuration.md)).

For the [`ship-worker`](agents/ship-worker.md) subagents two decisions keep the price down:

- **Two workers per change.** The first proposes and stops; a fresh one applies. The proposing context never grows into the build.
- **The expensive model only where it pays.** The model router (below) gives workers `ship.models.default` (default `sonnet`) unless the change is a spike or its brief's Size line carries one of five tags. A new package or dependency does not qualify, and neither does "it feels big". Measured in 2026-11, the median opus change cost $17.88 against $3.43 for sonnet over the same weeks (partly because opus got the bigger changes).

For the main thread there are three optional keys, none on by default. Try one at a time and compare `--roles` before and after:

- `ship.models.review: opus`: the reviewer on Opus whatever the session runs. It is a small part of the price and the last look before the archive.
- `ship.models.integrator: sonnet`: the wave stops before it claims anything when your session runs another model, and says how to switch. The integrator rebases, runs checks and writes the doc; workers and the reviewer keep their own models.
- `ship.fresh_session: true`: one wave per session. The context does not grow from wave to wave; the doc, git and the packs carry everything over.

The reviewer runs on `ship.models.review` when set, else on opus when `ship.models.integrator` is set, else on the session's model. [`ba-critic`](agents/ba-critic.md) and [`genesis-critic`](agents/genesis-critic.md) always run on opus; the four genesis researchers and [`readiness-auditor`](agents/readiness-auditor.md) on sonnet.

## The model router

`python3 -I scripts/forecast.py model <change-id>` prints the model a change's workers get and why, as `<model> (<reason>)`:

| Reason | Model | When |
|---|---|---|
| `user` | What you wrote | The Tracker's `Model` cell is filled (`sonnet`, `opus`). Empty (`–`) lets the router choose. |
| `spike` | `ship.models.heavy` | The change-id starts with `spike-`, or the Size tag is `spike` |
| `protocol`, `format`, `journal`, `performance` | `ship.models.heavy` | The brief's Size line carries that tag |
| `default` | `ship.models.default` | Everything else |

The [`ship`](skills/ship.md) integrator spawns every worker with the router's model and writes the reason into `report.json` as `modelReason`; it never overrides the router on its own. An inline [`ship-change`](skills/ship-change.md) runs on the session's model: when that differs from the router's, it says so in one line, and you may stop and run `/groovio-delivery:ship-wave --parallel 1 <change-id>` instead, whose workers take the router's model.

## The forecast

Before a change is built, [`forecast.py`](scripts/forecast.md) `estimate` says what it will cost at API price and in tokens, with a range. Its inputs:

- the brief's **Size** line: `S` (up to 2 days of AI-first work), `M` (up to a week) or `L` (more), with a tag in brackets only for the five kinds above. A brief without a Size line is forecast as `M`, with a warning;
- the model the router picks;
- whether the change is **visible** (it names boards), which adds evidence and a reviewer.

Where the price comes from:

- **Priors**, until there is history. They come from measured changes: the 60 changes shipped by sonnet workers between 2026-11-24 and 2026-12-22 had p25 $1.41, median $2.38, p75 $3.43 and p90 $5.19.
- **Calibration**, once there is. Every archived change keeps its real cost in a `## Cost` section (below). As soon as five archived changes share a bucket (size, model, mode, visible; the mode is `wave` for workers or `inline` for a `/ship-change` in the session's model, and the two never mix), the forecast takes that bucket's median and its p25–p75 as the range (until 20 changes never narrower than the priors' band, ×0.55 to ×1.6): first from this project, then pooled with every other project that has the plugin installed.

The forecast appears in several places:

| Where | Written by |
|---|---|
| The Tracker's `Forecast` cell, `<size> · <model> · $<usd>` | [`doc-sync`](skills/doc-sync.md) when a feature is captured, [`readiness`](skills/readiness.md), [`genesis`](skills/genesis.md) |
| The router's "Forecast" line: the sum over the ready changes | [`route`](skills/route.md), when the Tracker has the column |
| A wave's total, its range, the rounds at `--parallel N`, the 5-hour windows at `ship.budget`, the critical path | `forecast.py estimate --all` in [`readiness`](skills/readiness.md); `--plan` in [`genesis`](skills/genesis.md) |
| The "Forecast" line of a dry run | [`ship-change --dry-run`](skills/ship-change.md) |

```sh
python3 -I scripts/forecast.py estimate add-export
python3 -I scripts/forecast.py estimate --all --parallel 3
```

**Frozen at the claim.** When a change is claimed, `estimate --freeze` writes `.claude/ship/<change-id>/forecast.json` once. That file is what the actual cost is measured against. It is never rewritten, and a later edit of the Tracker cell does not change it, so the variance measures the forecast, not a revision of it.

## The actual cost

Before the archive, [`ship-change`](skills/ship-change.md) and the [`ship`](skills/ship.md) integrator run `forecast.py actual <change-id>`. It measures the change with [`usage.py`](scripts/usage.md) `--change`: in a wave its workers and its reviewer (spawned with the description `review <id>`), never the integrator's own work; built inline, the main session between the claim commit and now, and its reviewer. It prints the `## Cost` block and the facts behind a difference: workers beyond two, gates, the reviewer's findings, tasks and files planned against done, flaky steps, the worker's notes.

An example of the block, as it goes into the change's `design.md` and is archived with it:

```
## Cost

- forecast: M · sonnet · visible · $2.88 · 8.1M tok (priors)
- range: $1.58–4.61 (above)
- actual: $6.10 · 17.1M tok · wave · sonnet×2 · workers 2 · reviewers 1 · calls 312 · end ctx 96k
- variance: +112 % (over)
- category: rework
- reason: the reviewer found the empty state missing, one fix round.
```

**Range.** A forecast is a range, not a price: about half of the changes land inside it (47 of 85 archived changes in six projects). The `range:` line says whether this one did. A miss by itself needs no explanation.

**Variance.** Between half and double of the forecast (`ship.forecast.variance`, default 100 %; the same factor both ways) the block is written as it is. Outside it the archive needs a category and one sentence in the project's language, written from the facts and what the run saw, never a guess:

`scope`, `rework`, `gate`, `restart`, `context`, `model`, `estimate`, `env`, `other`

```sh
python3 -I scripts/forecast.py actual add-export --category rework --reason "<one sentence>" --write
```

Without them `--write` refuses (exit 1). After the archive, [`doc-push`](skills/doc-push.md) writes the Tracker's cost cells from the block, when the Tracker has those columns: `Model` (what built it), `Forecast` (the frozen one) and `Actual`, `$<usd> (<±n %>, <category>)`. The `Shipped` block shows `forecast $<low>–<high> · actual $… (inside | above | below, category) · <tokens>M tok`.

## Calibration

`forecast.py calibrate` reads the `## Cost` sections of the archived changes (with `--all`, of every project with the plugin installed) and prints:

- how many changes landed inside their forecast's range (a section from before 1.3 has no range and is measured against today's band);
- the bias (are forecasts too low or too high on average) and the mean absolute error;
- per bucket of size, model and visible: how many changes, the median, p25 and p75 of the actual price, the bias, and whether the bucket is used yet (five or more) or the priors still are;
- the categories of the differences, with example reasons.

[`delivery-retro`](skills/delivery-retro.md) runs it and writes a **Forecast** section: bias and error now and before, and the categories that keep coming back, each with what would prevent it (a brief line, a Size rule, a check, a split).

## Measuring

[`usage.py`](scripts/usage.md) reads Claude Code's own session transcripts and prints:

- per change: its ship workers, their models, calls, the context the last one ended with, the price and the raw tokens; its reviewers beside them in the JSON;
- per day: the total and the heaviest 5-hour window, across every session of the project;
- with `--change <id>`: one change's actual cost, as above.

```sh
python3 -I scripts/usage.py --repo <project> --since 2026-11-01
python3 -I scripts/usage.py --repo <project> --change add-export
```

Read the numbers for what they are:

- **usd** is the price the same work would have at API rates, as Claude Code itself computes it for a session, spread over the session's calls. It is not your bill, and on a subscription it is not what counts against your limits. A session that has no price yet (still running, or cut off) is priced at the median rate of the project's other sessions; 194 sessions measured cost 1.04 × the list price at the median (p10 1.00, p90 1.24).
- **tok** is the raw token count. Most of it is cache reads, so it says little about price, but it is what a usage limit sees.
- **weight** compares runs with each other (before and after a plugin change) in units of one input token of the current Opus, at list price ([the table](scripts/usage.md#what-it-counts)); it is not money.
- In a wave, a change's cost is **its workers and its reviewers**. The integrator's main session, design, decisions and later fixes are in the daily totals but not in the change's row. An inline change is measured by the main session that built it.
- It reads transcripts, so it knows only what Claude Code still keeps on disk.

[`delivery-retro`](skills/delivery-retro.md) runs it next to [`retro.py`](scripts/retro.md) for a full retrospective.

## A budget

Set `ship.budget` to a number of USD at API price per 5 hours:

```yaml
ship:
  budget: 150
```

Before every worker spawn, the integrator runs `usage.py --window --budget 150`. The window counts **every session of your account**, not only this project, because usage limits are per account. Under the budget, the worker is spawned. At the budget, nothing new starts: running workers finish and are integrated, and you are asked to wait for the window to roll on, continue over the budget for this wave, or stop. Without the key there is no check.

[`readiness`](skills/readiness.md) shows a wave's forecast (its total, and how many 5-hour windows it needs at `ship.budget`) and agrees with you a **5-hour cap for that wave**: the same rolling per-account amount as `ship.budget`, which it replaces while the wave runs, never a total for the wave. Without `ship.budget` the cap turns the check on for that wave. [`ship-wave`](skills/ship-wave.md) then checks against the cap and does not ask again below it.

## Context is cost too

Reading the doc costs about 2k characters of context through the snapshot and scripts, where reading tabs directly cost 200–400k. A Claude Doc export costs the context about 300 characters, whatever the tab's size. A worker builds from a 5–9 kB context pack instead of reading the doc.
