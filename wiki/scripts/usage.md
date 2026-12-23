# usage.py

> What a project's work costs, read from Claude Code's own transcripts: per change (its ship workers, with its reviewers beside them) and per day (every session of the project). With `--change` it is the actual cost of one change, workers and reviewers or the session that built it inline. With `--window --budget` it is the budget check the integrator runs before every worker it spawns.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`ship`](../skills/ship.md) integrator (`--window --budget` before each spawn, with `ship.budget`); [`forecast.py`](forecast.md) `actual`, which imports its `--change` measurement for the `## Cost` section; the [`delivery-retro`](../skills/delivery-retro.md) lane (per change and per day); you, after a wave (README › FAQ) |
| Reads | Claude Code's transcripts under `~/.claude/projects/` (or `--projects-dir`): the main sessions `<session>.jsonl` and their subagents `<session>/subagents/*.jsonl` with `*.meta.json`. With `--change`, also the project's `git log`. |
| Writes | Nothing |
| Tests | [`tests/test_usage.py`](../../tests/test_usage.py) |
| Source | [`scripts/usage.py`](../../scripts/usage.py) |

## Usage

```sh
python3 -I scripts/usage.py [--repo DIR] [--since YYYY-MM-DD] [--projects-dir DIR] [--json]
python3 -I scripts/usage.py --window [HOURS] [--budget USD] [--projects-dir DIR]
python3 -I scripts/usage.py --change <change-id> [--repo DIR] [--projects-dir DIR] [--json]
python3 -I scripts/usage.py --roles [--repo DIR] [--since YYYY-MM-DD] [--projects-dir DIR] [--json]
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: the current directory. |
| `--since YYYY-MM-DD` | Only calls from this day on. Default: 14 days ago. |
| `--projects-dir DIR` | Where the transcripts are. Default: `~/.claude/projects`. |
| `--json` | Machine-readable output instead of the tables. |
| `--window [HOURS]` | Only the last HOURS (default 5), **every project of the account**; one line. `--repo` and `--since` are not used. |
| `--budget USD` | With `--window`: compare with this amount at API price; exit 1 when it is reached. Ignored without `--window`; `0` means no check. |
| `--change ID` | What one change cost so far, over its whole history (`--since` is not used): its workers and reviewers, or, for a change built inline, the main sessions that worked on it. One line, or one JSON object with `--json`. |
| `--roles` | Where the whole price of the project's sessions went since `--since`: the main thread by lane, workers, reviewers and other agents, and what one archived change cost. |

## What it counts

Each API call is counted once, though a transcript writes one call on several lines.

**Weight** is the list price of a call, in units of one input token of the current Opus ($4 per million). USD per million tokens (list prices of December 2026, the table `PRICES` in the script):

| Model | Input | Output | Cache read |
|---|---|---|---|
| Opus 5.5, 5.6 and newer | 4 | 20 | 0.20 |
| Opus 4.x, 5 | 5 | 25 | 0.50 |
| Sonnet 5.5, 5.6 and newer | 2 | 10 | 0.10 |
| Sonnet 5 | 2 | 10 | 0.20 |
| Sonnet 4.x | 3 | 15 | 0.30 |
| Fable 5.2 and newer | 8 | 40 | 0.20 |
| Fable 5.1 | 10 | 50 | 0.25 |
| Fable 5 | 10 | 50 | 1.00 |
| Haiku 5.5 and newer | 0.10 | 0.50 | 0.01 (all three ×5 for a prompt over 100k tokens) |
| Haiku 4.x | 1 | 5 | 0.10 |

A cache write costs 1.25 × input, or 2 × with the 1-hour cache. A synthetic message counts 0, a model the table does not know counts as the current Opus. Weights printed before version 1.2.0 used rougher multipliers (Sonnet 0.6, a cache read 0.1) and cannot be compared with these.

How a subscription counts usage is not published. Compare weights with each other (before and after a plugin change), not with a bill.

**usd** is Claude Code's own API price of a session: the `totalCostUSD` of the session's `cost-state` lines in the main transcript (subagents included; the script takes the highest, as the value only grows), spread over that session's calls by weight. It is what the same work would cost on the API. It is **not a bill**.

A session without a `cost-state` line (one still running, or cut off) is priced at the median USD per weight unit of the project's other sessions (those with more than 100k weight), else at `FALLBACK_RATE`: $4.16 per million weight, the list price times 1.04, the median of what 194 sessions of December 2026 cost against it (p10 1.00, p90 1.24). A change priced this way is marked `est` (`usdEstimated` with `--change`). `--window` prices such sessions the same way, with the median of the sessions it reads.

**tok** is the raw token count of a call: input, cache write, cache read and output added up. Most of it is cache reads, so it says little about price; it is what a usage limit sees.

## What it covers, and what it does not

- **Per change, workers:** subagents whose `agentType` ends in `ship-worker`. The change id is the second word of the worker's description (`ship <id>` or `ship <id> apply`; anything else is `?`). Per change: the number of workers, their models, the calls, the context a worker ended with (the largest, when a change had several workers), the weight, usd and tok. Only changes with at least one worker are listed.
- **Per change, reviewers:** subagents whose `agentType` ends in `ship-reviewer` and whose description is `review <id>` (how [`ship-change`](../skills/ship-change.md) and the [`ship`](../skills/ship.md) integrator spawn them) or names a change of the project anywhere (`Re-review add-export`). They are counted for that change under `review` in the JSON, beside the workers; the table shows the workers only. `--change` adds them to the total.
- **Not counted per change:** the integrator's main session (rebase, checks, integration, doc writes) and other agents. In a wave, the per-change numbers are the cost of the workers and reviewers, not of the integrator's work on the change.
- **`--change`, a change with workers** (`mode: wave`): its workers and reviewers, nothing else.
- **`--change`, a change built inline** (`mode: inline`): a change without workers was built in a main session by [`ship-change`](../skills/ship-change.md). Its calls are those of the project's main transcripts between the claim commit (`chore: doc-pull … <id>`, else the first `<id>: …` commit) and the `<id>: archive` commit (else now), in sessions that name the change-id inside that window, plus its reviewer (`review <id>`), which is a subagent and counted as above. Another session of the same project working on the same change in that window counts too. A change with neither is `mode: none`, at $0.
- **`--roles`:** every call belongs to exactly one role, so the roles add up to the price of the sessions. A main-thread call belongs to the lane started last before it in its session (typed, or loaded as a skill). `doc-sync`, `ship`, `project-docs` and `doc-push` do not start one, because lanes load them on their way. Work after a lane has ended, in the same session, still counts for it; before the first lane it is `none`. The price of an archived change is the workers and reviewers, then the same with the main thread of `ship-change` and `ship-wave`, over the folders of `openspec/changes/archive` dated in the period. Judge a saving by the second number: work moved from a worker into the main thread makes the first one smaller and nothing cheaper.
- **Per day:** every session of the project, main sessions and all their subagents, including sessions started in its worktrees (transcript folders `<project>--…`). The folder is named after the project's path as given or as resolved through a symlink; both are read. Each day has its weight, its usd and the heaviest 5-hour window (weight) that ends on that day. Days are local time.
- **`--window`:** every session of every project under the projects folder, because the usage limit is per account. Only sessions with a file written inside the window are read.

## The budget check

With `ship.budget` set (USD at API price per 5 hours, the whole account), the integrator runs before each spawn, propose or apply:

```sh
python3 -I scripts/usage.py --window --budget 150
```

Exit 0: spawn. Exit 1: spawn nothing more. Running workers finish and are integrated, then you are asked: wait and continue later (the window rolls on), continue over the budget for this wave, or stop the wave here. Without `ship.budget` there is no check. "Reached" means at or over the amount.

## Output

From the test fixture (one change with an Opus propose worker and a Sonnet apply worker, and a reviewer the table leaves out):

```
since 2026-11-15; weight in millions, usd = API price by Claude Code (see --help)
change                              workers models          calls  end ctx  weight     usd
add-x                                     2 opus×1 sonnet×1     3    100k     3.1    31.0
1 changes, average 3.1 weight, $31.0 per change
day         weight  peak 5h     usd
2026-11-20     3.1      3.1    31.0
2026-11-21     0.0      0.0     0.0
```

No workers in the period prints `no ship workers in this period`.

`--window`:

```
window 5 h: $4.0, weight 4.0M
window 5 h: $4.0 of $10 budget (40 %) — ok
```

`--roles`:

```
since 2026-11-24: $94.74 at API price
main                        57.81   61 %    1482 calls
  ship-change               15.46   16 %     402 calls
  ship-wave                 11.18   12 %     418 calls
  …
