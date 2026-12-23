# doc-sync

> The rules that keep the product doc and the repo in step, in both directions: how the doc is read and written, the Inbox and its four kinds, verification levels, quick fixes, and capturing a feature request from chat into the doc to ship later.

| | |
|---|---|
| Kind | Reference skill |
| Start | Loaded by the lanes that read or write the doc. In chat or the CLI: "I want a feature …", "add to the plan …", "note an idea …", "just fix it", "go through the Inbox", or an edit in chat that should reach the code. |
| Starts on its own | Yes. Claude loads it in a project with `Product doc:` whenever the doc and the repo meet: a feature to capture, the quiet pull before the first behaviour change of a session, a quick fix, a chat edit that needs code. |
| Reads | The product doc (through the snapshot), the router mirror |
| Writes | When capturing a feature: a requirement, a brief, a Tracker row, an Inbox row and any decision, in the doc. Otherwise the writes belong to the lane that loaded it. |
| Source | [`skills/doc-sync/SKILL.md`](../../skills/doc-sync/SKILL.md), [`skills/doc-sync/references/docs-ops.md`](../../skills/doc-sync/references/docs-ops.md), [`skills/doc-sync/references/markdown-doc.md`](../../skills/doc-sync/references/markdown-doc.md) |

## When to use it

You do not call it by name. Its principle is that you use Claude Code freely and the documentation follows you: nobody has to remember a sync command, give a change-id before trying something, or answer sync questions mid-work. Hooks trigger the sync, and anything it cannot decide on its own goes to the Inbox for later.

It is the skill behind these requests:

- **Capturing a feature** ("I want a feature …", "add to the plan …"): plan it now, ship it later. Nothing changes in the code. A whole new product from an idea is not captured feature by feature: that is [`genesis`](genesis.md), which runs discovery, architecture, design and a planned Tracker in one go.
- **A quick fix** ("no spec needed", "just fix it"): no change and no Inbox row; the record is the commit's trailers. The [`fix`](fix.md) lane runs one with checks.
- **An edit in chat that should reach the code**: one Inbox row per change it needs.

For the full reports use its two lanes: [`doc-pull`](doc-pull.md) (what changed in the doc) and [`doc-push`](doc-push.md) (delivery state back into the doc). For decisions, [`decide`](decide.md).

## What it governs

| Section | What it settles |
|---|---|
| Files | The state file `.claude/doc-state.json` (committed, written only on the base branch by the integrator), the snapshot and the router mirror inside the git directory, the context packs, the push marker. See [Files](../files.md). |
| Snapshot | How a Claude Doc is read: [`doc-snapshot.py`](../scripts/doc-snapshot.md) lists the tabs, they are exported in one message, the hook stores each export and leaves one line in the context. Scripts parse the stored files. |
| Markdown doc | The files are the snapshot. [`doc-ops.py`](../scripts/doc-ops.md) writes table cells straight into them; prose is an edit of the file; only the main thread commits, on `ship.base`. Commits that touch only the doc folder are the doc's own edits, never product work. |
| Mirror | What [`mirror.py`](../scripts/mirror.md) puts into the router's mirror: Tracker rows with state keys, requirement priorities, drawn boards, open Inbox rows. A cache, never written by hand. |
| Writing | Cells and rows only through `doc-ops.py`, by keys that work in every language; what to do on a refusal; one writer during a wave. |
| Automatic mode | The four hooks and what Claude does because of the session-start context. See [Hooks](../hooks.md). |
| Capturing features | The steps below. |
| Inbox | One queue, four kinds (below). |
| Verification levels | V1 to V4 (below). |
| Quick fixes | The commit trailers (below). |
| CLAUDE.md budget | With `ship.claude_md_budget` set, a change never grows `CLAUDE.md` past it; per-change paragraphs move into the specs. Wave workers never edit `CLAUDE.md`. |
| One-time migration | The steps [`doc-migrate`](doc-migrate.md) follows for an older Claude Doc. |

## Capturing a feature

1. **Shape it.** A feature that cannot be stated as one requirement with checkable criteria gets at most one question; otherwise Claude decides and notes the assumption. A change to an existing requirement updates that requirement instead of adding one.
2. **Write it**, one feature at a time:
   - Requirements: a new `R-NNN`, Status `approved`, priority from your words (P1 when unstated), one sentence and 2 to 5 acceptance criteria.
   - Delivery › Briefs: the brief under the proposed change-id (Scope, Out of scope, Done when, Verification, the decisions and boards, and **Size**: S up to 2 days, M up to a week, L more, of AI-first work, with the tag `spike`, `protocol`, `format`, `journal` or `performance` only when it is one, because the tag is what puts a change on the heavy model). A change is "Ready" only with a brief.
   - Delivery › Tracker: a row with the change-id, Status `proposed`. When the Tracker has a `Forecast` column, its cell from [`forecast.py`](../scripts/forecast.md) `estimate <change-id>`, as `<size> · <model> · $<usd>`.
   - Map › Inbox: a row of Kind `change`, `new`.
   - A decision you stated becomes an AD `accepted`. One Claude had to assume becomes an AD `proposed`, plus a `decision` row blocking the change when a wrong guess would be expensive to undo.
   - UI without a board: the Tracker row names the board to draw, so the router shows "Waiting on design".
   - "Someday, maybe": only a line in Roadmap's ideas.
