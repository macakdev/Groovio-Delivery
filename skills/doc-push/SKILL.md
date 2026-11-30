---
name: doc-push
description: Silently write delivery state back to the product doc — Tracker, Requirements, Inbox reconcile, proposed ADs, Knowledge, quick-fix trailers, the review and verify rows, archive moves, router mirror. Never asks; unclear points become one review row.
when_to_use: The Stop hook asks for it after openspec archive, the ship-wave integrator runs it after each merge, or the user says "push to the doc", "update the tracker", "write it into the docs"; in Slovak „pushni do dokumentu“, „aktualizuj tracker“, „zapíš to do dokumentov“. Also when the session start reports unsynced commits and the user agrees.
argument-hint: "[change-id ...]"
---

# Doc push

Writes what archived changes and quick fixes delivered back to the product doc. The bundled `doc-sync` skill holds the rules (Snapshot, Markdown doc, Writing, Inbox kinds); this skill is its CLI side. Arguments: `$ARGUMENTS` (change-ids; none = everything new since `pushedCommit`). The one-time migration of a Claude Doc to schema 2 is a separate skill, `doc-migrate`, that only the user starts.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc rows and the report in it.

**Silent mode, always:** it never asks and never waits for a confirmation. Whatever needs the user's judgement goes to Map › Inbox as ONE row per change, Kind `review`, Status `to review`: `From CLI: <change-id>: <what to check, separated by ;>`. A change with nothing to check gets no row.

## Preflight — stop on anything missing

`python3 -I "<plugin root>/scripts/preflight.py"`: `stops` → say which in one line and stop; `outdated` → never a question here: its lines go into the report as one line, "The project is outdated: … (/groovio-delivery:upgrade)", and the push goes on (a Claude Doc on schema 1 without the parts that need the `Kind` column, with the line "The Inbox has no Kind column yet: run /groovio-delivery:doc-migrate."). Run on `ship.base` in the main checkout, never in a worktree. `backend` says where the doc lives: `claude-docs` → the Claude Docs connector is available; read `references/docs-ops.md` of the `doc-sync` skill before the first write. `markdown` → the doc folder is in this checkout; no connector.

