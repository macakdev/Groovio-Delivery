# Cost

> What a change costs in model usage, how the plugin measures it, and the two levers it gives you: which model a worker runs on, and a budget checked before every spawn.

## Where the money goes

In a wave, the [`ship-worker`](agents/ship-worker.md) subagents are most of the spend. Two decisions keep them cheap:

- **Two workers per change.** The first proposes and stops; a fresh one applies. The proposing context never grows into the build.
- **The expensive model only where it pays.** Workers run on `ship.models.default` (default `sonnet`). `ship.models.heavy` (default `opus`) is kept for a `spike-*` change, a protocol, file-format or journal change, or a performance budget. A new package or dependency does not qualify, and neither does "it feels big". The rule lives in the [`ship`](skills/ship.md) skill.

The reviewer runs on `ship.models.review` when set, else the session's model. [`ba-critic`](agents/ba-critic.md) always runs on opus.

## Measuring

[`usage.py`](scripts/usage.md) reads Claude Code's own session transcripts and prints:

- per change: its ship workers, their models, calls, the context the last one ended with, and the price;
- per day: the total and the heaviest 5-hour window, across every session of the project.

```sh
python3 -I scripts/usage.py --repo <project> --since 2026-11-01
```

Read the numbers for what they are:

- **usd** is the price the same work would have at API rates, as Claude Code itself computes it for a session, spread over the session's calls. It is not your bill, and on a subscription it is not what counts against your limits.
- **weight** compares runs with each other (before and after a plugin change) in units of one opus input token; it is not money.
- Per change it counts **the workers only**. The integrator's main session, design, decisions and later fixes are in the daily totals but not in the change's row.
- It reads transcripts, so it knows only what Claude Code still keeps on disk.

[`delivery-retro`](skills/delivery-retro.md) runs it next to [`retro.py`](scripts/retro.md) for a full retrospective.

## A budget

Set `ship.budget` to a number of USD at API price per 5 hours:

```yaml
ship:
  budget: 150
```

Before every worker spawn, the integrator runs `usage.py --window --budget 150`. The window counts **every session of your account**, not only this project, because usage limits are per account. Under the budget, the worker is spawned. At the budget, nothing new starts: running workers finish and are integrated, and you are asked to wait for the window to roll on, continue over the budget for this wave, or stop. Without the key there is no check.

## Context is cost too

Reading the doc costs about 2k characters of context through the snapshot and scripts, where reading tabs directly cost 200–400k. A Claude Doc export costs the context about 300 characters, whatever the tab's size. A worker builds from a 5–9 kB context pack instead of reading the doc.