3. **No OpenSpec proposal yet.** It is written at ship time from the brief. With a Markdown doc the writes are committed on `ship.base` as `doc: plan <change-ids>`. From a chat without the repo there is no doc to write, so Claude gives you the rows to add.
4. **Confirm** in two or three lines: the new ids (`R-017 → add-export-pdf`, `IN-006`) and the next command, `/route` or `/ship-change <id>`.

## The Inbox: one queue, four kinds

Map › Inbox has the columns `ID | Date | Kind | Item | Refs | Status | Change-id`.

| Kind | Who acts | Status flow | Change-id |
|---|---|---|---|
| `change` | The agent, by shipping | `new` → `taken` → `done` (or `rejected`) | The change that delivers it |
| `decision` | You: decide, approve, or act outside the repo | `new` → `done` (or `rejected`) | Every change it blocks, or `–` |
| `review` | You, optionally: confirm or reword what a push wrote | `to review` → `done` | The change the push was about |
| `verify` | You: check a shipped change where only you can | `new` → `done` | The archived change to verify |

Rows a push writes start with `From CLI:`, at most one `review` and one `verify` row per change. A question that must be answered before a change can be built correctly is always a `decision` row naming that change: that is how [`route`](route.md) keeps it out of "next". `verify` rows never block a change.

## Verification levels

| Level | Who | When | Blocks the archive |
|---|---|---|---|
| V1 automatic checks (`ship.ci`) | The agent | Before the archive | Yes |
| V2 looking at the result (screenshots, a scenario run, the boards) | The agent, and the reviewer for a visible change | Before the archive | Yes |
| V3 a real device, a host machine, playing it | You | After the archive when you agreed to that before the build; otherwise before the archive, as the last step | Only without that agreement |
| V4 time and real data | You | After the archive, with a date | Never; it becomes a `verify` row |

The brief names the level. The agreement to archive ahead of V3 is given once, up front, and recorded in the change's `design.md`; the push turns it into the `verify` row. See [Gates and review](../gates-and-review.md).

## Quick fixes

A quick fix needs no change and no Inbox row. Its record is the commit:

```
fix: <what changed for the user, in English>

Delivery: fix
Doc: R-154 "<old criterion words>" → "<new criterion words>"
Board: Sidebar.Cards
```

- `Delivery: fix` on every such commit, in one block with the attribution lines (no blank line between them).
- `Doc:` only when the fix changes what a written criterion says; the next push applies it.
- `Board:` only when the UI now differs from that board on Current; the push adds a row to Design › Deviations.
- A fix that would contradict a decision is not a fix: Claude asks in one line, or it ships as a change.

[`doc-push`](doc-push.md), [`release`](release.md) and [`delivery-retro`](delivery-retro.md) read these trailers.

## The connector sheet: `references/docs-ops.md`

[`references/docs-ops.md`](../../skills/doc-sync/references/docs-ops.md) is a cheat sheet for the Claude Docs connector: the exact call shapes the delivery lanes use, and the fix for every refusal seen in practice. It exists so a lane does not load the connector's long guide or guess a shape.

- **What it holds:** the order of preference (read through the snapshot, write cells with `doc-ops.py`, use the sheet for the rest); the export call; reads for when the hook is not running (tab list, outline, one table, a search; never a whole tab); the shapes for setting a cell, replacing words in a cell, appending, deleting and moving rows, adding a column; whole-block edits; creating a sub-tab such as Map › Inbox archive; a table of refusals with their cause and fix; and notes on the Artifact tool for the Design canvas.
- **When a lane uses it:** with a Claude Doc, before the first write of a session and again after a compaction. [`decide`](decide.md), [`doc-push`](doc-push.md) and [`doc-migrate`](doc-migrate.md) read it before their first write; [`doc-pull`](doc-pull.md), [`release`](release.md) (the Releases row) and [`business-analyst`](business-analyst.md) (its sub-tab and Inbox rows) use its shapes for their writes. It is also the fallback when an export comes back whole instead of as one line, which means the snapshot hook is not running.
- **Markdown doc:** none of it applies, except the Artifact tool section when the project has a Design canvas. [`design`](design.md) follows that section on either backend: read the canvas right before every publish, merge, never force.

The sheet holds two rules every lane keeps: never `force`, never `allowDetach`. When you edited a block since it was read, your edit wins and the lane redoes its write from what stands.

## The Markdown sheet: `references/markdown-doc.md`

[`references/markdown-doc.md`](../../skills/doc-sync/references/markdown-doc.md) is its counterpart for a doc kept as a folder in the repo. `/ship-change`, a wave and the push are written for a Claude Doc; this file says what happens instead at each of their steps: what is read, what `doc-ops.py` writes, which commit the doc's files go into. [`preflight.py`](../scripts/preflight.md) names the file when it finds a Markdown doc, so a lane reads it at its start, and a project with a Claude Doc never pays for it.

## Related

- [`project-docs`](project-docs.md): the structure of the doc these rules work on.
- [Product doc](../product-doc.md), [Hooks](../hooks.md), [Files](../files.md), [Languages](../languages.md).