workers                     26.25   28 %     937 calls
reviewers                    5.82    6 %     117 calls
other agents                 4.86    5 %      98 calls
  ba-critic                  1.66    2 %      25 calls
  …
25 changes archived: $1.28 each for workers and reviewers, $2.35 with the main thread of ship-change and ship-wave
```

With `--roles --json`: `{"since", "usd", "usdEstimated", "roles", "lanes", "agents", "archived", "perChange": {"agents", "withMainThread"} | null}`.

With `--json`: `{"since": …, "changes": {"<id>": {"workers", "models", "calls", "endctx", "w", "usd", "tok", "reviewers", "review": {"calls", "w", "usd", "tok"}, "est"}}, "days": {"<date>": {"weight", "peak5h", "usd"}}}`. `changes` holds only changes with at least one worker; `review` is what their reviewers cost; `est` is true when part of the price comes from the fallback rate.

`--change`, from the test fixtures (the same change with its reviewer; a change built inline):

```
add-x: wave · $31.01 · 11.1M tok · weight 3.1M · workers 2 (opus×1 sonnet×1) · reviewers 1 · calls 4 · end ctx 100k
add-y: inline · $1.00 · 0.0M tok · weight 0.0M · workers 0 (opus×1) · reviewers 0 · calls 2 · end ctx 0k
```

For an inline change the models in brackets are those of the main sessions, not workers.

With `--json`: `{"change", "mode": "wave" | "inline" | "none", "workers", "models", "extraWorkers", "reviewers", "calls", "endctx", "w", "usd", "tok", "window", "usdEstimated"}`. `extraWorkers` counts workers beyond the two a change normally has (a restart, a gate answered by a fresh worker). `window` is `{"start", "end"}` of an inline change (UTC), else `null`. `usdEstimated` is true when a session in it had no `cost-state` line.

## Exit codes

0, except with `--window --budget` at or over the budget: 1.

## Related

- [What it costs](../cost.md): how to read these numbers and set `ship.budget`.
- [`retro.py`](retro.md): the rest of the retrospective metrics (it reads only the main sessions).
- [`ship`](../skills/ship.md): the model rule for workers and the budget step.
- [`forecast.py`](forecast.md): `actual` compares this measurement with the frozen forecast and writes `## Cost`.
