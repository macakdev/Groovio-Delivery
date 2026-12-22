# design

> Draws 2 to 4 variants of a screen on the project's Design canvas, waits for your pick, then promotes the winner and records the decision in the doc. Drawing only: it never touches the code.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:design <Screen.State \| IN-NNN \| change-id \| text> [--variants N]` or `/groovio-delivery:design ahead`, or ask "draw 3 variants of …", "redesign …", "rework the design of …", "it looks amateurish, make it better" (often with a screenshot). Picking one ("let's go with B", "C wins") and "tidy up Explore" continue it. |
| Starts on its own | Yes, from those phrases. |
| Reads | The product doc (through the snapshot): Requirements, Decisions, Design, Tracker. For a change, its context pack. From the canvas: its page map and the boards next to this screen, never the whole canvas. |
| Writes | The Design canvas (pages Explore, Current, Archive). The doc: Design › Screens, Decisions, the Tracker row's Boards, an Inbox row. Never the code. |
| Source | [`skills/design/SKILL.md`](../../skills/design/SKILL.md) |

## When to use it

- You want screen designs for something new, or a redesign of a screen that exists.
- The router shows a change under "Waiting on design": `/groovio-delivery:design <change-id>` draws the boards it names.
- You want every missing board drawn in one batch: `/groovio-delivery:design ahead`.
- Explore is full of old variants: "tidy up Explore".

Not for building the chosen design. That is [`ship-change`](ship-change.md) for a change, or [`fix`](fix.md) for a small redesign of one screen.

The lane needs a Design canvas (a claude.ai artifact named by `Design canvas:` in `CLAUDE.md`). Without that line it says so and stops, on either doc backend. A Markdown doc may still have a canvas. A project without one keeps its boards as image files referenced from Design › Screens, drawn outside this lane.

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. An outdated project stops the lane first, with the offer of [`/groovio-delivery:upgrade`](upgrade.md). A missing canvas or another stop is said, and the lane ends.
2. It gathers context: the requirement criteria and decisions that apply, Design › Principles and tokens, and for a change its pack from [`pack.py`](../scripts/pack.md). For a redesign it starts from a screenshot of the app when the project has `ship.ui.run`, and names what is wrong with the current screen, one line per point.
3. It draws the variants (3 by default) in one row on page Explore, titled `<Screen.State>.<Letter>-<short name>`. Each variant differs in one real decision (layout, density, interaction), not only in colour. It uses the project's tokens and components, and draws light and dark when the screen has both.
4. It looks at each variant rendered before you see it, with a browser tool on the published canvas or the project's [`ship.design.render`](../configuration.md) command, and fixes overflowing text, wrong spacing or controls from the wrong platform. When nothing can render, the first line of the presentation says "I have not seen them rendered".
5. It opens [one page](../scripts/decisions.md#the-page) with the variants as pictures side by side (what each decides, its trade-off, a recommendation) and, on the same page, the open decisions that block the same changes. With `ahead`, every board is on it. When nothing could be rendered, a single board is presented as text with the canvas link. Nothing is promoted without your choice.
6. As soon as you press OK (a mix, written in the note, such as "B, but the header from C" is drawn first and shown once):
   - the winner gets the stable title `<Screen.State>` and moves to page Current; for a redesign the old board moves to Archive as `<Screen.State> — before (<date>)`;
   - the other variants move to Archive with a title saying what was chosen;
   - the doc gets a Design › Screens row, an accepted AD when the choice changes behaviour or a pattern used elsewhere, and the Tracker row's Boards when a change was named;
   - when the screen is already built, an Inbox row of Kind `change` "Implement <Screen.State> per the board".
7. It reports in two lines: the board on Current, the AD and Inbox ids, and the next command.

## Arguments

| Argument | Meaning |
|---|---|
| `Screen.State` | That board: a new one, or a redesign of the one on Current. |
| `IN-NNN`, `<change-id>` | The boards that Inbox row or change needs. |
| text | The screen it describes. When unclear, the lane lists candidates and stops. |
| `ahead` | Every board the router lists under "Waiting on design" and "Design ahead", critical path first, as one batch you answer in one go. |
| `--variants N` | How many variants per board. Default 3. |

## Rules it keeps

- **One canvas.** Variants go onto the existing canvas, page Explore. Never a new artifact, never a mock-up drawn in the app.
- **Fresh before every publish.** You may edit the canvas while it works, so it reads the canvas right before each publish and merges into what came back. It never forces a publish.
- **Board files are never renamed or deleted.** Boards import each other by file name. Only titles and pages change (see [`project-docs`](project-docs.md) › Design canvas conventions).
- **Doc writes** go through [`doc-ops.py`](../scripts/doc-ops.md). With a Claude Doc it prints the connector call the lane sends. With a Markdown doc it writes the file, and the lane commits only the doc folder on `ship.base` as `doc: design <Screen.State>`. When the checkout is not on the base, or the doc folder already holds other uncommitted changes, it leaves its edits uncommitted and says so. It never pushes.

## Tidy up Explore

"Tidy up Explore" or "old designs to the archive" moves every board on Explore whose screen already has a chosen board on Current to Archive, titled with what was chosen, and reports how many moved. Board files are never deleted.

## Related

- [`project-docs`](project-docs.md): canvas pages, `Screen.State` titles, Design › Screens.
- [`route`](route.md): the "Waiting on design" and "Design ahead" buckets.
- [`doc-sync`](doc-sync.md): the Artifact tool notes in its connector sheet.
- [Gates and review](../gates-and-review.md): the design gate a build compares against page Current.
- [Product doc](../product-doc.md)
