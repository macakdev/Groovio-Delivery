---
name: route
description: Read-only router for a project-docs product — what can ship now, what waits on a decision of the user, a missing brief, a missing board or another change, what waits for the user's verification, the critical path, which changes can run in parallel, and Inbox drift.
when_to_use: The user asks what to do next or where things stand — "what's next?", "what's left?", "what needs doing?", "what can I ship?", "what can run in parallel?", "where are we?"; in Slovak „čo ďalej?“, „čo ostáva?“, „čo treba urobiť?“, „čo môžem shipnúť?“, „čo môže ísť paralelne?“, „ako sme na tom?“ — in a repo whose CLAUDE.md has a Product doc line. Also before choosing a change yourself. Never builds or writes to the doc.
argument-hint: "[--parallel N] [<change-id>]"
---

# Route

Answers "what's next?" („čo ďalej?“) without building anything. Arguments: `$ARGUMENTS`. Writes nothing to the doc, the canvas or git; it only rebuilds the mirror (`"$(git rev-parse --git-common-dir)/groovio/tracker.json"`, a cache inside the git directory) when it is stale.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read those. Speak to the user in that language; the router already prints its report in it.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py" --text --allow-old-schema` (a doc not migrated yet is reported, not a stop). A `STOP:` line → say it and stop. `outdated:` / `blocking:` lines → print them first (the project is outdated: `/groovio-delivery:upgrade`), then go on. `hint:` lines → one line at the end of your answer, only when the user asked how things stand. `backend:` says where the doc lives.
2. **Fresh mirror.** Take the snapshot (`doc-sync` › Snapshot: `doc-snapshot.py want`, then the exports of Map, Requirements, Decisions, Design, Tracker and Briefs in one message; Markdown doc: nothing to export, the files in the doc folder are the snapshot and `want` says so) and run `python3 -I "<plugin root>/scripts/mirror.py"`. Never read a doc table as XML for this. Claude Docs without the connector: use the mirror as it is and say in one line that it may be stale; no mirror either → say so and stop.
3. **Run the router:** `python3 -I "<plugin root>/scripts/route.py" --repo "<absolute path of the repo>" --parallel <N, default ship.parallel or 2>` (add `--change <id>` when one was given). The plugin root is in the SessionStart context ("Plugin scripts: …"); `python3` missing → compute the same buckets by hand from the mirror and say so in one line.
4. **Print its output as it is** (it is in the project's language), then at most two lines of your own: what to decide first when "Waiting on you" blocks the critical path, and whether the suggested wave is worth running in parallel (both changes touch the same files → say so).

## What the buckets mean

The router prints these names in the project's language (the locale's `ui` lines); the English names are below.

| Line | Meaning | Next step |
|---|---|---|
| Ready | `proposed`, all `Depends on` archived, every board in Boards exists, no open `decision` row names it | `/ship-change <id>` |
| Parallel | ready changes with no shared capability, R or board | `/ship-wave --parallel N` |
| Forecast | the sum of the Tracker's `Forecast` cells of the ready changes (only when the Tracker has that column) | `/readiness` before a wave |
| No brief | dependencies archived, but Delivery › Briefs has no brief for it: never started, a builder does not write its own task | write the brief (or "write the brief for <id>", which is shown to the user before it counts) |
| Waiting on you | dependencies archived, but an open `decision` Inbox row names it | `/decide` |
| Waiting on design | dependencies archived, a board in Boards is not drawn yet (not in the mirror's `boards`) | `/design <id>` |
| In progress | Tracker state `in progress` | – (a session or a wave is on it) |
| At a gate | Tracker state `waiting at gate G<n>` | the user answers the gate |
| Paused | any Tracker state other than `proposed` that is not done, `in progress` or at a gate (e.g. `paused`); never offered, also not for "all" | the user unparks it in the Tracker |
| Design ahead | not ready yet, but its boards are missing too | `/design ahead` |
| Waiting on a dependency | some `Depends on` change is not archived; the critical path is the longest such chain | – |
| Levels | how many startable changes sit at each dependency level (`<level>: <count>`) | – |
| Graph error | `Depends on` names a change that is neither in the Tracker nor archived | fix the Tracker row |
| To verify | an open `verify` Inbox row: a shipped change the user agreed to verify after archive (a device, playing it, real data) | `/verify` |
| Inbox drift | a `change` row names a change missing from the Tracker, or an archived change while the row is still open | the next `/doc-push` reconciles it |
| Next | the router's suggestion: `/ship-change`, `/ship-wave`, `/decide`, `/design ahead` or the briefs to write | as printed |