Take the snapshot and run `mirror.py`. Claude Doc: `doc-sync` › Snapshot, the seven tabs plus Knowledge, exported in one message; export a tab again right before the first write to it when the snapshot is more than a few minutes old. Markdown doc: nothing to export, the files are read as they stand. Every table read of this push is the snapshot; every cell and row write goes through `doc-ops.py` (`doc-sync` › Writing: a Claude Doc gets the connector arguments it prints, a Markdown doc's file is written by it, `applied: true`).

## Steps

1. **Find what is new:** archived changes in `openspec/changes/archive/` whose Tracker row (the mirror) is missing or not `archived`; open changes in `openspec/changes/` whose row is missing; commits in `git log <pushedCommit>..HEAD` (no merges, no state-file-only commits, and for a Markdown doc no commits that touch only the doc folder and the state file) that belong to no change-id (a change's commits start with `<change-id>:`).
2. **Commits without a change-id**, read with their bodies (`git log --format='%h %s%n%b%x1e' <pushedCommit>..HEAD`; search the body for the trailer lines, `%(trailers)` misses them when a blank line precedes the attribution):
   - `Delivery: fix` → each `Doc: R-NNN "old" → "new"` line: replace those words in that criterion of Requirements (Claude Doc: a `find` within the criterion; Markdown doc: an edit of that line); each `Board: <title>` line: a row in Design › Deviations (`<title> | <what differs, from the subject> | <hash>`). Nothing goes to the Inbox.
   - refactors, tests, tooling, docs, release notes, dependency bumps, `chore:` → nothing.
   - anything else → ONE `review` row for the whole push: `From CLI: commits without a change-id <short hashes>: <one line of what is visible>; wrap into a change, or fixes without a record?` (in the project's language).
3. **Facts from git:** the commit that archived each change (`git log --diff-filter=A --format='%h %ad' --date=short -- openspec/changes/archive/*-<change-id>`).
4. **Tracker:** `doc-ops.py cell tracker <change-id> state=<archived> commit=<hash> date=<date>` (values from `vocab`, here and below). A change without a row gets one (`doc-ops.py row tracker change_id change_id=<id> capability=… r=… depends_on=… state=<archived> …`: Capability and R from its delta spec, Depends on from its proposal).
5. **Requirements:** tick the criteria that end with the change-id (Claude Doc: `search` for the change-id, then a `find` on each criterion; Markdown doc: `- [ ]` → `- [x]` on those lines of the file); a requirement whose criteria are all ticked → `doc-ops.py cell requirements R-NNN state=<done>`. A requirement ADDED in the delta spec with no R-ID → a new `R-NNN` (`done`, scenarios as checked criteria, priority from the proposal or P1), and "check the wording and priority of R-NNN" in the change's `review` row. A MODIFIED requirement → name the difference in the `review` row; the criteria's words are the user's.
6. **Inbox reconcile — every push, all rows, not only this change's** (from the mirror's `inbox`):
   - every `change` or `review` row whose Change-id is archived → `done`, whatever its Status;
   - every `change` row with a change-id that is neither in the Tracker nor archived → a Tracker row `proposed` (Capability and R from the row's Refs) so `/route` sees it;
   - `decision` and `verify` rows are never closed here: only the user closes them (`/decide`, `/verify`).
7. **Decisions:** decisions under `## Agent decisions` (the project's label) in the archived `design.md` that affect product behaviour, data formats or architecture → new rows `AD-NN | <decision> | proposed | – | <date> | <change-id>` (next free numbers) and a short `### AD-NN <title>` with **Why** / **Against the spec** under `## Rationale`; "accept AD-NN…" goes into the change's `review` row. Never `accepted`: that is the user's call.
8. **Architecture:** never rewrite its prose. A section the change made untrue → "Architecture › <section> no longer holds: <what changed>" in the `review` row.
9. **Design:** UI built without a board or unlike its board (the change's `## Evidence` and the reviewer's notes say so) → a row in Design › Deviations and a note in the `review` row.
10. **Verification the user owns:** the archived `design.md` has `## Verification` (the project's label) with items agreed for after the archive → ONE Inbox row per change (`doc-ops.py row map id id=<next IN> date=<today> kind=<verify> "text=From CLI: <change-id>: <what to check, where, and for V4 from which date>" refs=<R ids> state=<new> change_id=<change-id>`). An empty section writes nothing.
11. **The reviewer's notes:** `.claude/ship/<change-id>/review.json`, findings with `severity: note` → into the change's `review` row, shortened to one clause each. Then delete `.claude/ship/<change-id>/` when no worktree of that change is left (an inline `/ship-change`).
12. **Knowledge:** a fact learned during the change (an API quirk, a measured limit) → a line with `Verified on <date>` and its source.
13. **Archive moves** (per `project-docs`): when ten or more Inbox rows are `done`/`rejected` and older than 7 days, move them to Map › Inbox archive; when ten or more Tracker rows are `archived`/`rejected` and older than 14 days, move them to Delivery › Tracker archive. Create the sub-tab first if it is missing (Markdown doc: the file `00.1-Inbox archive.md` / `05.4-Tracker archive.md` with its heading, header and the table's header row). Copy rows from the snapshot file, never retype from memory. Claude Doc: delete the source rows by their ids from one `view` of that table. Markdown doc: cut the lines from the source file and paste them into the archive file.
14. **Journal:** only Releases rows, and only `/release` writes them.
15. **State and mirror:** `python3 -I "<plugin root>/scripts/doc-snapshot.py" stamp --pushed HEAD` (Claude Doc: `--rev <Tab>=<rev of your last ack> …`, then export the tabs you wrote once more), `mirror.py`. Commit the state file — for a Markdown doc together with every doc file this push wrote, one commit — as `chore: doc-push <change-ids>`, and delete `.claude/.doc-push-pending`.
16. **Report** one line per change: `<change-id>: Tracker archived <hash>; R-… done; AD-… proposed; Inbox IN-… to review; IN-… to verify` (only the parts that apply, in the project's language), then one line each for: fixes applied from trailers, rows closed by reconcile, rows archived, the mirror's warnings, `CLAUDE.md` over `ship.claude_md_budget` (with its size), and (Markdown doc) doc files that went into the commit with uncommitted edits of the user. A refusal you could not resolve as `doc-sync` › Writing says is a line too; nothing else is said.

Never rewrite prose in Product, Requirements (sentences) or Architecture; never add status paragraphs anywhere. Never `force`, never `allowDetach`, never delete a block with a comment thread.
