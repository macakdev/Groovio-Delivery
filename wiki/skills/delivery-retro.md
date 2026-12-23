# delivery-retro

> Measures how the delivery went on this project: sessions, cost, failures, gates, refusals, cycle times, work outside the pipeline. Writes a retro report with recommendations for the plugin. Runs only when you ask.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:delivery-retro [--since YYYY-MM-DD] [--out DIR]`, or ask "retro", "how are we doing?", "audit the delivery" |
| Starts on its own | No. Only when you ask: it reads hundreds of MB of session logs. |
| Reads | The project's Claude Code session logs, its git history, the `## Cost` sections of archived changes, the router mirror, the previous retro report |
| Writes | One report file, `<out>/<today>-retro.md`. Never the doc. Nothing is committed unless you ask. |
| Source | [`skills/delivery-retro/SKILL.md`](../../skills/delivery-retro/SKILL.md) |

## When to use it

- Every two weeks or so, to see whether delivery got faster or cheaper.
- After a large wave, to see what it cost and where it stopped.
- When you want to change the plugin and need numbers behind the change.

Not for what to ship next: use [`route`](route.md). Not for cost before a spawn: that is `ship.budget` (see [Cost](../cost.md)).

## What happens

1. [`project-check.py`](../scripts/project-check.md) runs first. If the project is behind the plugin, its lines are printed and the lane goes on.
2. [`retro.py`](../scripts/retro.md) reads the project's sessions and git history and prints JSON. It writes nothing. [`usage.py`](../scripts/usage.md) adds what the ship workers cost per change and the heaviest 5-hour window per day, because `retro.py` reads only the main sessions, and with `--roles` where the whole price went: the main thread by lane, workers, reviewers, and what one archived change cost with its share of the main thread. [`forecast.py`](../scripts/forecast.md) `calibrate` adds how far the forecasts were from the actual costs: the share inside the range, bias and mean absolute error, per size and model, and the categories of the differences with their reasons. With `--all` when you ask about every project.
3. The router runs (as in [`route`](route.md)), and the Inbox rows are counted per Kind and Status from the mirror.
4. The numbers are compared with the previous report in the output folder, if there is one.
5. The report is written in the project's language.

The commands it runs:

```sh
python3 -I scripts/retro.py --repo <project> --since <date> --samples 3
python3 -I scripts/usage.py --repo <project> --since <date>
python3 -I scripts/usage.py --roles --repo <project> --since <date>
python3 -I scripts/forecast.py calibrate
```

## Arguments

| Argument | Meaning |
|---|---|
| `--since YYYY-MM-DD` | Start of the period. Default: the date of the newest report in the output folder, so reports do not overlap. |
| `--out DIR` | Where the report goes. Default: `docs/delivery-retro/` in the project. |

## The report

- A one-paragraph verdict with numbers.
- A metrics table, with the previous report's values beside them: cycle time, stream failures, the share of design-gate stops, the doc's share of tool output, refusals, commits outside the pipeline, prompt patterns (complaints about freezes, "no spec", "skip the tests", "deploy").
- What works and what does not, each with its number and evidence.
- A **Forecast** section: the forecasts' bias and error now and before, and the categories of differences that keep coming back, each with what would prevent it (a brief line, a Size rule, a check, a split). See [Cost](../cost.md#calibration).
- Recommendations for the plugin, ranked by benefit and effort, each naming the file to change.

Prompt samples are paraphrased, never quoted when they are profane. No personal data: no accounts, ids or crash dumps. In chat you get the file path and the three biggest findings.

## Related

- [Cost](../cost.md): what `usage.py` measures and how `ship.budget` uses it.
- [`retro.py`](../scripts/retro.md), [`usage.py`](../scripts/usage.md), [`forecast.py`](../scripts/forecast.md): the scripts behind this lane.
- [`upgrade`](upgrade.md): when the retro says the project is behind the plugin.
