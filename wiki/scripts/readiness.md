# readiness.py

> The deterministic half of [`readiness`](../skills/readiness.md): what a wave would stop on, change by change, and the wave-level answers kept for `/ship-wave`.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`readiness`](../skills/readiness.md) lane (`audit`, `record`), the [`ship`](../skills/ship.md) integrator (`check`, before a wave) |
| Reads | The doc snapshot (Tracker, Briefs, Requirements, Map, Decisions, Design) through [`mirror.py`](mirror.md), [`route.py`](route.md) and [`pack.py`](pack.md); `openspec/config.yaml`; the forecast through [`forecast.py`](forecast.md) |
| Writes | `record`: `<git common dir>/groovio/readiness.json`. Otherwise nothing. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Readiness`, `Genesis`) |
| Source | [`scripts/readiness.py`](../../scripts/readiness.py) |

## Usage

```sh
python3 -I scripts/readiness.py [audit] [<change-id> …] [--parallel N] [--json] [--repo DIR]
python3 -I scripts/readiness.py record --wave ID[,ID…] [--focus now|later|skip] [--budget USD] [--repo DIR]
python3 -I scripts/readiness.py check [<change-id> …] [--repo DIR]
```

## audit

Every change in state `proposed` (or the ones named), each with a status (its worst finding) and its findings:

| Level | Found when |
|---|---|
| `blocked` | a dependency that is neither in the Tracker nor archived; a board that is not drawn |
| `question` | an open `decision` Inbox row names it; a cited AD is only `proposed`; the Verification line names V3 or V4 without "after archive" |
| `fix` | no brief; a brief without Scope, Out of scope, Done when, Verification or Size; fewer than 2 or more than 5 acceptance criteria |
| `risk` | a visible change while `ship.ui.run` is not set; size L |
| `waits` | its dependencies are in the Tracker and not archived yet |

Then the wave: the router's parallel set, the hooks with `focus: true`, open `review` and `verify` rows against `ship.review_limit` (default 8), and the forecast totals from `forecast.py` (dollars, range, tokens, rounds, 5-hour windows, hours). `overBudget` when the total is over `ship.budget`.

```
add-export: question · M · sonnet · visible · $3.00 · 11.7M tok (priors)
  fix: the brief has no "Size" line
  question: AD-02 is only proposed, and the brief stands on it
  risk: visible (it names boards) and ship.ui.run is not set: no screenshots, the evidence step stops
add-themes: blocked · M · sonnet · visible · $3.00 · 11.7M tok (priors)
  blocked: board Settings.Themes is not drawn (/design add-themes, or the user decides "no board")
wave: add-export ∥ add-sync
open review and verify rows: 1 of 8
forecast: 3 changes ≈ $8.50 ($5.53–12.75) · 33.2M tok · 2 rounds
```

## record and check

`record` keeps the answers the user gave in the readiness sitting for the whole wave: the `focus` answer and a 5-hour cap (`--budget`: USD per rolling 5 hours for the whole account, which [`ship`](../skills/ship.md) uses instead of `ship.budget` for this wave). It stores them with a fingerprint of the wave's briefs and Tracker rows. The fingerprint leaves out state, commit, date, forecast and actual, so the claim does not change it.

`check` prints those answers as JSON while the fingerprint of the same changes still matches and the record is younger than 7 days. Otherwise it prints `stale: <why>` and exits 3, and [`ship`](../skills/ship.md) asks again.

## Exit codes

0; 2 no Tracker in the snapshot, or `record` without known change-ids; 3 `check` found no valid record.
