---
name: decide
description: Go through what waits on the user in a project-docs product — open decision rows of the Inbox, the ones blocking the most changes first — ask each with options and a recommendation, write the answer where it belongs (AD, criterion, Monetization, date) and report what got unblocked.
when_to_use: The user asks what waits on them or wants to decide open questions — "what's waiting on me?", "let's decide", "go through the decisions", "let's clear the open questions"; in Slovak „čo čaká na mňa?“, „poďme rozhodnúť“, „prejdime rozhodnutia“, „vyčistime otvorené otázky“ — or the router shows "Waiting on you" and the user says to go ahead. For reviewing review rows from the CLI use doc-sync ("go through the Inbox", „prejdi Inbox“).
argument-hint: "[IN-NNN ...] [--list]"
---

# Decide

Arguments: `$ARGUMENTS` (Inbox ids to go through; none = all open `decision` rows; `--list` = only print them).

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc and the OpenSpec artifacts in it.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"`. `outdated` not empty → stop before anything else, show the lines and ask as the `upgrade` skill › "When a lane finds the project outdated" says; `stops` → say them and stop. `backend` says where the doc lives: `claude-docs` → the Claude Docs connector is available; read `references/docs-ops.md` of the `doc-sync` skill before the first write. `markdown` → the doc is the folder named by `Product doc:`, written by `doc-ops.py` and plain edits of its files. A doc without the Kind column in the Inbox → say "The Inbox has no Kind column yet: run /groovio-delivery:doc-migrate" and stop.
2. **Read** through the snapshot (`doc-sync` › Snapshot: Map, Decisions, Tracker, Requirements and Briefs in one message, then `mirror.py`; Markdown doc: nothing to export, the files are the snapshot); the rows are in the mirror's `inbox` and, in full, in the stored Map file (Markdown doc: the Map file itself). Take rows with `type: decision`, `state: new`. Order: rows blocking a change on the router's critical path first, then by number of changes blocked, then oldest.
3. **For each row,** read what it cites (the AD reasoning, the R, the Roadmap or Monetization section, the board) and ask it with `AskUserQuestion`: one question per row, 2–4 options, your recommendation first and marked "(Recommended)", each option's consequence in its description. Up to four rows per `AskUserQuestion` call. A row that is an action outside the repo (accountant, trademark, purchase) gets the options "Done", "Not yet", "Cancel". With `--list`, print one line per row (`IN-NNN · blocks <ids> · <question>`) and stop.
4. **Write each answer where it belongs**, then set the row's Status (`doc-ops.py cell map IN-NNN state=<done>`: tab and column by key, the value from `vocab.values.inbox_state.done`; Claude Docs: send the `update` it prints; Markdown doc: it writes the file and prints `applied: true`):
   - a decision → a new AD `accepted` (or an existing `proposed` AD → `accepted`; a replaced one → `superseded → AD-NN`), with **Why:** from the answer;
   - a criterion, a price, a date, a scope → that place (Requirements, Monetization, Roadmap; Monetization is a section of the doc under the name the doc gives it); a brief in Briefs that the answer changes is updated too;
   - something to build → a new `change` row (or the Tracker row it unblocks stays as it is);
   - the row → `done`, its Item ending with ` → <one line of what was decided>`; "Cancel" → `rejected`; "Not yet" → unchanged.

   Markdown doc: text outside a table cell (an AD's **Why:**, a brief, a section) is an edit of that tab's file. When the answers are written, commit the doc folder's changes on `ship.base` in one commit (`doc: decisions IN-NNN, …`); never push.
5. **Report:** one line per row answered, then the changes now unblocked (rerun the router) and the next command (`/ship-change <id>` or `/route`).

**BA rows** (Item starts with `BA-NN:`, written by the `business-analyst` lane): read that proposal's handoff block in Product › Business analysis before asking, and offer "Accept", "Accept with changes", "Reject", "Defer". Accepted → `doc-sync` › Capturing features from the handoff block (the R from `requirement` and `acceptance`, the brief in Briefs from `title`, `out_of_scope`, `boards`, `depends_on` and `size` (its Size line), a Tracker row `proposed` with `change_id`, an Inbox `change` row), each item of `decisions_for_user` → AD `proposed` unless the answer settles it (`accepted`), `monetization` → Monetization; a REMOVED delta keeps its reason and migration in the brief. Rejected → the row `rejected` with the user's reason in its Item. Either way set the proposal's state in the report (`accepted` / `rejected`). "Defer" → unchanged. Never build from a BA row in this lane.

**Proposed decisions pile up too.** After the `decision` rows, when the Decisions table holds AD rows still `proposed` or `review` rows wait, say how many and offer to go through them the same way in this sitting (accept → `accepted`, reword, or reject); a register of decisions nobody accepted stops being one.

Never decide for the user, and never close a `decision` row the user has not answered.
