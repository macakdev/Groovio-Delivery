---
name: "project-docs"
description: "Use when creating, migrating or restructuring a product/project spec as a Claude Doc or a Markdown folder in the repo: the shared tab structure, ID conventions, tab headers and design-canvas conventions for every project, in any language."
---

# Project docs — one structure for every product

Every product lives in ONE product doc plus, optionally, ONE Design canvas. The doc is the living source of truth for intent, requirements, decisions and delivery state; the repo (`openspec/`) is the execution copy. The user edits the doc (in chat or by hand), Claude Code CLI pulls from it (see the `doc-sync` skill).

When unsure how something should look, copy the tabs of a product that already follows this structure; its Delivery › Protocol (preflight, gates, `/ship-change`) is the model for a new one.

## Languages and backends

- **Labels.** The names below (tabs, sections, columns, values, brief and header lines, terms) are the English labels. A project's doc uses the labels of its language, `ship.lang` in `openspec/config.yaml`: they come from `locale/<lang>.json` of the plugin (`en` and `sk` are built in); any other language gets its own `.claude/groovio-locale.json` in the project, written by `/init` and checked by `python3 -I "<plugin>/scripts/language.py" check`. `preflight.py` lists them under `vocab`, `language.py labels` prints them. Write the doc in that language and with those labels.
- **One structure.** Tabs, their order, columns and their order, IDs and the brief's lines are identical in every language; only the words differ. The scripts read the doc by these positions and labels, so never rename a label locally.
- **Two backends, one structure,** chosen by the `Product doc:` line of the project's `CLAUDE.md` (`preflight.py` → `backend`):
  - `claude-docs` — a claude.ai link: ONE Claude Doc, the tabs as doc tabs with the orders below (`a0`…`a8`, sub-tabs `b1`, `b2`, …), the Design canvas linked as `Design canvas:`.
  - `markdown` — a folder in the repo (`Product doc: product/`): one file per tab, named by its label with an ordering prefix that only sorts the files: `00-Map.md`, `01-Product.md`, … `08-Journal.md`, sub-tabs `<parent>.<n>-`, e.g. `00.1-Inbox archive.md`, `05.1-Protocol.md`, `05.2-Tracker.md`. The first heading of a file is `# <tab label>`. A `README.md` in the folder is for people and ignored by the scripts. A Design canvas is optional (`Design canvas:` line); without one, boards are image files in the folder, referenced from Design › Screens (`File` column).

## Tabs (fixed order)

| Order | File (Markdown doc) | Tab | Contents | Changed mostly from |
|---|---|---|---|---|
| a0 | `00-Map.md` | Map | Agent entry point: links (doc, canvas, repo), **Inbox**, tab registry, ID glossary. Sub-tab **Inbox archive** (b1, `00.1-`) = closed Inbox rows | both |
| a1 | `01-Product.md` | Product | Summary, problem, persona (sub-tab if long), goals, non-goals, user stories, success metrics, risks | chat |
| a2 | `02-Requirements.md` | Requirements | Overview table of all `R-NNN`, then one detail section per requirement with acceptance criteria | chat → CLI |
| a3 | `03-Architecture.md` | Architecture | Current state only (layers, data, flows, frontend, integrations, code). Sub-tab **Decisions** (b1, `03.1-`) = decision register | both |
| a4 | `04-Design.md` | Design | Link to canvas, board map, tokens and rules while they are the contract, chosen variants, deviations | chat |
| a5 | `05-Delivery.md` | Delivery | Short hub. Sub-tabs **Protocol** (b1: preflight, gates `G1–Gn`, `/ship-change`, testing), **Tracker** (b2: active changes), **Briefs** (b3: one brief per change), **Tracker archive** (b4: archived changes moved out of Tracker) | CLI |
| a6 | `06-Roadmap.md` | Roadmap | Phases with gates, named future changes, idea bank | chat |
| a6m… | `06.9N-…` | *modules* | Optional domain tabs, see Extending the structure | chat |
| a7 | `07-Knowledge.md` | Knowledge | Reference knowledge (algorithms, platform facts, library caveats), each with `Verified on <date>` and a source | occasionally |
| a8 | `08-Journal.md` | Journal | Table **Releases** first (one row per release, written by `/release`), then launch, pricing history, campaigns, migration notes. Append-only, newest first, allowed to go stale | chat, `/release` |

