# Product doc

> One doc per product holds the intent: what to build, why, what was decided and where delivery stands. The repo's `openspec/` is the execution copy. The structure is the same in every project and every language.

The full rules are in the [`project-docs`](skills/project-docs.md) skill. This page is the user's view.

## Two backends

The `Product doc:` line of your project's `CLAUDE.md` picks one.

| | Markdown folder (default) | Claude Doc |
|---|---|---|
| `CLAUDE.md` | `Product doc: product/` | `Product doc: https://claude.ai/…` |
| Where | One file per tab in the repo, versioned with the code | A shared doc on claude.ai with tabs and comments |
| Reading | The scripts read the files directly | Tabs are exported as Markdown; the [`doc-snapshot.py`](scripts/doc-snapshot.md) hook stores them and puts one line into the context |
| Writing | [`doc-ops.py`](scripts/doc-ops.md) writes cells and rows into the files; the main thread commits them on the base branch | `doc-ops.py` prints the exact connector call, which Claude sends |
| Needs | Nothing | The Claude Docs connector |
| Design canvas | Optional (`Design canvas:` line); without one, boards are image files | Optional (`Design canvas:` line) |

## Tabs

Nine core tabs, always in this order. A Markdown doc names its files by the label with an ordering prefix; the prefix only sorts them.

