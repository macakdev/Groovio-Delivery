# Glossary

> The words the plugin, its reports and this wiki use, in alphabetical order.

| Term | Meaning |
|---|---|
| **Actual** | What a change really cost at API price and in tokens, measured before its archive from its workers and reviewer (or the session that built it inline) and written into its `## Cost` section next to the forecast. Also the Tracker column `doc-push` fills from it. See [Cost](cost.md). |
| **AD** | An architecture or product decision, `AD-NN`, in Architecture › Decisions. Never edited in meaning: a change of mind is a new AD that supersedes the old one. |
| **Agent decisions** | A section of a change's `design.md` where the builder records what it decided on its own, without a gate, for you to review. |
| **Archive** | `openspec archive`: the change's spec deltas become the current specs and the change folder moves to `openspec/changes/archive/`. The router's proof that a change is done. |
| **Backend** | Where the product doc lives: a Markdown folder or a Claude Doc. |
| **Base branch** | `ship.base`: the branch changes are merged into, by fast-forward. |
| **Board** | One screen state of the design, `Screen.State`, on the Design canvas or as an image file. |
| **Brief** | The task of one change in Delivery › Briefs: scope, out of scope, done when, verification, decisions, boards, size, and optionally pre-answered gates. No brief, no build. |
| **Bucket** | A group in the router's report: ready, waiting on you, no brief, waiting on design, waiting on a dependency, … In a forecast: the archived changes of one size, model and visibility, whose costs calibrate the next forecast once there are five. |
| **Calibration** | Forecasts taking their price from the `## Cost` sections of archived changes instead of the priors, per bucket; `forecast.py calibrate` reports how far off they were. |
| **Change** | One OpenSpec change, named by its change-id (`add-export-pdf`): the only delivery ID. |
| **Check** | Something that must hold before archive, listed in Delivery › Protocol. Work and evidence, never a question. |
| **Check slot** | One of `ship.slots` places a heavy command must hold to run, shared by every worktree and session. |
| **Claim** | Setting a change to `in progress` in the doc before it is built, so no one else starts it. |
| **Context pack** | `.claude/ship/<id>/brief.md`: everything a builder or reviewer needs about one change, built by `pack.py`, so none of them reads the doc. |
| **Critical path** | The longest chain of open changes linked by `Depends on`. |
| **Evidence** | Screenshots or scenario runs the builder looked at, named in `design.md` under `## Evidence`, each with what it shows. |
| **Exclusive step** | A check that needs the machine to itself: it waits until no slot is held. |
| **Forecast** | What a change will cost at API price and in tokens, with a range, from its Size, the router's model and whether it is visible. Written into the Tracker's `Forecast` cell when the change is planned, and frozen in `.claude/ship/<id>/forecast.json` at the claim. See [Cost](cost.md). |
| **Gate** | `G<n>` in Delivery › Protocol: the only situations in which a build stops and asks you. |
| **Genesis** | The lane that defines a new product from an idea in one run: research, a critic, one checkpoint with you, the skeleton and its check, a planned and forecast first phase in the doc. See [`genesis`](skills/genesis.md). |
| **Git common dir** | The `.git` folder shared by the main checkout and every worktree. The mirror, the snapshot and the slots live there. |
| **Heavy command** | A command that loads the machine (a full test suite, a build, a browser run), matched by `ship.heavy`; it must run in a slot. |
| **Inbox** | The queue in Map: `change`, `decision`, `review` and `verify` rows. |
| **Integrator** | The main thread of a wave: it claims, packs, spawns workers, integrates one change at a time and is the only doc writer. |
| **Key / label** | Scripts use language-neutral keys (`archived`); the doc shows the labels of its language (`archivované`). |
| **Lane** | A skill with a fixed procedure for one kind of work: `route`, `ship-change`, `fix`, … |
| **Mirror** | `<git common dir>/groovio/tracker.json`: the Tracker, priorities, boards and open Inbox rows as JSON, for the router. A cache. |
| **Model router** | `forecast.py model`: picks a worker's model. Your Tracker `Model` cell wins; otherwise the heavy model only for a spike or a Size tag `protocol`, `format`, `journal`, `performance`. |
| **Pre-answered gate** | A gate you answered before the build, in the brief's `**Pre-answered:**` line (written by `readiness`). The builder applies the answer when the situation is the one named and does not stop. Never for money, accounts, contracts, secrets, real users' data or a security warning. See [Gates and review](gates-and-review.md#pre-answered-gates). |
| **Protocol** | Delivery › Protocol in the doc: the gates, the checks and the verifications of the project. |
| **Readiness** | The lane that audits the Tracker before a wave, settles in one sitting everything a worker would stop on, writes the answers into the briefs and reports the wave's forecast. See [`readiness`](skills/readiness.md). |
| **Reference skill** | A skill the lanes load for its rules: `ship`, `doc-sync`, `project-docs`. |
| **Reviewer** | `ship-reviewer`: a fresh agent that reads the brief, the diff and the evidence, never the builder's reasoning. |
| **Schema 2** | The current doc layout: an Inbox with a `Kind` column. Older Claude Docs move to it once with `doc-migrate`. |
| **Size** | The brief's `**Size:**` line: S (up to 2 days of AI-first work), M (up to a week) or L (more), with a tag in brackets only for `spike`, `protocol`, `format`, `journal` or `performance`. The forecast's input; the tag decides the model. |
| **Snapshot** | The doc as local Markdown: a Markdown doc's own files, or a Claude Doc's exported tabs stored by the hook. |
| **Tracker** | Delivery › Tracker: one row per change with its state, requirements, dependencies and boards. |
| **Variance** | How far the actual cost is from the frozen forecast, in percent. Above double or below half of it (`ship.forecast.variance`, default 100 %) the archive needs a category (`scope`, `rework`, `gate`, `restart`, `context`, `model`, `estimate`, `env`, `other`) and one sentence of reason. |
| **Verification level** | V1 automatic checks, V2 looking at the result, V3 a device or play, V4 time and real data. |
| **Visible change** | One you can see: it names boards, says it has no board, or touches `ship.ui.paths`. It needs evidence and a review. |
| **Wave** | Several ready changes built side by side by workers, integrated one at a time. |
| **Worker** | `ship-worker`: a subagent that builds one change in its own worktree from a context pack, in two runs (propose, then apply). |
| **Worktree** | A separate git checkout of a change branch under `.claude/worktrees/<id>/`. |
