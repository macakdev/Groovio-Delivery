---
name: doc-migrate
description: One-time migration of a project's Claude Doc to doc-sync schema 2 — Inbox column Kind with every row classified, reconcile of rows left open, Inbox archive, Tracker archive and Journal › Releases created, mirror rebuilt. Rewrites the Inbox, so only the user starts it. A Markdown doc is born on schema 2 and never needs it.
disable-model-invocation: true
argument-hint: "[--dry-run]"
---

# Doc migrate

Arguments: `$ARGUMENTS`. With `--dry-run`: read everything, print what would change (classification per row, rows that would close, Tracker rows that would be added, rows that would move to the archives) and write nothing.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc in it.

It migrates a Claude Doc written before schema 2. A Markdown doc (`Product doc:` is a folder; `preflight.py` → `backend: markdown`) is born on schema 2 and never needs it: say so in one line and stop.

Run it when no change is in progress in the project: a session still working on an older plugin version would see the Inbox change under it.

## Preflight — stop on anything missing

- `CLAUDE.md` has `Product doc:` with a claude.ai link; `.claude/doc-state.json` exists; the Claude Docs connector is available; read `references/docs-ops.md` of the `doc-sync` skill.
- `schema: 2` already in the state file → say "The project is already on schema 2." and stop.
- Map › Inbox already has the `Kind` column (a doc born from `project-docs` whose state file a first pull wrote without `schema`) → nothing in the doc changes: set `schema: 2` in the state file, commit it (`chore: doc-migrate schema 2`), say "The doc already has schema 2; I wrote it into the state." and stop. With `--dry-run` only say so.
- Main checkout on `ship.base`, nothing uncommitted apart from untracked files.

## Steps

Announce in one line what is about to change, then follow `doc-sync` › One-time migration to doc-sync schema 2, steps 1–4:

1. Inbox column `Kind` after `Date`, every row classified (`review`, `decision`, `change`); `decision` rows get the changes they block in Change-id (follow `IN-NNN` references, R-ids, AD-ids and boards).
2. Reconcile as in `doc-push` step 6.
3. Map › Inbox archive, Delivery › Tracker archive and Journal › Releases when missing; then the archive moves.
4. `schema: 2` in the state file, mirror rebuilt, state file committed (`chore: doc-migrate schema 2`).

## Report

Rows per Kind; rows closed by reconcile; Tracker rows added; rows moved to each archive; and every `decision` row whose Change-id came out `–`, one line each, for the user to confirm that it really blocks nothing. End with `/groovio-delivery:route`.
