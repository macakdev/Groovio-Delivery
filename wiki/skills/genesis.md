# genesis

> Defines a whole new product from an idea in one run, up to a first phase that is ready to build: business intake, four researchers in parallel, a synthesis, a fresh critic, one checkpoint with you, the project skeleton with its check command, a planner that cuts the first phase into changes with briefs, a forecast of what building it costs, and a readiness audit.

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
idea → intake → 4 researchers (parallel) → synthesis → critic → checkpoint with you
     → skeleton + ship.ci → planner → plan check → forecast → doc → readiness → /ship-wave
```

1. **Intake.** One round of questions: what it is, who uses it and who pays, platforms and hard constraints, what exists already. Language, doc backend and a Design canvas are asked as `init` asks them.
2. **No setup yet.** Your answers about language and doc are only recorded. The project is set up after the skeleton exists (step 6): the skeleton decides the check command, and a template may create its own folder with its own `CLAUDE.md` and `openspec/`.
3. **Discovery in parallel.** Four agents, each with only the intake: [`genesis-market`](../agents/genesis-market.md) (competitors, prices, a demand map with graded evidence; off with `--no-market`), [`genesis-scope`](../agents/genesis-scope.md) (requirements with checkable criteria, the smallest first phase, non-goals, what exists already), [`genesis-architect`](../agents/genesis-architect.md) (stacks with trade-offs, the architecture, decisions, how the skeleton is made and its check command), [`genesis-design`](../agents/genesis-design.md) (screens as `Screen.State` boards, flows, principles, which boards must be drawn first).
4. **Synthesis and critic.** The main thread merges the four into one draft. [`genesis-critic`](../agents/genesis-critic.md) attacks it in a fresh context: a first phase that is too big, criteria nobody can check, unsupported demand, decisions taken for you.
5. **Checkpoint.** The one long stop: the product, the first phase, the stack and the risks in at most 25 lines, then your choices (stack and skeleton, the cut of the first phase, open decisions).
6. **Skeleton, setup and check.** The skeleton is made the way you chose: a template skill or the stack's own generator. A template that makes its own folder hands over: open a session there and say `/groovio-delivery:genesis --resume <run>`. Then the project is set up like [`init`](init.md) does it, in that folder, with the `ship:` keys the skeleton brings (`ci`, `ci_task`, `ui.run`, `heavy`). [`init.py apply`](../scripts/init.md) merges into the template's own `CLAUDE.md` and `openspec/config.yaml`. `ship.ci` must be green on the bare skeleton.
7. **Plan.** [`genesis-planner`](../agents/genesis-planner.md) cuts the first phase into changes: one capability each, S/M/L, complete briefs, few dependencies. [`genesis.py check-plan`](../scripts/genesis.md) validates it, and the planner fixes what fails (three rounds at most).
8. **Forecast.** [`forecast.py estimate --plan`](../scripts/forecast.md) prices each change and the whole phase in dollars and tokens, with the critical path, the rounds of a wave and the 5-hour windows at `ship.budget`.
9. **The doc.** Requirements, Decisions, Screens, Tracker and Briefs are rendered by [`genesis.py render`](../scripts/genesis.md) in the project's language. Product, Architecture, Principles, Roadmap and Protocol are written from the draft, and Product › Discovery gets the research. There is one Inbox row per change and a Journal entry.
10. **Readiness.** The [`readiness`](readiness.md) lane runs on the new Tracker, so the first wave does not stop on questions.

## Arguments

| Argument | Meaning |
|---|---|
| `--from <file …>` | Notes, a brief or a pitch to start from; copied into the run folder untouched. |
| `--no-market` | No market research; the report says demand was not researched. |
| `--lang <code>`, `--doc <folder>\|claude-doc` | Answers the setup questions up front. |
| `--resume <run>` | Continue a run where it stopped (after a generator made a new folder). |
| `--dry-run` | Research, synthesis, critic, checkpoint, plan and forecast in the run folder; no setup, no skeleton, no doc, no commit. |

## Output

```
## Genesis: <product>
**Product:** <one sentence> · **Paying segment:** <who, how>
**Phase 1:** <n> requirements · <n> changes · critical path <n> steps: <ids>
**Stack:** <stack> · skeleton <how> · check `<ship.ci>` green
**Forecast:** $<usd> ($<low>–<high>) · <tokens>M tok · <rounds> rounds at --parallel <N> · <windows> window(s) of $<budget>
**Decided now:** <n> AD accepted · **Open:** <n> decision rows (/decide)
**Before the first wave:** <boards to draw (/design ahead) | nothing>
**Next:** `/clear`, then `/groovio-delivery:ship-wave --parallel <N> --until-empty`
```

## Related

- [`readiness`](readiness.md), the last step of genesis and the step before any wave.
- [What it costs](../cost.md): how the forecast is made and calibrated.
- [Product doc](../product-doc.md): the structure genesis fills.
