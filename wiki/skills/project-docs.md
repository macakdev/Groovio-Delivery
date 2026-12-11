# project-docs

> The one structure every product doc follows, in any language and on either backend: the tabs and their order, the IDs, the tab header, the table columns, the brief, the gates and checks, and the Design canvas conventions.

| | |
|---|---|
| Kind | Reference skill |
| Start | Loaded by the lanes that read or write the doc. Ask directly to create, migrate or restructure a product doc. |
| Starts on its own | Yes, when you ask to create, migrate or restructure a product spec. Lanes load it for the shape of a brief, a row or a canvas page. |
| Reads | Nothing on its own. To migrate a doc, the doc's tab list and outlines. |
| Writes | Nothing on its own. When you ask it to create or migrate a doc, the doc (and the Design canvas page map). |
| Source | [`skills/project-docs/SKILL.md`](../../skills/project-docs/SKILL.md) |

## When to use it

- You want to know where something belongs in the doc, or why the scripts read it the way they do.
- You fill a new doc skeleton, add a module, or reshape a doc that does not follow the structure yet.

Not for setting up a project: [`init`](init.md) creates the skeleton (the nine core tabs with headers, an empty Inbox, the `Product doc:` line and the state file). Not for moving an older Claude Doc to schema 2: that is [`doc-migrate`](doc-migrate.md). The rules for reading and writing the doc are in [`doc-sync`](doc-sync.md).

## What it governs

### Languages and backends

The labels (tabs, columns, values, brief lines) come from the project's language, `ship.lang`, through `locale/<lang>.json` or the project's `.claude/groovio-locale.json`. Tabs, columns, their order and the IDs are identical in every language; only the words differ. Never rename a label locally: the scripts read the doc by these positions and labels. See [Languages](../languages.md).

The `Product doc:` line in `CLAUDE.md` picks the backend:

| | Claude Doc | Markdown doc |
|---|---|---|
| `Product doc:` | A claude.ai link | A folder in the repo, e.g. `product/` |
| A tab is | A doc tab with an `order` (`a0`…`a8`, sub-tabs `b1`, `b2`, …) | A file named by its label with an ordering prefix (`00-Map.md`, `05.2-Tracker.md`), first heading `# <tab label>` |
| Boards | On the Design canvas | On a Design canvas if there is one, otherwise image files referenced from Design › Screens |

### The tabs, in fixed order

| Order | File | Tab | Holds |
|---|---|---|---|
| a0 | `00-Map.md` | Map | Links, the **Inbox**, the tab registry, the ID glossary. Sub-tab Inbox archive (`00.1-`). |
| a1 | `01-Product.md` | Product | Summary, problem, persona, goals, non-goals, user stories, success metrics, risks |
| a2 | `02-Requirements.md` | Requirements | The overview of all `R-NNN`, then one section per requirement with its acceptance criteria |
| a3 | `03-Architecture.md` | Architecture | Current state only. Sub-tab **Decisions** (`03.1-`), the decision register. |
| a4 | `04-Design.md` | Design | The canvas link, the board map (Screens), tokens and rules, chosen variants, deviations |
| a5 | `05-Delivery.md` | Delivery | A short hub. Sub-tabs Protocol (`05.1-`), Tracker (`05.2-`), Briefs (`05.3-`), Tracker archive (`05.4-`). |
| a6 | `06-Roadmap.md` | Roadmap | Phases with gates, named future changes, the idea bank |
| a7 | `07-Knowledge.md` | Knowledge | Reference knowledge, each item with `Verified on <date>` and a source |
| a8 | `08-Journal.md` | Journal | The Releases table first, then launch, pricing history, campaigns. Append-only, newest first. |

A core tab a project does not need yet is created with its header and one line `Nothing yet.`, so the structure stays identical.

### Extending the structure

The nine core tabs never change name or order. New material goes, in this order of preference:

