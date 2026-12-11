---
name: "doc-sync"
description: "Use to sync a product's doc (a Claude Doc or a Markdown folder in the repo) with its repo: capture new feature requests into the doc (from chat or CLI) to ship later, /doc-pull for what changed, quiet /doc-push after archive, decisions and verifications waiting on the user, quick fixes outside OpenSpec. Also use in chat when an edit should reach the code."
---

# Doc sync — chat ↔ Claude Code CLI

The product doc follows the `project-docs` structure. Work starts on either side: in chat (or in the doc's files) the user tunes requirements, design and decisions; in Claude Code CLI they explore and build. This skill keeps both directions in sync.

**Principle: the user uses Claude Code freely, as before. The documentation follows the user, never the other way round.** Nobody has to remember a sync command, give a change-id before trying something, or answer sync questions mid-work. Hooks trigger the sync; anything the sync cannot decide on its own goes to the Inbox for later, never to a question.

**Language.** The project has one language, `ship.lang` in `openspec/config.yaml` (`preflight.py` → `lang`; a project from before 1.0 without the key is `sk`). The names of tabs, columns, values and brief lines in this skill are the English labels; the doc uses the labels of the project's language (`preflight.py` → `vocab`, `language.py labels`), and those are what you read and write. Speak to the user in that language and write the doc and the OpenSpec artifacts in it. Script output is English: it is for you, not for the user.

**Reading is cheap, writing is exact.** The doc is read as Markdown and parsed by scripts; the model's context holds one line per tab. Table cells and rows are written by `doc-ops.py`. Where the doc lives decides the rest (`preflight.py` → `backend`): a Claude Doc (`claude-docs`) is read through a local snapshot and written through the connector in the shapes `references/docs-ops.md` gives (read it before the first write of a session); a Markdown doc (`markdown`) is files in the repo, read and written directly (› Markdown doc). `<plugin>` is the plugin root from the SessionStart context.

## Files

| File | Committed | Written by | Holds |
|---|---|---|---|
| `.claude/doc-state.json` | yes | `doc-snapshot.py stamp`, called by `/doc-pull`, `/doc-push` and the preflight of `/ship-change` and `/ship-wave` — **only on the base branch, only by the integrator** | doc URL or folder, per-tab id, body node and `rev` (a Markdown doc: the file's path and modification time), `pulledAt`, `pushedCommit`, `schema` |
| `<git common dir>/groovio/doc/` | never (inside `.git`, shared by every worktree) | the PostToolUse hook on the connector's `export`; `doc-snapshot.py mark` | the snapshot (Claude Doc only): `<tab id>.md`, its `.meta.json` (name, rev, when), `tables.json` (table ids for writes); for both backends `seen/` (the tabs as of the last pull) |
| `<git common dir>/groovio/tracker.json` | never | `mirror.py` | the router's mirror |
| `.claude/ship/<change-id>/brief.md` | no (ignored) | `pack.py` | the context pack of one change |
| `.claude/.doc-push-pending` | no | PostToolUse hook | marker: an archive waits for the quiet push |

A missing state file is created by the first `stamp` (or by `/init`): `pushedCommit` = HEAD, `schema: 2` when the Inbox already has the `Kind` column (a doc born from `project-docs` or `/init` is on schema 2 from the start and never needs the migration; a Markdown doc always is). The doc comes from CLAUDE.md (`Product doc: <url or folder>`); without it the repo has no product doc and this skill does nothing. Commits that touch only the state file never count as unsynced work.

## Snapshot — how a Claude Doc is read

1. `python3 -I "<plugin>/scripts/doc-snapshot.py" want` lists the tabs delivery reads (Map, Requirements, Decisions, Design, Protocol, Tracker, Briefs, in the project's labels) with their tab ids. An id it does not know (`?`) comes from one `read` of the doc (`ref` = the doc, no `container`, no `payload`): `files[].id` is the tab id, `files[].content.id` its body node.
2. Export them, **all in one message**: the connector's `export` with `container` = `{"kind":"project","id":"<doc id>"}`, `file` = the tab id, `format` = `"markdown"`. No `guide` is needed to read. The plugin's hook stores each export and replaces the result with one line ("Tab "Tracker" rev 61 … is saved in …").
3. Scripts do the rest: `mirror.py` (the router's mirror), `pack.py <change-id>` (one change's context), `doc-snapshot.py diff` (what changed since the last pull), `doc-ops.py` (table writes). To look at something else, `Read` or grep the stored file (`doc-snapshot.py path <Tab>`); another tab is one more export.

A tab is exported again whenever its content matters and may have changed: at the start of a lane, and right before `doc-ops.py` prints a write for it. An export costs the context about 300 characters, whatever the tab's size, so freshness is never traded for cost.

**If an export comes back as base64 instead of the one line,** the hook is not running (a session older than the plugin update, or hooks switched off): do not read it and do not export further. Say so in one line and read through the connector as `references/docs-ops.md` › Reads shows (`outline`, then `view` with `parentId`), never a tab whole.

## Markdown doc — the doc is a folder in the repo

`Product doc: product/` (any folder): one file per tab, named by its label with an ordering prefix (`00-Map.md`, `05.2-Tracker.md`; `project-docs` › Languages and backends). There is no connector, no hook, no revision guard and no comment threads.

- **Reading:** the files ARE the snapshot. Every step that says "export the tabs" means nothing here: `doc-snapshot.py want` says "nothing to export (Markdown doc)", and `mirror.py`, `pack.py`, `doc-snapshot.py diff` and `doc-ops.py` read the files as they stand in the checkout. Read or grep a tab with `doc-snapshot.py path <Tab>` or by its file name. Read the files in the main checkout on `ship.base`; a worktree holds the doc as of its branch point.
- **Writing:** `doc-ops.py cell|row` writes the cell or the row straight into the file and prints `applied: true` (`applied: false`, exit 3: the cell already holds that value). Prose, lists and new sections (a criterion's words, a ticked criterion `- [x]`, a new AD with its reasoning, a brief, a Knowledge line) are ordinary edits of the file. No `ifRev`, no re-export before a write: the script reads the file at the moment it writes.
- **Committing:** doc changes are ordinary git changes, committed only by the main thread (the integrator in a wave) on `ship.base`: a lane's writes and the state file in one commit (`chore: doc-pull`, `chore: doc-push <change-ids>`, or together with the archive commit of the change they describe). Workers and reviewers never edit the doc folder. A file of the doc that held uncommitted edits of the user before a lane wrote it is committed with them; the lane says so in its report.
- **Pull:** what changed since the last pull is `doc-snapshot.py diff` (the files against the copies `mark` kept) and, for who and when, `git log --format='%h %ad %s' --date=short <pushedCommit>..HEAD -- <folder>` and `git status --short -- <folder>` (edits not yet committed). Then `mirror.py`.
- **Push:** the same steps as for a Claude Doc, with `doc-ops.py` writing the files and the edits above for prose; at the end one commit of the doc folder and the state file. The reconcile and the archive moves are edits of the files: rows cut from `00-Map.md` / `05.2-Tracker.md` and pasted into `00.1-Inbox archive.md` / `05.4-Tracker archive.md` (created with their heading and header when missing), in the same commit.
- **Commits that only change the doc folder** (and the state file) are the doc's own edits, never product work without a change-id.
- **Boards:** with a `Design canvas:` line everything about the canvas holds as written. Without one, a board is an image file referenced from Design › Screens (`File` column); `/design` needs a canvas and says so.

## Mirror — `<git common dir>/groovio/tracker.json`

Built by `python3 -I "<plugin>/scripts/mirror.py"` from the snapshot (a Markdown doc: from the files), never by hand: every row of Delivery › Tracker (`id`, `capability`, `r` with ranges expanded, `dependsOn`, `state` as a key — `proposed`, `in_progress`, `at_gate`, `archived`, `rejected`, `paused` — with the doc's words in `stateLabel`, `wave`, `boards`, and `brief`: whether Briefs has a brief for it), the priority of every R, the boards that are drawn (a row of Design › Screens with a file, not marked `not drawn`), and the open Inbox rows with the changes they name (kind and status as keys: `decision`, `change`, `verify`, `review`; `new`, `taken`, `to_review`, `done`, `rejected`). A `decision` row also blocks the changes named by the AD rows it cites. Lines starting `warning:` are defects of the doc's tables (a `Depends on` cell holding something that is not a change-id): pass them to the user in one line. Archived changes are proven by the repo (`openspec/changes/archive/*-<change-id>`), not by the mirror. It is a cache: rebuilt under `--dry-run` too.

## Writing

- **A state cell or a new table row:** `python3 -I "<plugin>/scripts/doc-ops.py" cell <tab key> <row key> <column key>=<value> …` (or `row <tab key> <key column key> <column key>=<value> …`), e.g. `cell tracker add-export state=<in progress>`, `row map id id=IN-012 kind=<change> text=… state=<new>`. Tabs and columns are always given by their keys (`tracker`, `map`, `requirements`; `state`, `change_id`, `kind`, `text`: the keys of `vocab`), which resolve in every language; values (a state, a kind) are the project's labels from `vocab`. Markdown doc: it writes the file and prints `applied: true`; that is all. Claude Doc: export the tab first; it prints the exact arguments of the connector's `update` (`ref`, `engine`, `container`, `payload.ops`) with `ifRev` = the snapshot's revision; send them as they are, several cells of one tab in one call. The first time for a table it does not know the table's id: its `todo` names the one `search` read that shows it (the `<table id='…'>` around the hit; the `<gap blocks='N'/>` before the row inside that table equals the row index the script printed), then rerun with `--table-id` once and it is remembered.
- **A refusal** (Claude Doc: `guard_mismatch`, `cell_none`, `find_none`): the tab changed since the export. Export it again, rerun `doc-ops.py`, send once more. A second refusal: read that table with `view` + `parentId` and write as `docs-ops.md` shows. Never `force`, never `allowDetach`. If it still fails, leave the marker in place and say so in one line; the next push retries. Markdown doc: exit 2 means the tab, row or column is not where the script looks (a renamed file, a broken table); say so in one line and fix the table only when it is plainly a typo.
- **Prose and lists** (a criterion's words, a new AD with its reasoning, a brief, a Knowledge line): Claude Doc: the connector's `find`/`insert` shapes from `docs-ops.md`; ticking a criterion is a `find` on its words, read with `search` for the change-id first. Markdown doc: an edit of the file.
- After the writes of a lane: `python3 -I "<plugin>/scripts/doc-snapshot.py" stamp --rev <Tab>=<rev of the ack> …` (add `--pushed HEAD` at the end of a push), and export the written tabs once more when a script will read them again in this run. Markdown doc: `stamp` without `--rev` (it takes the files' times), then the commit (› Markdown doc).
- **One writer.** During `/ship-wave` only the integrator (the main thread) writes to the doc and the canvas; workers and reviewers never do. Claude Doc: mention chips store a tab's name at insert time: insert them only after the tab exists with its final name.

## Automatic mode (hooks)

| Hook | When | What it does |
|---|---|---|
| SessionStart | A session opens in a repo with `Product doc:` in CLAUDE.md | Adds context (English): the doc and its backend, the project's language, unsynced product commits since `pushedCommit`, how many `decision` and `verify` rows wait on the user, the router's first lines from the mirror, a project that fell behind the plugin, `CLAUDE.md` near its budget, workers left running |
| PostToolUse (the connector's export) | A tab of the product doc was exported as Markdown (Claude Doc only) | Stores it in the snapshot and replaces the result with one line |
| PostToolUse (Bash) | A command ran `openspec archive` | Writes the marker `.claude/.doc-push-pending` |
| Stop | A turn ends, the marker exists and `stop_hook_active` is false | Blocks once: "Run a silent /doc-push (doc-sync, automatic mode), then delete .claude/.doc-push-pending." |

What Claude does on its own because of the SessionStart context:

- **Quiet pull on demand.** Before the first behaviour change of the session (the user asks to build, fix or change something), take a snapshot (a Markdown doc: nothing to take) and build the mirror. Use what touches the task, mention in one line if Inbox rows touch it, otherwise say nothing. Never start work the user did not ask for because of the Inbox.
- **Unsynced commits at start.** Mention them in one line; push only when the user says so or the Stop hook asks.
- **Waiting on the user.** Mention the counts in one line with `/decide` and `/verify`; never ask them unprompted.

## Capturing features — plan now, ship later

A whole new product from an idea is not captured feature by feature: that is `/genesis` (discovery, architecture, design and a planned Tracker in one run). Capturing works the same from chat and from the CLI (nothing changes in the code). Triggered by "I want a feature …", "add to the plan …", "note an idea …", "plan …" (Slovak: „chcem funkciu …“, „pridaj do plánu …“, „zapíš nápad …“, „naplánuj …“), one feature or a list.

1. **Shape it.** A feature that cannot be stated as one requirement with checkable criteria gets at most one question; otherwise decide and note the assumption. A change of an existing requirement updates that R instead of adding one.
2. **Write it, one feature at a time:**
   - Requirements: a new `R-NNN` (next free number), Status `approved`, priority from the user's words (P1 when unstated), one sentence and 2–5 acceptance criteria that map 1:1 to OpenSpec scenarios.
   - Delivery › Briefs: the brief under the proposed change-id, in the shape `project-docs` gives: Scope, Out of scope, Done when (from the criteria), **Verification** (the level V1–V4 that proves it, and for V3/V4 whether the user agreed to verify after archive), the AD rows and boards it touches, and **Size** (S ≤ 2 days, M ≤ 1 week, L more, of AI-first work; the tag `spike`, `protocol`, `format`, `journal` or `performance` only when it is one: the tag is what puts a change on the heavy model). A change is "Ready" only with a brief.
   - Delivery › Tracker: a row with the change-id, Status `proposed`, R, Depends on if it obviously builds on another change, Boards; with a `Forecast` column, its cell from `python3 -I "<plugin>/scripts/forecast.py" estimate <change-id>` (`<size> · <model> · $<usd>`).
   - Map › Inbox: a row Kind `change`, `new`, linking R and change-id.
   - A decision the user states → AD `accepted`; one Claude had to assume → AD `proposed`, **and** an Inbox row Kind `decision` naming the change-id it blocks when building on the wrong assumption would be expensive to undo.
   - UI without a board → Boards names the board to draw; `/route` shows "Waiting on design" and `/design` draws it (or the user ships `no board`).
   - "Someday / maybe / idea" without intent to build → only a line in Roadmap › ideas.
3. **No OpenSpec proposal yet:** it is written at ship time from the brief. A Markdown doc: the writes are committed on `ship.base` (`doc: plan <change-ids>`); from a chat without the repo there is no doc to write, so give the rows to add.
4. **Confirm in two or three lines:** the new IDs (`R-017 → add-export-pdf`, `IN-006`), and `/route` or `/ship-change <id>`.

## Inbox — one queue, four kinds

Map › Inbox: `ID | Date | Kind | Item | Refs | Status | Change-id`.

| Kind | Who acts | Status flow | Change-id |
|---|---|---|---|
| `change` | the agent, by shipping | `new` → `taken` → `done` (or `rejected`) | the change that delivers it |
| `decision` | the user: decide, approve, or act outside the repo | `new` → `done` (or `rejected`) | every change it blocks, or `–` |
| `review` | the user, optionally: confirm or reword what the push wrote | `to review` → `done` | the change the push was about |
| `verify` | the user: check a shipped change where only they can (a device, playing it, days of real data) | `new` → `done` (a failure → a fix or a `change` row) | the archived change to verify |

Rows written by the push start their Item with `From CLI:`; **one `review` row and at most one `verify` row per change**, never one per item. A question that needs the user before a change can be built correctly is always a `decision` row naming that change: that is what lets `/route` keep it out of `next`. `verify` rows never block a change and are closed only by `/verify` or the user, never by the reconcile.

## Verification levels

| Level | Who | When | Blocks archive |
|---|---|---|---|
| V1 automatic checks (`ship.ci`) | the agent | before archive | yes |
| V2 looking at the result (screenshots, a scenario run, the boards) | the agent, and the reviewer for a visible change | before archive | yes |
| V3 a real device, a host machine, playing it | the user | after archive, when the user agreed to that **before the build**; otherwise before archive, as the run's last step | only without that agreement |
| V4 time and real data (a week of use, production numbers) | the user | after archive, with a date | never; it goes to `verify` with the date |

A brief says which level proves it ("Verification: V2", "Verification: V3 after archive"). The agreement to archive ahead of V3 is given once, up front, per change or per wave, and recorded in the change's `design.md` under `## Verification` (the project's label); the push turns that section into the `verify` row. Nothing is archived ahead of the user's verification on the agent's own judgement.

## In chat — when an edit should reach the code

Whenever a change made in chat affects behaviour, data, design that is already built, or a decision, also add a row to Map › Inbox: `IN-NNN | <date> | change | <one sentence: what must change in the app> | R-012, AD-07, Draft.Focus | new | <change-id or –>`. One row per change that would be one OpenSpec change. Pure wording, typos, Journal and Roadmap edits get no row. Tell the user in one line which `IN` rows were added. The same holds when the user edits a Markdown doc by hand and asks what follows from it.

## Decisions — `/decide` and in chat

When the user asks what waits on them: the `decision` rows, those blocking the most changes first, each with its options and a recommendation. On the answer: write the decision where it belongs (a new or accepted AD, a changed criterion, Monetization, a date), set the row `done` with one line of what was decided, say which changes are unblocked. An answer that needs code becomes a `change` row. `review` rows work the same: reword the R / AD / Architecture text as decided, set accepted AD rows to `accepted`, set the row `done`.

## Quick fixes — outside OpenSpec, still on record

"No spec needed", "just fix it" (Slovak: „netreba spec“, „rovno oprav“, „len to fixni“): no change, no ticket, no Inbox row. The record is the commit's trailers, and the release:

```
fix: <what changed for the user, in English>

Delivery: fix
Doc: R-154 "<old criterion words>" → "<new criterion words>"
Board: Sidebar.Cards
```

- `Delivery: fix` on every such commit. The trailers and the attribution lines form ONE block with no blank line between them: git only recognises the last paragraph as trailers. Readers (`/doc-push`, `/release`, the retro) search the whole body for `^Delivery: fix`, so older commits still count.
- `Doc:` only when the fix changes what a written criterion says; the push applies it directly. A fix that would contradict an AD is not a fix: ask in one line or ship it as a change.
- `Board:` only when the UI now differs from that board on Current; the push adds a row to Design › Deviations.

## /doc-pull and /doc-push

`/doc-pull` (the `doc-pull` skill) is the full report for "what's new": a snapshot (a Markdown doc: the files and their `git log`), `doc-snapshot.py diff` against the last pull, the `new` Inbox rows grouped (To ship, Waiting on you, To verify, Changed without an Inbox row), then `stamp` and `mark`. Nothing is built until the user ships it.

`/doc-push` (the `doc-push` skill) is silent: after an archive (Stop hook), after each merge of a wave, or when the user asks. It writes Tracker, Requirements, proposed ADs, Knowledge, fix trailers, the `review` and `verify` rows, reconciles the Inbox on every push, moves old rows to the archives, and rebuilds the mirror; a Markdown doc's writes end in one commit. It never rewrites prose in Product, Requirements (sentences) or Architecture, never adds status paragraphs, and never adds Journal entries except Releases rows written by `/release`.

## Building without ceremony

The user can explore, try and build without naming a change first. Small requests are quick fixes. When work turns into a new capability or a behaviour no requirement describes, Claude gives it a change-id and a short proposal itself and keeps decisions in its `design.md`. Before proposing, a quiet pull checks that no Inbox row, Tracker row or requirement already covers it; if one does, reuse its IDs and brief.

## CLAUDE.md budget

`CLAUDE.md` is loaded into every session. It holds rules and commands; knowledge about one change belongs in that change's spec or in Architecture. With `ship.claude_md_budget` (bytes) set, a change never grows `CLAUDE.md` past it: it moves the oldest per-change paragraphs into the specs they describe and names that in its report. Workers in `/ship-wave` never edit `CLAUDE.md`; they leave a `## For CLAUDE.md` section in `design.md` for the integrator.

## One-time migration to doc-sync schema 2

A Claude Doc from before schema 2 only; a Markdown doc is born on schema 2. Only when the user starts the `doc-migrate` skill; it rewrites the Inbox, so it is announced in one line first. Until then pushes work without the `Kind` column and remind about it in one line.

1. Inbox: add the column `Kind` after `Date`. Classify every row: `From CLI:` rows → `review`; rows asking the user to decide, approve, confirm, verify with a person, buy or register → `decision`; the rest → `change`. For `decision` rows, fill Change-id with the changes they block (follow `IN-NNN` references, R-ids to the Tracker rows that deliver them, AD-ids to the briefs that cite them, boards to the rows whose Boards name them; `–` when none).
2. Reconcile as in the push.
3. Create Map › Inbox archive, Delivery › Tracker archive and Journal › Releases when missing; then the archive moves.
4. `schema: 2` in the state file, snapshot and mirror rebuilt, and a report: rows per Kind, rows closed, Tracker rows added, rows archived, and every `decision` row whose Change-id came out `–`, for the user to confirm.
