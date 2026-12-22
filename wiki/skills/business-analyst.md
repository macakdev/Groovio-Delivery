# business-analyst

> Looks at an existing product from the business side: what it has, what people in its category want and pay for, what to keep, cut, gate or add. A fresh critic attacks the draft, and at most 7 proposals reach you as decisions. It proposes; it never builds.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:business-analyst [audit \| portfolio \| focus <question> \| demand \| re-audit] [--data <file…>]`, or ask "do a business analysis", "what of this can we sell?", "what goes into Pro?", "which apps should I keep?" |
| Starts on its own | Yes, from those phrases. |
| Reads | The product doc through the snapshot (Map, Product and its sub-tabs, Requirements, Decisions, Design, Tracker, Journal, and Monetization, Go-to-market and Analytics when they exist), `openspec/specs/`, the code (through an `Explore` subagent), the public web, data files you give it |
| Writes | Only the Product › Business analysis sub-tab (its predecessor moves to Journal), Inbox `decision` rows `BA-NN: …`, one Map › ID glossary row on the first run. Never code, `openspec/` or a `canonical` tab. With a Markdown doc it commits those doc files on the base branch and never pushes. |
| Source | [`skills/business-analyst/SKILL.md`](../../skills/business-analyst/SKILL.md) |

## When to use it

- You want to know which features are worth selling, keeping, cutting or putting behind a paywall.
- You built features for yourself and wonder whether others would use them.
- You want a demand map of a category before a redesign or a new version (`demand`).
- You have one narrow question, such as "should export be paid?" (`focus`).
- You have several apps and want to know which ones to keep investing in (`portfolio`).
- A previous report exists and you want the delta and the status of accepted proposals (`re-audit`).

Not for a brand-new idea without a product: that is [`genesis`](genesis.md). Not for what to ship next: use [`route`](route.md). Not for answering decisions that already wait: use [`decide`](decide.md).

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. An outdated project stops the lane and asks as [`upgrade`](upgrade.md) describes. A doc without the Inbox Kind column stops it with a pointer to [`doc-migrate`](doc-migrate.md). The run gets a working folder inside the git directory (`groovio/ba/<date>/`), which is never committed.
2. At most two questions: the business outcome and who pays, and which features only you use. "Just go" is fine; the assumptions are listed at the top of the report.
3. It reads the doc, the specs and the code, processes the data files you supplied with Python (aggregates only, no personal data), and searches the web for competitors, reviews and workarounds. Every finding goes into an evidence file with a tag and a source.
4. It builds a demand map (outcomes written without a solution, graded by how strong the evidence is), an inventory of your features, a verdict per feature (KEEP, IMPROVE, GENERALIZE, GATE, UNGATE, MERGE, ISOLATE, SUNSET, ADD), packaging and price.
5. The [`ba-critic`](../agents/ba-critic.md) agent attacks the draft in a fresh context. It sees the draft and the evidence, never the analyst's reasoning. What holds is applied; what is rejected is listed in the report with a reason. A blocker is never left open quietly. If the critic says the draft does not hold and the draft cannot fix it, you are asked before anything is written to the doc.
6. The report is written to the doc, with one Inbox `decision` row per proposal, written through [`doc-ops.py`](../scripts/doc-ops.md).

The full procedure, the evidence ladder, the scoring rules and the report skeleton are in the [SKILL.md](../../skills/business-analyst/SKILL.md).

## Arguments

| Argument | Meaning |
|---|---|
| `audit` | Default. One product: full report, proposals, Inbox rows. |
| `demand` | Only the demand map, mapped to what the product covers. No proposals unless asked. |
| `focus <question>` | One feature or one question. A memo of at most 800 words and at most one proposal. |
| `portfolio` | Several products: a scorecard and a verdict per product (INVEST, MAINTAIN, HARVEST, PERSONAL, SUNSET). Written to a separate Claude Doc, never into the product docs. |
| `re-audit` | Delta against the previous report, and how accepted proposals did against their success metrics. |
| `--data <file…>` | Your own data: store and subscription exports, analytics, reviews, survey results. Copied into the run folder untouched. |

## What you get

- In chat: the verdict on the product in one line, the top 3 proposals, the biggest risk, the critic's verdict with its blockers and what happened to each, the Inbox ids written, and `/decide` as the next step.
- In the doc: the Business analysis report, in the project's language. Each proposal `BA-NN` has a `yaml` handoff block (verb, requirement, acceptance criteria, size, confidence, success metric, rollback, evidence).
- Rules it keeps: at most 7 active proposals per run and at most 3 of them ADD; at least one cut, merge or isolate candidate, or a reason why there is none; a feature only you use defaults to ISOLATE, never SUNSET; nothing is taken from existing users without grandfathering.

## After you decide

[`/decide`](decide.md) offers each `BA-NN` row with Accept, Accept with changes, Reject and Not yet. An accepted proposal becomes a requirement, a brief (its Size line from the handoff block's `size`), a Tracker row and an Inbox `change` row through [`doc-sync`](doc-sync.md). Only then can [`ship-change`](ship-change.md) build it. A rejected one is not proposed again by `re-audit` without new evidence.

## Related

- [`ba-critic`](../agents/ba-critic.md): the critic and its `critique.md`.
- [`genesis`](genesis.md): the same research for a product that does not exist yet.
- [`decide`](decide.md), [`doc-sync`](doc-sync.md): how a proposal reaches code.
- [Product doc](../product-doc.md): Product, Inbox and Journal.
- [Gates and review](../gates-and-review.md): why fresh contexts review work.
