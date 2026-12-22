---
name: decide
description: Go through what waits on the user in a project-docs product — open decision rows of the Inbox, the ones blocking the most changes first — ask each with options and a recommendation, write the answer where it belongs (AD, criterion, Monetization, date) and report what got unblocked.
when_to_use: The user asks what waits on them or wants to decide open questions — "what's waiting on me?", "let's decide", "go through the decisions", "let's clear the open questions"; in Slovak „čo čaká na mňa?“, „poďme rozhodnúť“, „prejdime rozhodnutia“, „vyčistime otvorené otázky“ — or the router shows "Waiting on you" and the user says to go ahead. For reviewing review rows from the CLI use doc-sync ("go through the Inbox", „prejdi Inbox“).
argument-hint: "[IN-NNN | AD-NN | change-id ...] [--list]"
---

# Decide

Arguments: `$ARGUMENTS` (ids to go through: Inbox rows, ADs, or change-ids for whatever blocks them; none = everything that waits; `--list` = only print them).

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc and the OpenSpec artifacts in it.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"`. `outdated` not empty → stop before anything else, show the lines and ask as the `upgrade` skill › "When a lane finds the project outdated" says; `stops` → say them and stop. `backend` says where the doc lives: `claude-docs` → the Claude Docs connector is available; read `references/docs-ops.md` of the `doc-sync` skill before the first write. `markdown` → the doc is the folder named by `Product doc:`, written by `doc-ops.py` and plain edits of its files. A doc without the Kind column in the Inbox → say "The Inbox has no Kind column yet: run /groovio-delivery:doc-migrate" and stop.
2. **Read** through the snapshot (`doc-sync` › Snapshot: Map, Decisions, Tracker, Requirements and Briefs in one message, then `mirror.py`; Markdown doc: nothing to export, the files are the snapshot). Then `python3 -I "<plugin root>/scripts/decisions.py" collect [<ids>]`: everything that waits on the user, in order (what holds the critical path first, then what blocks the most): open `decision` rows, ADs still `proposed`, `review` rows, workers stopped at a gate. Nothing → say so and stop. Whatever blocks nothing is in its `backlog`. With `--list`, print one line per item (`<id> · blocks <ids> · <question>`) and the size of the backlog, and stop.
3. **Ask everything on one page:** follow `references/decision-page.md` (read it now). For each item outside the backlog read what it cites (the AD reasoning, the R, the Roadmap or Monetization section, the board), write the question, 2–4 options with their consequences and your recommendation into `<run>/items.json`, and serve it in the background. The page opens in the user's browser; they click through it and press OK. A single item with short options → `AskUserQuestion` instead, your recommendation first and marked "(Recommended)".
4. **The answers arrived → write them at once**, without asking again, each where it belongs, then set the row's Status (`doc-ops.py cell map IN-NNN state=<done>`: tab and column by key, the value from `vocab.values.inbox_state.done`; Claude Docs: send the `update` it prints; Markdown doc: it writes the file and prints `applied: true`):
   - a decision → a new AD `accepted` (or an existing `proposed` AD → `accepted`; a replaced one → `superseded → AD-NN`), with **Why:** from the answer;
   - a criterion, a price, a date, a scope → that place (Requirements, Monetization, Roadmap; Monetization is a section of the doc under the name the doc gives it); a brief in Briefs that the answer changes is updated too;
   - something to build → a new `change` row (or the Tracker row it unblocks stays as it is);
   - a `proposed` AD → `accepted` (with the changes from the note) or `rejected` with the reason; a `review` row → `done`, after rewording what it names when they asked for that, or undoing it when they rejected it;
   - the row → `done`, its Item ending with ` → <one line of what was decided>`; "Cancel" → `rejected`; "Not yet" or untouched → unchanged.

   Markdown doc: text outside a table cell (an AD's **Why:**, a brief, a section) is an edit of that tab's file. When the answers are written, commit only the doc folder's changes on `ship.base` in one commit (`doc: decisions IN-NNN, …`); the checkout not on the base, or the doc folder already holding other uncommitted changes before you wrote → leave them uncommitted and say so in the report; never push. Then `decisions.py done <run>`.
5. **Report:** one line per row answered, then the changes now unblocked (rerun the router) and the next command (`/ship-change <id>` or `/route`).

**BA rows** (Item starts with `BA-NN:`, written by the `business-analyst` lane): read that proposal's handoff block in Product › Business analysis before asking; its options are "Accept", "Accept with changes" and "Reject" ("Not yet" defers it). Accepted → `doc-sync` › Capturing features from the handoff block (the R from `requirement` and `acceptance`, the brief in Briefs from `title`, `out_of_scope`, `boards`, `depends_on` and `size` (its Size line), a Tracker row `proposed` with `change_id`, an Inbox `change` row), each item of `decisions_for_user` → AD `proposed` unless the answer settles it (`accepted`), `monetization` → Monetization; a REMOVED delta keeps its reason and migration in the brief. Rejected → the row `rejected` with the user's reason in its Item. Either way set the proposal's state in the report (`accepted` / `rejected`). "Not yet" → unchanged. Never build from a BA row in this lane.

Never decide for the user, and never close a `decision` row the user has not answered.
