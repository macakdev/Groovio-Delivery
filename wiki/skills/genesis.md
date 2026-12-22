# genesis

> Defines a whole new product from an idea in one run, up to a first phase that is ready to build: business intake, four researchers in parallel, a synthesis, a fresh critic, one checkpoint with you, the product doc and its decisions written and committed before anything is planned or built, an architecture gate, the project skeleton with its check command, a planner that cuts the first phase from the doc into changes with briefs, a forecast of what building it costs, and a readiness audit.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:genesis [--from <file …>] [--no-market] [--lang <code>] [--doc <folder>\|claude-doc] [--resume <run>] [--dry-run]`, or say "new app", "let's start a new product", "define the product from scratch", "plan the whole first version" |
| Starts on its own | Yes, from those phrases. |
| Reads | Your answers and files, the repository, the public web (market, libraries) |
| Writes | The project setup (as [`init`](init.md)), the skeleton you choose, the whole product doc of the first phase, the Tracker with a brief and a forecast per change; local commits on the base branch. The research stays in a run folder inside the git directory, never committed. Never pushes. |
| Source | [`skills/genesis/SKILL.md`](../../skills/genesis/SKILL.md) |

## When to use it

- You start a new app or product and want it defined before anything is built: requirements, architecture, design and a plan.
- You want to know up front what building the first phase will cost.

Not for an existing product: [`business-analyst`](business-analyst.md) analyses one, and capturing a feature ([`doc-sync`](doc-sync.md)) adds one. Not for only installing the plugin in a repository: that is [`init`](init.md).

## What happens

```
idea → 1 intake → 2 four researchers (parallel) → 3 synthesis → 4 critic → 5 checkpoint with you
     → 6 doc: the definition (commit) → 7 architecture gate → 8 skeleton + ship.ci
     → 9 planner (reads the doc) → 10 plan check + forecast → 11 doc: Tracker, Briefs, Map (commit)
     → 12 readiness, report → /ship-wave
```

The doc comes first. Requirements and decisions are in the doc and committed before a skeleton is generated, a change is planned or a line of code is written, and the plan is held to the doc, never to the draft.

1. **Intake.** One round of questions: what it is, who uses it and who pays, platforms and hard constraints, what exists already. Language, doc backend and a Design canvas are asked as `init` asks them; nothing is set up yet.
2. **Discovery in parallel.** Four agents, each with only the intake: [`genesis-market`](../agents/genesis-market.md) (competitors, prices, a demand map with graded evidence; off with `--no-market`), [`genesis-scope`](../agents/genesis-scope.md) (requirements with checkable criteria, the smallest first phase, non-goals, what exists already), [`genesis-architect`](../agents/genesis-architect.md) (stacks with trade-offs, the architecture, decisions with what each blocks, how the skeleton is made and its check command), [`genesis-design`](../agents/genesis-design.md) (screens as `Screen.State` boards, flows, principles, which boards must be drawn first).
3. **Synthesis.** The main thread merges the four into one draft.
4. **Critic.** [`genesis-critic`](../agents/genesis-critic.md) attacks the draft in a fresh context: a first phase that is too big, criteria nobody can check, unsupported demand, decisions taken for you.
5. **Checkpoint.** The one long stop: the product, the first phase, the stack and the risks in at most 25 lines, then your choices on [one page](../scripts/decisions.md#the-page), an architecture drawn as boxes: stack and skeleton, the cut of the first phase, and every structural decision still open (stack, skeleton, data format, the way of testing).
6. **The doc: the definition.** The doc is set up like [`init`](init.md) does it (without the check keys yet). Requirements, Decisions and Design › Screens are rendered from `definition.json` by [`genesis.py render`](../scripts/genesis.md); Product, Architecture, Principles, Roadmap, Protocol, Product › Discovery, the tab registry and one Inbox `decision` row per open question are written from the draft. One commit: `doc: genesis <date> (definition)`.
7. **Architecture gate.** [`genesis.py gate`](../scripts/genesis.md) prints every decision with its state, what it blocks and its Inbox row. Each one must be `accepted` or `rejected`, or `proposed` with an open `decision` row that says what it blocks. A decision about the stack, the skeleton, the data format or the way of testing cannot stay `proposed`: you decide it here, and the answers go into the doc (`doc: genesis <date> (decisions)`). A decision a spike will settle stays `proposed` with its row, and the spike becomes a change the dependent changes wait for.
8. **Skeleton, check keys and check.** The skeleton is made the way the accepted decisions say: a template skill or the stack's own generator. A template that makes its own folder hands over: the run folder and a Markdown doc are copied there, and you open a session there and say `/groovio-delivery:genesis --resume <run>`. The skeleton's `ship:` keys (`ci`, `ci_task`, `ui.run`, `heavy`) are added to the block; `ship.ci` must be green on the bare skeleton.
9. **Plan from the doc.** [`genesis.py read-doc`](../scripts/genesis.md) gives the planner Requirements, Decisions and Screens as the doc holds them. [`genesis-planner`](../agents/genesis-planner.md) cuts the first phase into changes: one capability each, S/M/L, complete briefs, few dependencies. It copies the requirements and decisions; what it finds wrong in them it reports instead of changing.
10. **Plan check and forecast.** [`genesis.py check-plan`](../scripts/genesis.md) validates the plan and holds it to the doc (same requirements, criteria, decisions and states, same boards; no change on a rejected decision or on an open one without its spike). Problems the planner found in the criteria are settled in one edit of the doc. [`forecast.py estimate --plan`](../scripts/forecast.md) prices each change and the whole phase in dollars and tokens, with the critical path, the rounds of a wave and the 5-hour windows at `ship.budget`.
11. **The doc: delivery.** The Tracker and Briefs are rendered from the plan, Requirements and Decisions again with their change-ids; one Inbox `change` row per change and a Journal entry. One commit: `doc: genesis <date> (delivery)`.
12. **Readiness and report.** The [`readiness`](readiness.md) lane runs on the new Tracker, so the first wave does not stop on questions.

## Arguments

| Argument | Meaning |
|---|---|
| `--from <file …>` | Notes, a brief or a pitch to start from; copied into the run folder untouched. |
| `--no-market` | No market research; the report says demand was not researched. |
| `--lang <code>`, `--doc <folder>\|claude-doc` | Answers the setup questions up front. |
| `--resume <run>` | Continue a run where it stopped: after the definition (step 6), at the architecture gate (7), after a generator made a new folder (8), or at the delivery part of the doc (11). |
| `--dry-run` | Research, synthesis, critic, checkpoint, `definition.json`, the gate on it, plan and forecast in the run folder; no setup, no skeleton, no doc, no commit. |

## Output

```
## Genesis: <product>
**Product:** <one sentence> · **Paying segment:** <who, how>
**Phase 1:** <n> requirements · <n> changes · critical path <n> steps: <ids>
**Stack:** <stack> · skeleton <how> · check `<ship.ci>` green
**Forecast:** $<usd> ($<low>–<high>) · <tokens>M tok · <rounds> rounds at --parallel <N> · <windows> window(s) of $<budget>
**Decided now:** <n> AD accepted, <n> rejected · **Open:** <n> decision rows (/decide), each with what it blocks
**Before the first wave:** <boards to draw (/design ahead) | nothing>
**Next:** `/clear`, then `/groovio-delivery:ship-wave --parallel <N> --until-empty`
```

## Related

- [`readiness`](readiness.md), the last step of genesis and the step before any wave.
- [What it costs](../cost.md): how the forecast is made and calibrated.
- [Product doc](../product-doc.md): the structure genesis fills.
