# usage.py

> What a project's work costs, read from Claude Code's own transcripts: per change (the ship workers only) and per day (every session of the project). With `--window --budget` it is the budget check the integrator runs before every worker it spawns.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`ship`](../skills/ship.md) integrator (`--window --budget` before each spawn, with `ship.budget`); the [`delivery-retro`](../skills/delivery-retro.md) lane (per change and per day); you, after a wave (README › FAQ) |
| Reads | Claude Code's transcripts under `~/.claude/projects/` (or `--projects-dir`): the main sessions `<session>.jsonl` and their subagents `<session>/subagents/*.jsonl` with `*.meta.json` |
| Writes | Nothing |
| Tests | [`tests/test_usage.py`](../../tests/test_usage.py) |
| Source | [`scripts/usage.py`](../../scripts/usage.py) |

## Usage

```sh
python3 -I scripts/usage.py [--repo DIR] [--since YYYY-MM-DD] [--projects-dir DIR] [--json]
python3 -I scripts/usage.py --window [HOURS] [--budget USD] [--projects-dir DIR]
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: the current directory. |
| `--since YYYY-MM-DD` | Only calls from this day on. Default: 14 days ago. |
| `--projects-dir DIR` | Where the transcripts are. Default: `~/.claude/projects`. |
| `--json` | Machine-readable output instead of the tables. |
| `--window [HOURS]` | Only the last HOURS (default 5), **every project of the account**; one line. `--repo` and `--since` are not used. |
| `--budget USD` | With `--window`: compare with this amount at API price; exit 1 when it is reached. Ignored without `--window`; `0` means no check. |

## What it counts

Each API call is counted once, though a transcript writes one call on several lines.

**Weight** approximates the API price in units of one Opus input token:

| | Multiplier |
|---|---|
| Model | Opus 1, Fable 1, Sonnet 0.6, Haiku 0.2; a synthetic message 0; any other model 1 |
| Input token | 1 |
| Cache write | 1.25 (2 with the 1-hour cache) |
| Cache read | 0.1 |
| Output token | 5 |

How a subscription counts usage is not published. Compare weights with each other (before and after a plugin change), not with a bill.

**usd** is Claude Code's own API price of a session: the `totalCostUSD` of the session's `cost-state` lines in the main transcript (subagents included; the script takes the highest, as the value only grows), spread over that session's calls by weight. It is what the same work would cost on the API. It is **not a bill**. A session without a `cost-state` line counts as $0.

## What it covers, and what it does not

- **Per change:** only subagents whose `agentType` ends in `ship-worker`. The change id is the second word of the worker's description (`ship <id>` or `ship <id> apply`; anything else is `?`). Per change: the number of workers, their models, the calls, the context a worker ended with (the largest, when a change had several workers) and the weight and usd.
- **Not counted per change:** the main session, that is the integrator's own work on the change (rebase, checks, integration, doc writes), and the [`ship-reviewer`](../agents/ship-reviewer.md) and other agents. The per-change numbers are the workers' cost, not the full cost of a change.
- **Per day:** every session of the project, main sessions and all their subagents, including sessions started in its worktrees (transcript folders `<project>--…`). The folder is named after the project's path as given or as resolved through a symlink; both are read. Each day has its weight, its usd and the heaviest 5-hour window (weight) that ends on that day. Days are local time.
- **`--window`:** every session of every project under the projects folder, because the usage limit is per account. Only sessions with a file written inside the window are read.

## The budget check

With `ship.budget` set (USD at API price per 5 hours, the whole account), the integrator runs before each spawn, propose or apply:

```sh
python3 -I scripts/usage.py --window --budget 150
```

Exit 0: spawn. Exit 1: spawn nothing more. Running workers finish and are integrated, then you are asked: wait and continue later (the window rolls on), continue over the budget for this wave, or stop the wave here. Without `ship.budget` there is no check. "Reached" means at or over the amount.

## Output

From the test fixture (one change with an Opus propose worker and a Sonnet apply worker):

```
since 2026-11-15; weight in millions, usd = API price by Claude Code (see --help)
change                              workers models          calls  end ctx  weight     usd
add-x                                     2 opus×1 sonnet×1     3    100k     4.1    41.0
1 changes, average 4.1 weight, $41.0 per change
day         weight  peak 5h     usd
2026-11-20     4.1      4.1    41.0
```

No workers in the period prints `no ship workers in this period`.

`--window`:

```
window 5 h: $4.0, weight 4.0M
window 5 h: $4.0 of $10 budget (40 %) — ok
```

With `--json`: `{"since": …, "changes": {"<id>": {"workers", "models", "calls", "endctx", "w", "usd"}}, "days": {"<date>": {"weight", "peak5h", "usd"}}}`.

## Exit codes

0, except with `--window --budget` at or over the budget: 1.

## Related

- [What it costs](../cost.md): how to read these numbers and set `ship.budget`.
- [`retro.py`](retro.md): the rest of the retrospective metrics (it reads only the main sessions).
- [`ship`](../skills/ship.md): the model rule for workers and the budget step.