Claude Doc: every top-level tab gets an explicit `order`; sub-tabs use b1, b2, … under their parent. Orders sort as strings (`a6` < `a6m1` < `a7`). Existing tabs without an order (or with an uppercase one, which sorts before lowercase) land unpredictably, so set all of them in one patch. Markdown doc: the prefix is a number (`06m1` would become part of the name), so modules take `06.91-`, `06.92-`, … after Roadmap's own sub-tabs.

A core tab that a project does not need yet is created with only its header and one line `Nothing yet.` so the structure stays identical.

## Extending the structure

The nine core tabs never change name or order. New material is placed by this test, in order:

1. **Same kind as a core tab → sub-tab under it** (order b1, b2, …). Persona, competition, positioning research → Product; the business analysis written by the `business-analyst` lane → Product › `Business analysis` (always `working`, its proposals are `BA-NN` rows of the Inbox; an earlier report moves to Journal); the discovery `/genesis` ran for a new product (demand map, sources, the critic's objections) → Product › `Discovery` (always `working`). Data model in depth, API, sync → Architecture. Screens for another device (iPad, Watch) → Design. Algorithms, platform facts, store rules → Knowledge. A finished launch or campaign → Journal (e.g. `Launch 1.0 · Oct 2026`). A long requirement area → a section in Requirements, never a separate tab.
2. **A new domain with its own life → module.** It has its own rhythm and its own work outside development, and it stays valid for months. Use these names (in the project's language) so projects stay alike:

   | Module | Order | File | Holds |
   |---|---|---|---|
   | Go-to-market | a6m1 | `06.91-` | Positioning, audience, channels, store listing (ASO), featuring pitch, press kit, live copy texts (sub-tab Copy) |
   | Monetization | a6m2 | `06.92-` | Price model, tiers, paywall, trial, conversion targets (price itself = AD) |
   | Support | a6m3 | `06.93-` | FAQ, known issues, support macros, feedback channels |
   | Privacy and legal | a6m4 | `06.94-` | Privacy label, privacy page, terms, licences, trademarks |
   | Analytics | a6m5 | `06.95-` | What is measured, where, privacy constraints, dashboards |

   A module that is not in this list gets the next free `a6mN` (`06.9N-`) and the same treatment. A project creates a module only when it has real content for it.
3. **Another audience or more than one product → separate doc.** Material shared outside (agency, press, partner), or valid for several products (company brand, company-wide legal) lives in its own doc; each product links it from Map › Links and does not copy it.

Rules for modules:

- Same header as every tab, registered in Map › Tabs with its Authority. The current, valid state is `canonical`; dated plans and finished campaigns move to Journal (`historical`), not into the module.
- Decisions made in a module (price, markets, which store regions, a positioning claim) are AD rows in Decisions; the module states the consequence and cites the AD.
- Anything a module changes that ships with the app or the store (in-app copy, App Store metadata kept in the repo, privacy page, paywall) gets an Inbox row `new`, the same as a requirement change.
- A module gets its own ID prefix only when its items are tracked one by one and referenced from other tabs (e.g. campaigns `K-NN`); register the prefix in Map › ID glossary. The default is no new prefix.
- More than five modules, or a module larger than all core tabs together, means the product has outgrown one doc: split per rule 3.

## Header — first blocks of every tab (after the title and byline; in a Markdown doc after the `# <tab>` heading)

```
**Authority:** canonical | working | historical · **Valid as of:** YYYY-MM-DD

**For the agent:** <2–3 sentences: what is valid here, what to read next>
```

- `canonical` = the agent must treat it as the truth.
- `working` = exploration (Roadmap); nothing here is binding until moved to a `canonical` tab.
- `historical` = record only (Journal, old launch notes, superseded plans).

Update `Valid as of` whenever the tab's meaning changes, not on typo fixes.

## IDs — identical in every project and every language

| Kind | Format | Example | Rule |
|---|---|---|---|
| Requirement | `R-NNN` | `R-012` | never reused, never renumbered |
| Decision | `AD-NN` | `AD-07` | superseded, never edited in meaning |
| Change | OpenSpec change-id slug | `add-permanent-delete` | the ONLY delivery ID; never ordinal numbers (`round 5d`) |
| Gate | `G<n>` | `G3` | defined in Delivery › Protocol |
| Board | `Screen.State` | `Draft.Focus` | the board's TITLE on the canvas, not its file name |
| Inbox item | `IN-NNN` | `IN-004` | see Map |
| Business-analysis proposal | `BA-NN` | `BA-03` | written by the `business-analyst` lane, decided through an Inbox `decision` row; registered in Map › ID glossary on first use, never reused |

Write IDs in plain text (`R-012`, `AD-07`, `IN-004`) and change-ids in code (`read-preview`), so a plain text search finds every use. Old IDs from before a migration are mapped once in Map › ID glossary and in the header of any tab that still uses them; archived briefs keep their original IDs (do not rewrite history).

## One fact, one place

- A decision lives only in Decisions. Other tabs (modules included) state the consequence in one line and cite the AD; they never restate the alternatives or the reasoning.
- When a decision changes, add a NEW `AD` row with `Supersedes: AD-03` and set the old row's status to `superseded → AD-11`. Then search the doc for `AD-03` and every restated value (prices, limits, library names, file names) and fix them in the same pass.
- Delivery state lives only in Tracker. Prose never carries `Status (21 Oct): …` paragraphs, commit hashes or `done` markers.
- Requirement status lives only in the Requirements overview table, filled by `doc-sync`.
- Open questions go to Map › Inbox: Kind `decision` when the user has to answer or act, `change` when they need code or a measurement in the repo. Once answered they become an AD (or a criterion) and the row `done`; Architecture keeps no list of resolved questions.

## Tables

The fixed columns come first, in this order; a project may add columns after them (e.g. Tracker `Wave`, `Boards`, `Originally`). In a Markdown doc every table is a pipe table with a header row and a `| --- |` separator, one row per line; a `|` inside a cell is written `\|`.

- Map › Inbox: `ID | Date | Kind | Item | Refs | Status | Change-id`. Kind (meaning per `doc-sync`):
  - `verify`: written by `/doc-push` for a shipped change the user agreed to verify after archive (a real device, playing it, days of real data); Change-id = that change. Never blocks anything; closed by `/verify` or by the user.
  - `change`: something to build or fix in the repo; Change-id = the change that delivers it (or `–` until one exists).
  - `decision`: waits on the user — a decision, an approval, or an action outside the repo (accountant, trademark, store account). Change-id = **every change it blocks**, comma-separated, or `–` when it blocks none. Shown by `/route` as "Waiting on you" and answered with `/decide`.
  - `review`: written by `/doc-push` (`From CLI: …`) for the user to confirm or reword; never blocks anything.
  Status: `new` (`change`, `decision`, `verify`), `taken` (only `change`), `to review` (only `review`), `done`, `rejected`. Every row written by the agent spells all cells in the order of the header row it just read.
- Map › Inbox archive: the same columns. `/doc-push` moves `done` and `rejected` rows here once ten or more of them are older than 7 days (one move per batch, never row by row).
- Map › Tabs: `Tab | Authority | Valid as of | Contents` (first cell a mention chip of the tab in a Claude Doc, a relative link to its file in a Markdown doc), modules included.
- Map › ID glossary: `ID | What it is | Note`.
- Requirements › Overview: `ID | Requirement | Priority | Board | Status | Change-id`. Status: `proposed`, `approved`, `in progress`, `done`, `deferred`. Below it, sections `## P0 — …`, `## P1 — …`, `## P2 — …`, each requirement as `### R-NNN <name>` with one sentence and a check list of acceptance criteria; each criterion ends with ` — ` and the change-id(s) that deliver it, checked once archived. This replaces a separate coverage table.
- Decisions: `ID | Decision | Status | Supersedes | Date | Change-id`. Status: `proposed`, `accepted`, `rejected`, `superseded → AD-NN`. A `proposed` AD has an owner: an open Inbox `decision` row that names it and says what it blocks. Below it `## Rationale` with `### AD-NN <short title>` and `**Why:** … **Against the spec:** …` (longer ADRs add context, considered options and consequences). Fill Date and Change-id only where a source proves them; leave `–` otherwise.
- Tracker: `Change-id | Capability | R | Depends on | Status | Commit | Date`, usually followed by `Wave` and `Boards`, and then by the cost columns `Model | Forecast | Actual` (a doc from `/init` or `/genesis` has them; `/readiness` adds them to an older doc with `doc-ops.py column`). Status: `proposed`, `in progress`, `waiting at gate G<n>`, `archived`, `rejected`, `paused`. Blocks are never stored in a column: `/route` derives them (dependency from `Depends on`, design from `Boards` against Design › Screens, decision from `decision` rows in the Inbox). Before the build `Model` is the user's: empty (`–`) lets the router choose (`forecast.py model`), `sonnet` or `opus` overrides it for that change. `Forecast` is written when a change is planned (`<size> · <model> · $<usd>`, `forecast.py estimate`). After the archive `/doc-push` writes all three from the change's `## Cost` (`forecast.py cells`): `Model` the model that built it, `Forecast` the one frozen at the claim (`.claude/ship/<id>/forecast.json`), `Actual` `$<usd> (<±n %>, <category>)` against that forecast.
- Tracker archive: the same columns. `/doc-push` moves `archived` and `rejected` rows older than 14 days here once ten or more qualify, so the active Tracker stays small enough to read at once. A change-id in `Depends on` that is no longer in the Tracker is archived (the repo's `openspec/changes/archive/*-<change-id>` is the proof).
- Journal › Releases (table at the top of Journal): `Build | Date | Changes | Fixes | Note`, newest first. Changes = change-ids archived since the previous build, Fixes = one short line per `Delivery: fix` commit (see `doc-sync`), Note = what the user said about the release, or `–`.
- Design › Screens: `Board | File | R | Route | Note` (Board = title, File = the board's file stem on the canvas, or the image's path relative to the doc folder in a Markdown doc without a canvas; a board that is planned but not drawn has `–` there and `not drawn` in Note).

## Delivery › Briefs — the brief

One brief per change, under a heading that is the change-id in code (`` ### `add-export-pdf` ``). A change without a brief is never "Ready". Same lines in every project:

```
**Scope:** what the change delivers, in the user's terms.
**Out of scope:** what it deliberately leaves out.
**Done when:** one checkable sentence; it becomes a scenario of the spec.
**Verification:** V1 | V2 | V3 | V4 (levels in `doc-sync`), what proves it, and for V3 and V4 "after archive" when the user agreed to verify after the change is archived.
**AD:** the decisions it stands on. **Boards:** the board titles, or `no board`.
**Size:** S | M | L, and in brackets `spike`, `protocol`, `format`, `journal` or `performance` when it is one — why, in a few words.
**Pre-answered:** (optional, written by `/readiness` with the user) G<n>: the answer; G<n>: …
```

**Size** is the forecast's input (`forecast.py`): S ≤ 2 days, M ≤ 1 week, L more, of AI-first work; an L is a candidate for splitting. The tag in brackets is what the model router reads: only those five kinds of change get the heavy model, never a change that is merely large. A brief without a Size line is forecast as M with a warning. **Pre-answered** settles gates before the build, so a wave does not stop on them: the builder applies the answer when the situation is the one named and records it under Agent decisions. It never covers money, accounts, contracts, secrets, the data of real users or a security warning.

"Verification" is where quality is decided before the build: a change the user can see is at least V2 (the agent and a reviewer look at the result against the boards), and whatever only the user can check (a device, playing it with children, a week of real data) is named here, not discovered at the end.

## Delivery › Protocol — gates and checks are two lists

- **Gates** `G1`…`Gn` (`## Gates`): the only reasons a build stops and asks the user. Each is a situation, not a step: the scope cannot be met as written, a new dependency, real data or accounts, anything outside the repo, privacy, three failed attempts, a missing or contradictory board. Keep these meanings in every project (a project adds its own after them): the delivery skills speak of the scope gate, the stuck gate and the design gate by meaning, whatever their numbers are.
- **Checks** (`## Checks` or "Done means"): what must hold before any change is archived (build green, new behaviour tested, screenshots of each board compared, a run on the device for a change with gameplay). These are work and evidence, never questions. Written as gates they get skipped with "not run"; written as checks they are done or the change is not archived.
- **Verifications** (`## Verifications`): which of the project's checks only the user can do, and where (which device, which account). The brief's "Verification" line refers to them.

## Design › Principles — the quality bar

A short list the builder and the reviewer both get: the platform conventions the product keeps (the system's navigation, tab bar, sheets and alerts; dark mode; text that scales; a first run on a clean install), what this product never does, and the tokens and rules that are the contract. A decision to depart from a platform convention is an AD the user accepted, never an agent's own choice.

## Design canvas conventions

Pages, in this order: `Current`, `Design system`, `Explore`, `Archive` (in the project's language); `launch` opens on Current. Store screenshots, marketing visuals and other non-app artwork go to an extra page `Marketing` after Explore, never onto Current.

- `Current` holds exactly one board per screen state. Its TITLE is the stable `Screen.State` ID (Draft, Draft.Focus, Review.Learn). Never rename board files: boards import each other by file name (`<dc-import name="DraftV3">`), so a rename breaks them. The title → file mapping lives in Design › Screens. This page is what the design gate compares against.
- Explorations live in `Explore`. When one wins: record it as an AD, give the winning board its stable title and move it to `Current`; move the losers and the "pick one" board to `Archive` with a title saying what was chosen (`Paper — chose Proposed #FDFDFB (AD-28)`).
- `Archive` keeps superseded boards; when another board still imports one, say so in its row title.
- Each page row gets one `title1` note; a blue sticky on Current and Explore explains the rule above.
- This restructuring changes only `project/canvas.json` (titles, `page`, x/y, notes, pages, launch); board files stay untouched.

A Markdown doc without a canvas keeps the same idea in files: one image per board on Current, its path in Design › Screens; explorations and superseded boards are not kept in the doc folder. `/design` needs a canvas and says so.

## Working with the Claude Docs connector (claude-docs only)

The exact call shapes that work, and the fix for each refusal seen in practice, are in the `doc-sync` skill's `references/docs-ops.md`. Read it once per session (and again after a compaction) next to the connector's own `guide`.

- In a repo with the delivery plugin, read through the snapshot (`doc-sync` › Snapshot): export a tab as Markdown and let the scripts parse it. In chat, or without the plugin's hook, never pull a tab whole: doc `read` (tab list) → Map → `outline` projection of the tab you need → `view` with `parentId` for one table or list, or `search` for a term. Tabs are 50–100k characters as XML.
- Before editing a tab read earlier, `read` it with `{"kind":"view","sinceRev":<rev>}`; an empty diff means your ids and hashes are still valid.
- There is no cross-tab move. Moving a section = write it into the target tab (markdown in a `batch` create or an `insert`), then `delete` the source blocks with `ifRev` (several ids, one op). An embedded chart or diagram moves by inserting a block `{"type":"embed","ref":"node/<widget id>"}` in the target.
- A delete that would orphan a comment thread is refused (`anchors_affected`). Read the thread; if its content is preserved elsewhere, resend that op with `"allowDetach": true` and reply in the thread (Docs `create` utterance, parent = thread root) saying where the content went.
- Mention chips store the tab's name at insert time. Create and rename tabs FIRST, then insert chips: a chip to a tab born in the same batch gets no label, and renaming a tab leaves older chips stale. Fix a stale chip by replacing its paragraph with the same markdown and a fresh mention.
- Rename, reorder and nest tabs in one `project` patch; renaming keeps a tab's comments, so prefer turning an existing tab into its new role over recreating it.

A Markdown doc is edited as files: `doc-ops.py` writes table cells and rows, everything else is an ordinary edit of the file; a move between tabs is a cut from one file and a paste into the other in the same commit. Renaming a tab renames its file and every relative link to it.

## Creating a new project doc

`/init` sets a project up and creates the skeleton: the nine core tabs with their headers in the project's language, `Nothing yet.` where empty, Map with an empty Inbox, the `Product doc:` line and the state file (for a Markdown doc `init.py apply` writes the files and the folder's `README.md`). For a new product from an idea, `/genesis` runs that and fills it: Product, Requirements, Architecture and Decisions, Design › Principles and Screens, Roadmap, and a Tracker with a brief and a forecast for every change of the first phase. Without either, or to fill the skeleton by hand:

1. Claude Doc: load the Claude Docs instructions (`guide` topic.instructions/index) as the connector requires, then birth the doc with the nine core tabs and their headers, Map first with an empty Inbox, orders set. Markdown doc: create the folder with one file per core tab (`00-Map.md` … `08-Journal.md`, sub-tabs `03.1-Decisions.md`, `05.1-Protocol.md`, `05.2-Tracker.md`, `05.3-Briefs.md`), each with its `# <tab>` heading and header, a short `README.md` saying what the folder is, and `Product doc: <folder>/` in `CLAUDE.md`. The archives (`00.1-Inbox archive.md`, `05.4-Tracker archive.md`) come with the first archive move. No modules yet.
2. Fill Product and Requirements from the conversation; leave the rest as `Nothing yet.`
3. Fill Map › Tabs last, after all tabs exist with their final names (chips in a Claude Doc, relative links in a Markdown doc).
4. Create the Design canvas only when the first screen is designed; add its link to Map and Design (`Design canvas:` in `CLAUDE.md`). A Markdown doc may stay without one.
5. Add a module the first time its domain has real content (usually Go-to-market before the first release).

A doc created this way is on doc-sync schema 2 from the start (the Inbox has the `Kind` column) and never needs `doc-migrate`.

## Migrating an existing doc

Into this structure, from a doc that does not follow it. The steps are written for a Claude Doc; in a Markdown doc the same steps are edits and renames of files, in one commit per step.

1. Read the doc's tab list and each tab's outline. Build a mapping old section → new tab (core tab, sub-tab, module or Journal, per Extending the structure) and show it to the user before moving anything.
2. Collect every decision stated anywhere (including inside a technical-approach section, module tables, "Decided" tables, pricing and launch sections, open questions marked resolved) and reconcile them into Decisions. Duplicates map to the existing AD; conflicting statements are listed to the user with a proposed winner, never picked silently. What cannot be verified from the doc becomes an Inbox item.
3. Decide which existing tab becomes which new tab: keep the one holding the largest block of content in place under its new name (a sprint tab becomes Briefs, the spec tab becomes Product, a launch tab becomes Go-to-market) and move the smaller sections out of it.
4. Split mixed tabs by lifecycle: the valid state goes to the core tab or module, dated checklists and "today and tomorrow" plans go to Journal, platform facts go to Knowledge.
5. Create the new tabs with full content, one `batch` per tab or small group, placement included.
6. Edit the existing tabs: header, pointer sentences with chips to where content moved, conflict fixes, then delete the moved blocks.
7. Replace ordinal delivery numbers with change-id slugs (old number in an `Originally` column of Tracker if it is referenced anywhere); move dated status prose into Tracker rows; let `/doc-push` backfill Commit and Date.
8. Restructure the canvas pages and board titles as above.
9. Patch names, orders and nesting of all tabs, then fix stale chips, then fill Map.
10. Check the outline of every edited tab against the mapping. Old tabs that end up empty are deleted only after the user confirms.
11. Finish with a Journal entry `Migration to project-docs, YYYY-MM-DD` listing ID changes, merged decisions, resolved conflicts and open Inbox items.
