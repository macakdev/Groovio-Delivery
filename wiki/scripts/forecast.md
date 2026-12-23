# forecast.py

> What a change will cost before it is built, which model builds it, what it really cost after, and how far off the forecasts were. In dollars at API price and in tokens.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | [`ship-change`](../skills/ship-change.md) (freeze at the claim, `actual` before archive), the [`ship`](../skills/ship.md) integrator (freeze at the claim, `model` before each spawn, `actual` before archive), [`readiness`](../skills/readiness.md) and [`readiness.py`](readiness.md) (the wave's forecast), [`genesis`](../skills/genesis.md) (`--plan`), [`doc-sync`](../skills/doc-sync.md) capture (a Forecast cell), [`delivery-retro`](../skills/delivery-retro.md) (`calibrate`) |
| Reads | The doc snapshot through [`mirror.py`](mirror.md) (Size line, Boards, the Tracker's `Model` cell), `openspec/config.yaml`, the `## Cost` sections of `openspec/changes/archive/*/design.md` in this project and in every project with the plugin installed (`~/.claude/plugins/installed_plugins.json`), the transcripts through [`usage.py`](usage.md), the change's `report.json`, `review.json` and git history |
| Writes | `estimate --freeze`: `.claude/ship/<id>/forecast.json` (once). `actual --write`: the `## Cost` section of `openspec/changes/<id>/design.md`. Nothing else. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Forecast`, `Genesis`, `Readiness`) |
| Source | [`scripts/forecast.py`](../../scripts/forecast.py) |

## Usage

```sh
python3 -I scripts/forecast.py estimate [<change-id> …] [--all] [--plan FILE] [--freeze] [--inline MODEL] [--parallel N] [--json] [--repo DIR]
python3 -I scripts/forecast.py model <change-id> [--json] [--repo DIR]
python3 -I scripts/forecast.py actual <change-id> [--pack DIR] [--projects-dir DIR] [--category KEY --reason TEXT] [--write] [--json]
python3 -I scripts/forecast.py cells <change-id> … | --all [--json] [--repo DIR]
python3 -I scripts/forecast.py calibrate [--all] [--with DIR …] [--json] [--repo DIR]
```

`cells` prints the Tracker's three cost cells of an archived change from its `## Cost`, as arguments for [`doc-ops.py`](doc-ops.md) `cell`; [`doc-push`](../skills/doc-push.md) writes them: `add-export model='opus' forecast='S · opus · inline · $5.76' actual='$4.97 (-14 %)'`. The planned forecast may name another model and price (a change planned for a wave and then built inline), so all three come from the same section and agree.

`--repo` defaults to `$CLAUDE_PROJECT_DIR`, else the current directory. For `actual` it is the current directory: the checkout that holds the change, which may be a worktree. `--with DIR …` adds more project checkouts to the pool of archived costs.

## estimate

Inputs per change:

- the brief's `**Size:** S|M|L (tag)`; no Size line means M, with a warning;
- whether the change is visible (it names boards, so it needs evidence and a reviewer);
- the model the router picks.

The price comes from the first source that has at least 5 archived changes in the bucket:

1. this project's own `## Cost` sections, bucket (size, model, mode, visible), then (size, model, mode); the mode is `wave` or `inline`;
2. the same buckets pooled over every project with the plugin installed;
3. the priors, measured on 60 changes built by Sonnet workers between 2026-11-24 and 2026-12-22:

| Size | Sonnet | Opus (×3) |
|---|---|---|
| S | $1.40 | $4.20 |
| M | $2.40 | $7.20 |
| L | $4.50 | $13.50 |

Visible changes ×1.2. The range is ×0.55 to ×1.6 around the price; measured on 85 later archived changes in six projects, 55 % landed inside it. A bucket with its own data gives its p25–p75, never narrower than that band until it has 20 changes. Tokens are the price × the measured tokens per dollar of that model (Sonnet about 2.8M, Opus about 2.2M), or the bucket's own ratio once it has data.

`--all` covers every change that is not archived, rejected or paused, and adds totals: the sum with its range, the critical path, the rounds a wave of `--parallel N` needs, the 5-hour windows at `ship.budget`, and hours from the project's median propose-to-archive time in git. `--plan FILE` takes the changes of a [genesis](../skills/genesis.md) `plan.json` instead of the Tracker.

`--inline MODEL` prices a change built inline by [`ship-change`](../skills/ship-change.md) in a session of MODEL: one main context instead of two fresh workers. The forecast takes that model and the `inline` mode (`M · opus · inline · …`). Inline and wave changes are kept in separate buckets, so neither calibrates the other.

`--freeze` writes `.claude/ship/<id>/forecast.json` once, at the claim. A frozen forecast is never rewritten, so the variance measures the forecast, not a later revision of it.

```
add-export: $1.58–4.61 · M · sonnet · visible · $2.88 · 8.1M tok (priors) · model sonnet (default)
total: 3 changes ≈ $17.28 ($9.50–27.65) · 39.7M tok · 2 rounds at --parallel 2 · 1 window(s) of $150
critical path: 2 steps: add-sync → spike-cache
warning: add-export: the brief has no size line (S, M or L); M assumed
```

## model — the router

| Situation | Model | Reason |
|---|---|---|
| The Tracker's `Model` cell is filled | that model | `user` |
| A `spike-*` change-id | `ship.models.heavy` (default opus) | `spike` |
| The Size tag is `spike`, `protocol`, `format`, `journal` or `performance` | `ship.models.heavy` | the tag |
| Anything else | `ship.models.default` (default sonnet) | `default` |

There is no rule like "big change → opus". Opus costs twice as much per token as Sonnet and its workers run longer, and in 2026-11 one project ran 23 of 23 workers on Opus before the rule was narrowed.

## actual

What the change cost, from [`usage.py --change`](usage.md): its workers and reviewers, or, for an inline `/ship-change`, the main session that built it. It is printed against the frozen forecast, with the facts behind a difference: workers beyond two, gate commits, review findings, tasks and files planned against done, flaky steps and the worker's notes.

```
## Cost

- forecast: M · sonnet · visible · $2.88 · 8.1M tok (priors)
- range: $1.58–4.61 (above)
- actual: $9.00 · 0.0M tok · inline · sonnet×1 · workers 0 · reviewers 0 · calls 1 · end ctx 1k
- variance: +212 % (over)
- category: rework
- reason: Two review rounds on the empty state.
facts:
  tasks: 2/2 (planned 2 at propose)
  files changed: 0
  commits: 1
```

Above double or below half of the forecast (`ship.forecast.variance`, default 100 %, the same factor both ways) `--write` needs `--category` (`scope`, `rework`, `gate`, `restart`, `context`, `model`, `estimate`, `env`, `other`) and `--reason` (one sentence in the project's language, chosen by the lane from the facts). Within the threshold, `--write` writes the section as it is. The section is archived with the change and becomes data for later forecasts.

## calibrate

Reads the `## Cost` sections of this project (`--all`: every installed project) and prints how many changes landed inside their range, the bias and the mean absolute error of the forecasts. Per bucket it prints the median, p25 and p75 of the actual price, and whether the bucket already replaces the priors. Last come the categories of the differences, with examples of their reasons.

## Exit codes

0; 1 `actual --write` beyond the threshold without a category and a reason, or an unknown category; 2 a change, plan or snapshot that cannot be read.

## Related

- [What it costs](../cost.md)
- [`usage.py`](usage.md): the measuring underneath `actual`.
