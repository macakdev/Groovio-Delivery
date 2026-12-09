# doc-migrate

> One-time migration of an older Claude Doc to doc-sync schema 2: an Inbox column Kind with every row classified, the open rows reconciled, the archive tabs created. It rewrites the Inbox, so only you start it.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:doc-migrate [--dry-run]`, typed |
| Starts on its own | No. It runs only when you type it; a sentence never starts it, and the evals check that. Other lanes only tell you to run it. |
| Reads | The Claude Doc (Map › Inbox, Tracker, Decisions, Briefs, Design), `.claude/doc-state.json` |
| Writes | The Inbox (a new Kind column, Change-id cells, Status of reconciled rows), new Tracker rows, the archive tabs and Journal › Releases, `schema: 2` in the state file, the router mirror; one commit |
| Source | [`skills/doc-migrate/SKILL.md`](../../skills/doc-migrate/SKILL.md) |

## When to use it

- [`doc-pull`](doc-pull.md), [`doc-push`](doc-push.md) or [`decide`](decide.md) said "The Inbox has no Kind column yet: run /groovio-delivery:doc-migrate."
- [`project-check.py`](../scripts/project-check.md) reports `blocking: the product doc is on schema …`. Until the migration, lanes such as [`decide`](decide.md) and [`design`](design.md) stop. [`doc-pull`](doc-pull.md) prints the line and goes on, and [`doc-push`](doc-push.md) pushes without the parts that need the Kind column.

[`upgrade`](upgrade.md) suggests the safe order: run `/groovio-delivery:doc-migrate --dry-run` in a fresh session, check the classification, then run it for real while nobody else edits the doc. Run it when no change is in progress in the project: a session still on an older plugin version would see the Inbox change under it.

Not for a Markdown doc: it is born on schema 2, and the lane says so in one line and stops. Not for a doc created by [`init`](init.md) or from [`project-docs`](project-docs.md): those already have the Kind column. Not for reshaping a doc that does not follow the structure at all: that is [`project-docs`](project-docs.md) › Migrating an existing doc.

## What happens

1. Preflight: `CLAUDE.md` has a claude.ai `Product doc:` link, the state file exists, the Claude Docs connector is available, and the main checkout is on `ship.base` with nothing uncommitted apart from untracked files.
2. It announces in one line what is about to change.
3. It adds the column Kind after Date in Map › Inbox and classifies every row: `From CLI:` rows become `review`; rows asking you to decide, approve, confirm, buy or register become `decision`; the rest become `change`. Each `decision` row gets the changes it blocks in Change-id, found by following its `IN-NNN`, R, AD and board references.
4. It reconciles the Inbox as [`doc-push`](doc-push.md) does on every push.
5. It creates Map › Inbox archive, Delivery › Tracker archive and Journal › Releases when missing, then moves old rows to the archives.
6. It writes `schema: 2` into the state file, rebuilds the mirror with [`mirror.py`](../scripts/mirror.md), and commits the state file as `chore: doc-migrate schema 2`.

## Where it stops

| Situation | What it does |
|---|---|
| Markdown doc | Says it never needs the migration, and stops. |
| `schema: 2` already in the state file | "The project is already on schema 2." and stops. |
| The Inbox already has the Kind column | Changes nothing in the doc: writes `schema: 2` into the state file, commits it, says so and stops. With `--dry-run` it only says so. |
| Not on `ship.base`, or uncommitted changes | Stops before writing anything. |

## Arguments

| Argument | Meaning |
|---|---|
| `--dry-run` | Read everything and print what would change: the Kind of each row, rows that would close, Tracker rows that would be added, rows that would move to the archives. Writes nothing. |

## The report

Rows per Kind, rows closed by the reconcile, Tracker rows added, rows moved to each archive, and every `decision` row whose Change-id came out `–`, one line each, for you to confirm it really blocks nothing. It ends with `/groovio-delivery:route`.

## Related

- [`doc-sync`](doc-sync.md) › One-time migration to doc-sync schema 2: the steps this lane follows.
- [`upgrade`](upgrade.md): brings `ship:` keys and the plugin version in step, and never writes the doc; the doc schema is this lane's job.
- [Product doc](../product-doc.md): the Inbox and its four kinds.
