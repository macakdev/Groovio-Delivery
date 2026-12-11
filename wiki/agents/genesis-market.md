# genesis-market

> Researches the market and the demand for a product idea that does not exist yet, from public evidence only: competitors and their prices, table stakes, what the platform and AI assistants already give away, and a demand map of outcomes with graded evidence. Writes `market.md`.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 4, in one message with the three other researchers. Not spawned with `--no-market`: the lane then says that demand was not researched. |
| Model | `sonnet` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `WebSearch`, `WebFetch`, `Bash`, `Write` |
| Gets | `intake` (`intake.md`: the idea, who uses it, who pays, platforms, constraints, what exists), `out` (where to write `market.md`), `lang`, `repo` (only for scratch files, in `<dir of out>/market/`) |
| Writes | `market.md` at `out`, and its scratch files (pulled reviews, the scripts that classify them) in `<dir of out>/market/`, all in the genesis run folder inside the git directory |
| Source | [`agents/genesis-market.md`](../../agents/genesis-market.md) |

## Why a separate agent

The four researchers of a genesis run work side by side, each in a fresh context with only the intake. None of them sees the doc, the other researchers' files or the lane's reasoning, so the market is looked at before anyone is attached to a stack or a screen. Its file goes to the synthesis and, unchanged, to [`genesis-critic`](genesis-critic.md) as evidence.

## What it does

15–30 searches, findings written as it goes:

1. **Competitors.** 3–6 direct ones and the closest substitute (a spreadsheet, a general tool), each as `Product | Model | Price | Free | Paid unlocks | Value metric | Source`. Table stakes: what every one of them has and users complain about when it is missing.
2. **Absorption.** What the operating system, the platform's own apps and general AI assistants already do for free, and how close that is to the idea.
3. **Signals for the category, not for the idea.** Low-star reviews of the strongest competitors, pulled with a script into `<dir of out>/market/` and classified in code (feature request, missing or broken, pricing complaint, praise), never by eye; public forums and boards; what competitors shipped, gated or removed; workarounds people pay for or maintain. Search popularity is relative and coarse, never a count.
4. **Outcomes, not solutions.** Each signal is rewritten as an outcome without a solution ("plan a week of meals in ten minutes", not "an AI meal planner"), duplicates merged, only independent sources counted.
5. **Evidence graded** on the same ladder as [`business-analyst`](../skills/business-analyst.md):

| Level | Evidence |
|---|---|
| L1 | Money already moves for it |
| L2 | A costly workaround in use |
| L3 | The same complaint across several competitors |
| L4 | A competitor invested (`[commercial bias]`) |
| L5 | Search or votes (coarse) |
| L6 | Isolated posts |
| L7 | Reasoning or personas (`[hypothesis]`) |

6. **Scored.** Importance and Satisfaction 1–10 as proxies from the evidence; Opportunity = Importance + max(Importance − Satisfaction, 0); the lever each outcome moves (acquisition, activation, conversion, retention, price).
7. **Who pays and how much.** The paying segment's job, the access model that fits the category (one-time; subscription only with ongoing value; freemium only with a reason), the price band competitors set, and the AI cost per active user when the idea leans on a model.

## Boundaries

- It never invents a number, a competitor, a review, a quote or a URL. A claim it could not source is `[unverified]` or left out.
- Every claim carries a tag: `[source: URL, date]`, `[review: store, stars, date]`, `[commercial bias]`, `[hypothesis]`, `[unverified]`.
- It writes only `out` and its scratch folder.

## Output

`market.md`, in the project's language with English technical terms:

```
# Market — <idea> <date>
## TL;DR — is there a market, for whom, at what price; the one risk
## Competitors — table; table stakes; absorption
## Demand map — D-ID | Outcome | Highest level | Independent sources | Importance | Satisfaction | Opportunity | Lever | Sources
## Paying segment and price — job, access model, price band, AI cost
## What this means for phase 1 — the 3–5 outcomes phase 1 must serve, and what is parity only
## Sources — every URL with the date opened
```

Its final message is three lines: whether there is a market, the paying segment, and the strongest outcome with its evidence level. The demand map later goes into Product › Discovery.

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it.
- [`genesis-scope`](genesis-scope.md), [`genesis-architect`](genesis-architect.md), [`genesis-design`](genesis-design.md): the researchers beside it.
- [`genesis-critic`](genesis-critic.md): opens the sources behind the claims phase 1 rests on.
- [`ba-critic`](ba-critic.md) and [`business-analyst`](../skills/business-analyst.md): the same evidence ladder for a product that exists.