| File | Tab | Holds |
|---|---|---|
| `00-Map.md` | Map | Links, the **Inbox**, the tab registry, the ID glossary. Sub-tab Inbox archive (`00.1-`) |
| `01-Product.md` | Product | Summary, problem, persona, goals, non-goals, user stories, success metrics, risks. Sub-tab Business analysis when the [`business-analyst`](skills/business-analyst.md) lane ran; sub-tab Discovery (always `working`: the demand map, the sources, the critic's objections not accepted) when [`genesis`](skills/genesis.md) defined the product |
| `02-Requirements.md` | Requirements | The overview table of every `R-NNN`, then one section per requirement with its acceptance criteria |
| `03-Architecture.md` | Architecture | The current state only. Sub-tab **Decisions** (`03.1-`): the decision register |
| `04-Design.md` | Design | The board map (Screens), tokens, principles, chosen variants |
| `05-Delivery.md` | Delivery | Sub-tabs **Protocol** (`05.1-`: gates and checks), **Tracker** (`05.2-`), **Briefs** (`05.3-`), Tracker archive (`05.4-`) |
| `06-Roadmap.md` | Roadmap | Phases, future changes, ideas |
| `07-Knowledge.md` | Knowledge | Reference facts, each with a date and a source |
| `08-Journal.md` | Journal | Releases first (one row per release, written by [`release`](skills/release.md)), then history |

Optional **modules** sit after Roadmap (`06.91-` … in a Markdown doc): Go-to-market, Monetization, Support, Privacy and legal, Analytics. A tab a project does not need yet holds its header and `Nothing yet.`

Every tab starts with a header:

```
**Authority:** canonical | working | historical · **Valid as of:** YYYY-MM-DD

**For the agent:** <2–3 sentences: what is valid here, what to read next>
```

`canonical` is the truth the agent follows; `working` is exploration and binds nothing; `historical` is a record.

## IDs

| Kind | Format | Example |
|---|---|---|
| Requirement | `R-NNN` | `R-012` |
| Decision | `AD-NN` | `AD-07` |
| Change | OpenSpec change-id | `add-export-pdf` |
| Gate | `G<n>` | `G3` |
| Board | `Screen.State`, the board's title on the canvas | `Draft.Focus` |
| Inbox item | `IN-NNN` | `IN-004` |
| Business-analysis proposal | `BA-NN` | `BA-03` |

IDs are never reused or renumbered. A changed decision gets a new AD that supersedes the old one.

## The Tracker

`Change-id | Capability | R | Depends on | Status | Commit | Date`, usually followed by `Wave` and `Boards`, then the cost columns `Model | Forecast | Actual`.

| State | Meaning |
|---|---|
| `proposed` | Planned. The only state a lane may start. |
| `in progress` | A session or a wave is building it |
| `waiting at gate G<n>` | Stopped at a gate; waits for your answer |
| `archived` | Built, proven, archived and merged |
| `rejected` | Will not be built |
| `paused` | Parked by you; never offered |

What blocks a change is never stored in a column. The router derives it from `Depends on`, from `Boards` against Design › Screens, from open `decision` rows in the Inbox, and from whether Briefs has a brief. Old rows move to the Tracker archive once ten or more `archived` or `rejected` rows are older than 14 days.

The three cost columns are optional. A doc from [`init`](skills/init.md) or [`genesis`](skills/genesis.md) has them; [`readiness`](skills/readiness.md) adds them to an older Tracker. Without them everything works, and the forecast and actual cost live only in reports and in each archived change's `## Cost`.

| Column | Written by | Holds |
|---|---|---|
| `Model` | You | Empty (`–`) lets the router choose the workers' model; `sonnet` or `opus` overrides it for that change. After the archive [`doc-push`](skills/doc-push.md) writes the model that built it |
| `Forecast` | The lane that plans the change ([`doc-sync`](skills/doc-sync.md), [`readiness`](skills/readiness.md), [`genesis`](skills/genesis.md)) | `<size> · <model> · $<usd>`, e.g. `M · sonnet · $3.00`. After the archive [`doc-push`](skills/doc-push.md) replaces it with the forecast frozen at the claim, e.g. `M · opus · inline · $9.00` |
| `Actual` | [`doc-push`](skills/doc-push.md), after the archive | `$<usd> (<±n %>, <category>)`, from the change's `## Cost` |

The actual cost is measured against the forecast frozen when the change was claimed, never against a later edit of the cell. See [Cost](cost.md).

## Briefs

One brief per change, under a heading that is the change-id. **A change without a brief is never ready.** A worker in a wave never writes its own task; an inline `ship-change` may draft a missing brief, but shows it to you once before it counts.

```
### `add-export-pdf`
**Scope:** what the change delivers, in the user's terms.
**Out of scope:** what it deliberately leaves out.
**Done when:** one checkable sentence; it becomes a scenario of the spec.
**Verification:** V1 | V2 | V3 | V4, what proves it, and "after archive" when you agreed to verify later.
**AD:** the decisions it stands on. **Boards:** the board titles, or `no board`.
**Size:** S | M | L, with `(spike)`, `(protocol)`, `(format)`, `(journal)` or `(performance)` when it is one — why, in a few words.
**Pre-answered:** (optional) G<n>: the answer; G<n>: …
```

The verification levels are explained in [Gates, evidence and review](gates-and-review.md#verification-levels).

**Size** is the forecast's input: S is up to 2 days of AI-first work, M up to a week, L more (and a candidate for splitting). A brief without it is forecast as M with a warning, and [`readiness`](skills/readiness.md) lists it as a fix. The tag in brackets is what the model router reads: only those five kinds of change get the heavy model, never one that is merely large. See [Cost](cost.md).

**Pre-answered** is written by [`readiness`](skills/readiness.md) with you. It settles the gates it names before the build, so a wave does not stop on them, and never covers money, accounts, contracts, secrets, the data of real users or a security warning. See [Gates, evidence and review](gates-and-review.md#pre-answered-gates).

## The Inbox

One queue in Map: `ID | Date | Kind | Item | Refs | Status | Change-id`.

| Kind | Who acts | Status flow | Change-id |
|---|---|---|---|
| `change` | The agent, by shipping | `new` → `taken` → `done` (or `rejected`) | The change that delivers it |
| `decision` | You: decide, approve, or act outside the repo | `new` → `done` (or `rejected`) | Every change it blocks, or `–` |
| `review` | You, optionally: confirm what a push wrote | `to review` → `done` | The change the push was about |
| `verify` | You: check a shipped change where only you can | `new` → `done` | The archived change to verify |

A `decision` row blocks the changes it names until you answer it with [`decide`](skills/decide.md). `review` and `verify` rows never block anything. Rows written by a push start with `From CLI:`.

## How a feature gets in

Say it, in chat or in the CLI: "I want a feature …", "add to the plan …". [`doc-sync`](skills/doc-sync.md) writes, one feature at a time:

- a requirement `R-NNN`, status `approved`, with 2–5 acceptance criteria;
- the brief, with its Size line;
- a Tracker row in state `proposed`, with its forecast when the Tracker has the `Forecast` column;
- an Inbox row of kind `change`;
- an AD for each decision you stated, and a `decision` Inbox row for one it had to assume when a wrong guess would be expensive.

No OpenSpec proposal yet: it is written from the brief when the change is shipped. With a Markdown doc these writes are committed on the base branch. "Someday" ideas go only to Roadmap.

A whole new product is not captured feature by feature. [`genesis`](skills/genesis.md) fills the doc in one run, in two parts: first the definition (Product, Requirements, Architecture and Decisions, Design › Principles and Screens, Roadmap, Protocol, Product › Discovery), before anything is planned or built; then, after its architecture gate, the skeleton and the plan, a Tracker with a brief and a forecast for every change of the first phase.

## The sync state

`.claude/doc-state.json` (committed) remembers the last pull and the last pushed commit, so [`doc-pull`](skills/doc-pull.md) reports only what changed and [`doc-push`](skills/doc-push.md) writes only what was not written yet. More in [Files the plugin keeps](files.md).
