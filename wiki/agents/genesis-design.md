# genesis-design

> Lays out the design of a new product's first phase without drawing it: the screens as `Screen.State` boards mapped to requirements, the main flows, Design › Principles, and which boards must be drawn before building. Writes `design.md`.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 4, in one message with the three other researchers |
| Model | `sonnet` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `Bash`, `WebSearch`, `WebFetch`, `Write` |
| Gets | `intake` (`intake.md`: the idea, who uses it, platforms, what exists, such as designs or a brand), `out` (where to write `design.md`), `lang`, `repo` (may be empty; read only) |
| Writes | Only `design.md` at `out`, in the genesis run folder inside the git directory |
| Source | [`agents/genesis-design.md`](../../agents/genesis-design.md) |

## Why a separate agent

Builders and reviewers need a contract to compare screenshots against, and nothing should be drawn that the first phase does not need. This agent defines that contract from the intake alone, in parallel with the other researchers. It does not draw boards: [`design`](../skills/design.md) does that later.

## What it does

1. **Principles**, which become Design › Principles, the quality bar the reviewer checks: the platform's conventions the product keeps as the platform gives them (navigation, tab bar, sheets, alerts, dark mode, text that scales, a first run on a clean install), accessibility, and what this product never does (no dark patterns, no custom replacement of a system control without a reason the user accepts). It cites the platform's guidelines where it matters.
2. **Flows.** The first-value flow (a new user's first minutes) and the core-value flow, step by step.
3. **Screens.** Every screen state the flows need, as a board title `Screen.State` (`List.Empty`, `List.Main`, `Export.Dialog`), each with the requirements it serves (by the candidates' titles; the lane maps them to `R-NNN`), its route or place in the navigation, and one line of what it shows.
4. **What must be drawn first.** A board is needed before building when the screen is new to the product, carries a decision (layout, hierarchy, the paywall), or will be compared by a reviewer. A screen in the platform's standard form (a settings list, a system sheet) can be built with `no board`. It says which, per screen.
5. **Tokens and assets**, only when the intake gives a brand or existing designs: colours, type, spacing, icons, and where they come from.

## Boundaries

- Read only, except `out`. It draws nothing and never touches the Design canvas.

## Output

`design.md`, in the project's language:

```
# Design — <idea> <date>
## TL;DR — the screens of phase 1, how many need a board first
## Principles
## Flows — first value, core value
## Screens — Board | Requirement(s) | Route | Shows | Board first? (yes / no board)
## Tokens and assets (when given)
```

Its final message is two lines: the number of screens and of boards to draw first, and the one design decision the user should make before anything is drawn.

The boards marked "board first" stay named in the planned changes, so the router shows those changes as waiting on design until [`design`](../skills/design.md) draws them (`/groovio-delivery:design ahead`).

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it and writes Design › Principles and Screens.
- [`genesis-planner`](genesis-planner.md): puts the board titles into each visible change.
- [`ship-reviewer`](ship-reviewer.md): checks screenshots against these boards and principles.
- [Product doc](../product-doc.md): Design › Screens.
