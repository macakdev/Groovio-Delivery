# Glossary

> The words the plugin, its reports and this wiki use, in alphabetical order.

| Term | Meaning |
|---|---|
| **AD** | An architecture or product decision, `AD-NN`, in Architecture › Decisions. Never edited in meaning: a change of mind is a new AD that supersedes the old one. |
| **Agent decisions** | A section of a change's `design.md` where the builder records what it decided on its own, without a gate, for you to review. |
| **Archive** | `openspec archive`: the change's spec deltas become the current specs and the change folder moves to `openspec/changes/archive/`. The router's proof that a change is done. |
| **Backend** | Where the product doc lives: a Markdown folder or a Claude Doc. |
| **Base branch** | `ship.base`: the branch changes are merged into, by fast-forward. |
| **Board** | One screen state of the design, `Screen.State`, on the Design canvas or as an image file. |
| **Brief** | The task of one change in Delivery › Briefs: scope, out of scope, done when, verification, decisions, boards. No brief, no build. |
| **Bucket** | A group in the router's report: ready, waiting on you, no brief, waiting on design, waiting on a dependency, … |
| **Change** | One OpenSpec change, named by its change-id (`add-export-pdf`): the only delivery ID. |
| **Check** | Something that must hold before archive, listed in Delivery › Protocol. Work and evidence, never a question. |
| **Check slot** | One of `ship.slots` places a heavy command must hold to run, shared by every worktree and session. |
| **Claim** | Setting a change to `in progress` in the doc before it is built, so no one else starts it. |
| **Context pack** | `.claude/ship/<id>/brief.md`: everything a builder or reviewer needs about one change, built by `pack.py`, so none of them reads the doc. |
| **Critical path** | The longest chain of open changes linked by `Depends on`. |
| **Evidence** | Screenshots or scenario runs the builder looked at, named in `design.md` under `## Evidence`, each with what it shows. |
| **Exclusive step** | A check that needs the machine to itself: it waits until no slot is held. |
| **Gate** | `G<n>` in Delivery › Protocol: the only situations in which a build stops and asks you. |
| **Git common dir** | The `.git` folder shared by the main checkout and every worktree. The mirror, the snapshot and the slots live there. |
| **Heavy command** | A command that loads the machine (a full test suite, a build, a browser run), matched by `ship.heavy`; it must run in a slot. |
| **Inbox** | The queue in Map: `change`, `decision`, `review` and `verify` rows. |
| **Integrator** | The main thread of a wave: it claims, packs, spawns workers, integrates one change at a time and is the only doc writer. |
| **Key / label** | Scripts use language-neutral keys (`archived`); the doc shows the labels of its language (`archivované`). |
| **Lane** | A skill with a fixed procedure for one kind of work: `route`, `ship-change`, `fix`, … |
| **Mirror** | `<git common dir>/groovio/tracker.json`: the Tracker, priorities, boards and open Inbox rows as JSON, for the router. A cache. |
| **Protocol** | Delivery › Protocol in the doc: the gates, the checks and the verifications of the project. |
| **Reference skill** | A skill the lanes load for its rules: `ship`, `doc-sync`, `project-docs`. |
| **Reviewer** | `ship-reviewer`: a fresh agent that reads the brief, the diff and the evidence, never the builder's reasoning. |
| **Schema 2** | The current doc layout: an Inbox with a `Kind` column. Older Claude Docs move to it once with `doc-migrate`. |
| **Snapshot** | The doc as local Markdown: a Markdown doc's own files, or a Claude Doc's exported tabs stored by the hook. |
| **Tracker** | Delivery › Tracker: one row per change with its state, requirements, dependencies and boards. |
| **Verification level** | V1 automatic checks, V2 looking at the result, V3 a device or play, V4 time and real data. |
| **Visible change** | One you can see: it names boards, says it has no board, or touches `ship.ui.paths`. It needs evidence and a review. |
| **Wave** | Several ready changes built side by side by workers, integrated one at a time. |
| **Worker** | `ship-worker`: a subagent that builds one change in its own worktree from a context pack, in two runs (propose, then apply). |
| **Worktree** | A separate git checkout of a change branch under `.claude/worktrees/<id>/`. |
