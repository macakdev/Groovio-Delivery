---
name: design
description: Design lane for a project-docs product — draw 2 to 4 variants of a screen on the project's existing design canvas (page Explore, never a new artifact), wait for the user's pick, promote the winner to Current with its Screen.State title, record the AD and archive the rest; ahead draws every board the router says is missing.
when_to_use: The user asks for screen designs or a redesign — "draw 3 variants of …", "prepare some designs", "rework the design of …", "redesign …", "change it in the design", "it looks amateurish, make it better"; in Slovak „nakresli 3 varianty …“, „priprav návrhy“, „prepracuj dizajn …“, „redizajnuj …“, „uprav to v dizajne“, „vyzerá to amatérsky, sprav to lepšie“; often with a screenshot — or picks one ("let's go with B", "C wins", „pôjdeme B“, „vyhráva C“). Also "tidy up Explore" („uprac Prieskum“). Drawing only; implementing the pick is ship-change or fix.
argument-hint: "<Screen.State | IN-NNN | change-id | text> [--variants N] | ahead"
---

# Design

The design half of "draw 3 variants → I pick → ship it", as one procedure, so the design gate stops happening in the middle of a build. Arguments: `$ARGUMENTS`. Writes only to the canvas named by `Design canvas:` in `CLAUDE.md` and to the product doc (Design, Decisions, Inbox). Never touches the repo's code (a Markdown doc's folder is the doc, not code); implementing the chosen design is `/ship-change` or a quick fix.

**Language and labels.** The names of tabs, columns, values, canvas pages and brief lines below are the English labels. The project's doc and canvas use the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`, canvas pages under `vocab.canvas`): read and write those. Speak to the user in that language; write the doc, the board titles and the notes in it.

## Rules that are never broken

- **A canvas is needed.** This lane draws on a Design canvas (a claude.ai artifact). No `Design canvas:` line in `CLAUDE.md` (preflight's `canvas` is empty) → say so and stop, on either backend: a Markdown-doc project may still have a canvas, and one without it keeps its boards as image files referenced from Design › Screens (File column), drawn outside this lane.
- **One canvas.** Variants go onto the existing design canvas, page `Explore`. Never a new artifact, never a mock-up drawn in the app instead.
- **Fresh before every publish.** The user edits the canvas while you work. Read it (`Artifact` `read`) right before each publish, merge into what came back, publish; on "you haven't viewed the latest version" read again and merge. Never `force`.
- **The canvas conventions of `project-docs`** (pages, titles, `Screen.State`, never rename board files) hold.
- **The user picks.** Present the variants and stop; nothing is promoted without their choice.

## Input

| Input | Means |
|---|---|
| `Screen.State` | that board: new, or a redesign of the one on Current |
| `IN-NNN`, change-id | the boards that row or change needs (Tracker Boards that do not exist yet; for a redesign, the boards it names) |
| text ("rework the push dialog") | the screen it describes; unclear → list candidates and stop |
| `ahead` | every board the router lists under "Waiting on design" and "Design ahead" (`/route`), the critical path first, at most `--variants` per board; one batch the user answers in one go |

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"`. `outdated` not empty → stop before anything else, show the lines and ask as the `upgrade` skill › "When a lane finds the project outdated" says; `stops` → say them and stop. `canvas`, `doc` and `backend` are in the same JSON; `canvas` empty → the stop under "A canvas is needed". The Artifact tool is available; `backend: claude-docs` → the Claude Docs connector too; `markdown` → the doc is the folder named by `Product doc:`.
2. **Context:** from the snapshot (`doc-sync` › Snapshot: Requirements, Decisions, Design, Tracker; Markdown doc: nothing to export, the files are the snapshot; for a change, `pack.py <change-id> --stdout`): the requirement criteria and AD rows that apply, Design (Principles, tokens and rules while they are the contract, Screens). From the canvas: `project/canvas.json` once, then only the board files this screen sits next to; never the whole canvas. A redesign starts from a screenshot of the app when the project has `ship.ui.run` (run it and look at the PNG of that screen) and from the user's words; name what is wrong with the current one in one line per point.
3. **Draw `--variants` (default 3) variants** on page `Explore`, in one row with a `title1` note: `<Screen.State> · <date> · <one line of the ask>`. Titles `<Screen.State>.<Letter>-<short name>` (`Push.Dialog.A-Cards`). Each variant differs in one real decision (layout, density, interaction), not in colour only. Light and dark when the screen has both. Use the project's tokens and existing components; a variant that needs a new token says so on its sticky.
4. **Look before you show.** A variant you have not seen rendered is a guess. Render each one with what the session has (a browser tool on the published canvas, or `ship.design.render` when the project has such a command) and Read the image: text that overflows, wrong spacing, a control from the wrong platform and a variant that only differs in colour are fixed before the user sees them. When nothing here can render, say so in the first line of the presentation ("I have not seen them rendered"), so the user knows what they are looking at first.
5. **Present on one page and stop:** the decision page (`references/decision-page.md` of the `decide` skill): `collect <change-ids these boards belong to>`, so the open decisions around the screen are answered in the same sitting (`collect --empty` when no change is named), plus one item of kind `design` per board: its id is the `Screen.State`, each variant an option with the rendered `image`, what it decides and its trade-off, `blocks` the change-ids that wait for it, your recommendation and why. The canvas link goes into `intro` and into your one line in the chat. With `ahead`, every board is on that one page. No rendered images → no page for a single board: one line per variant in the chat, the recommendation and the canvas link. Platform conventions (the system's navigation, bars, sheets) are kept unless the ask is to depart from them; a variant that departs says so.
6. **On the user's pick,** at once when the page is sent (a note may combine variants: "B, but the header from C" → draw that as the final variant first and show it once):
   - give the winner the stable title `<Screen.State>` and move it to page `Current` (for a redesign the old board moves to `Archive` titled `<Screen.State> — before (<date>)`, and boards that import it are checked);
   - move the other variants to `Archive` with a title saying what was chosen (`Push.Dialog — chose B (AD-NN)`);
   - doc: Design › Screens row (`Board | File | R | Route | Note`), an AD `accepted` for the decision when it changes behaviour or a pattern used elsewhere (the user chose it), and the Tracker row's Boards when a change was named;
   - if the screen is already built: an Inbox row of Kind `change` "Implement <Screen.State> per the board" with the change-id when one exists; the user usually answers "you can ship" → continue with `/ship-change <id>` (a change) or a quick fix (`/fix`, a small redesign of one screen).

   The other decisions sent with the page are written as `/decide` step 4 says, then `decisions.py done <run>`.

   Doc writes: `doc-ops.py row|cell` for table rows and cells, tabs and columns by key, values from `vocab` (`doc-ops.py row map id id=IN-NNN date=<today> kind=<change> text=… state=<new> change_id=<id>`; `doc-ops.py cell tracker <change-id> boards=<titles>`) (Claude Docs: send the `update` it prints; Markdown doc: it writes the file and prints `applied: true`), the AD's **Why:** and other text through the connector or, Markdown doc, an edit of the tab's file. Markdown doc: commit only the doc folder's changes on `ship.base` (`doc: design <Screen.State>`); the checkout not on the base, or the doc folder already holding other uncommitted changes → leave them uncommitted and say so in the report; never push.
7. **Report** two lines: the board on Current, the AD and Inbox ids, and the next command.

## Clean-up mode

"Tidy up Explore" / "old designs to the archive" („uprac Prieskum“ / „staré návrhy do archívu“): move every board on `Explore` whose screen already has a chosen board on Current to `Archive` (title saying what was chosen), and report how many moved. Board files are never deleted.