1. **A sub-tab** under the core tab of the same kind. The business analysis of [`business-analyst`](business-analyst.md) is Product › Business analysis. The discovery [`genesis`](genesis.md) ran for a new product (the demand map, the sources, the critic's objections not accepted) is Product › Discovery, always `working`.
2. **A module** for a domain with its own life: Go-to-market, Monetization, Support, Privacy and legal, Analytics (orders `a6m1`…`a6m5`, files `06.91-`…`06.95-`). Created only when there is real content. Decisions made in a module are AD rows; anything it changes that ships with the app gets an Inbox row.
3. **A separate doc** for another audience or for material shared by several products, linked from Map.

### Tab header

Every tab starts with `**Authority:** canonical | working | historical · **Valid as of:** YYYY-MM-DD` and a 2–3 sentence `**For the agent:**` line. `canonical` is the truth, `working` is exploration and binds nothing, `historical` is record only.

### IDs

| Kind | Format | Example |
|---|---|---|
| Requirement | `R-NNN` | `R-012`, never reused or renumbered |
| Decision | `AD-NN` | `AD-07`, superseded, never edited in meaning |
| Change | OpenSpec change-id | `add-permanent-delete`, the only delivery ID |
| Gate | `G<n>` | `G3`, defined in Delivery › Protocol |
| Board | `Screen.State` | `Draft.Focus`, the board's title on the canvas |
| Inbox item | `IN-NNN` | `IN-004` |
| Business-analysis proposal | `BA-NN` | `BA-03` |

### One fact, one place

A decision lives only in Decisions; other tabs cite the AD. A changed decision is a new AD that supersedes the old one, and the old value is fixed everywhere in the same pass. Delivery state lives only in the Tracker, requirement status only in the Requirements overview. Open questions go to the Inbox, never to a list inside a tab.

### Tables and the brief

The skill fixes the columns of Map › Inbox, the archives, Map › Tabs, the ID glossary, Requirements › Overview, Decisions, the Tracker, Journal › Releases and Design › Screens, and the values of every Status column. A project may add columns after the fixed ones. In a Markdown doc every table is a pipe table, one row per line.

Every change has one brief in Delivery › Briefs, under its change-id, with the same lines everywhere: **Scope**, **Out of scope**, **Done when**, **Verification** (V1 to V4, see [`doc-sync`](doc-sync.md)), **AD**, **Boards** and **Size**, plus an optional **Pre-answered** line. A change without a brief is never "Ready" in [`route`](route.md).

- **Size:** `S | M | L`, and in brackets `spike`, `protocol`, `format`, `journal` or `performance` when it is one, then why in a few words. S is up to 2 days, M up to a week, L more, of AI-first work; an L is a candidate for splitting. It is the forecast's input ([`forecast.py`](../scripts/forecast.md)); a brief without it is forecast as M with a warning. The tag is what the model router reads: only those five kinds get the heavy model, never a change that is merely large.
- **Pre-answered:** `G<n>: the answer; G<n>: …`, written by [`readiness`](readiness.md) with you. It settles those gates before the build, so a wave does not stop on them: the builder applies the answer when the situation is the one named and records it under Agent decisions. It never covers money, accounts, contracts, secrets, the data of real users or a security warning.

The Tracker's fixed columns are usually followed by `Wave` and `Boards`, and then by the cost columns `Model | Forecast | Actual`. A doc from [`init`](init.md) or [`genesis`](genesis.md) has them; [`readiness`](readiness.md) adds them to an older doc with [`doc-ops.py`](../scripts/doc-ops.md) `column`. `Model` is yours: empty (`–`) lets the router choose, `sonnet` or `opus` overrides it for that change. `Forecast` is written when a change is planned (`<size> · <model> · $<usd>`), `Actual` by [`doc-push`](doc-push.md) from the archived change's `## Cost` (`$<usd> (<±n %>, <category>)`). The actual cost is measured against the forecast frozen at the claim, never a later edit of the cell. See [Cost](../cost.md).

### Delivery › Protocol

Two lists, kept apart:

- **Gates** `G1`…`Gn`: the only reasons a build stops and asks you (scope cannot be met, a new dependency, real data or accounts, something outside the repo, privacy, three failed attempts, a missing or contradictory board).
- **Checks**: what must hold before any change is archived. Work and evidence, never questions.

A third list, **Verifications**, names what only you can check, and where. See [Gates and review](../gates-and-review.md).

### Design canvas

Pages in this order: Current, Design system, Explore, Archive (in the project's language), plus Marketing for non-app artwork. Current holds exactly one board per screen state, titled with its `Screen.State`. Explorations live on Explore; the winner moves to Current and the rest to Archive with a title saying what was chosen. Board files are never renamed, because boards import each other by file name. [`design`](design.md) follows these rules.

### Working with the connector

For a Claude Doc: read through the snapshot, never a whole tab; there is no move between tabs (write into the target, then delete the source); create and rename tabs before inserting mention chips. The exact call shapes are in [`doc-sync`](doc-sync.md)'s connector sheet. A Markdown doc is edited as files: a move between tabs is a cut and a paste in one commit, and renaming a tab renames its file and every link to it.

## Creating or migrating a doc

- **Creating:** [`init`](init.md) makes the skeleton (for a Markdown doc, [`init.py`](../scripts/init.md) writes the files and a `README.md` for people). Then Product and Requirements are filled from the conversation, Map › Tabs last. For a new product from an idea, [`genesis`](genesis.md) runs that setup and fills it: Product, Requirements, Architecture and Decisions, Design › Principles and Screens, Roadmap, and a Tracker with a brief and a forecast for every change of the first phase. The canvas comes with the first designed screen; a module with its first real content. A doc made this way is on schema 2 from the start and never needs [`doc-migrate`](doc-migrate.md).
- **Migrating an existing doc** into this structure: the skill first shows you a mapping of old sections to new tabs, before anything moves. Conflicting decisions are listed with a proposed winner, never picked silently. Old tabs left empty are deleted only after you confirm. It ends with a Journal entry listing ID changes, merged decisions and open Inbox items. In a Markdown doc each step is one commit.

## Related

- [Product doc](../product-doc.md): the same structure, from the user's side.
- [`doc-sync`](doc-sync.md): how the doc is read, written and kept in step.
- [Configuration](../configuration.md): `ship.lang` and the `Product doc:` and `Design canvas:` lines.
