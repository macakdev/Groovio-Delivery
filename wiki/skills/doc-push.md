# doc-push

> Writes what archived changes and quick fixes delivered back into the product doc, silently: Tracker, Requirements, proposed decisions, Knowledge, the Inbox. Never asks; anything that needs your judgement becomes one `review` row per change.

| | |
|---|---|
| Kind | Lane |
| Start | Usually on its own. By hand: `/groovio-delivery:doc-push [change-id ...]`, or ask "push to the doc", "update the tracker", "write it into the docs" |
| Starts on its own | Yes. The Stop hook asks for it after `openspec archive`, the [`ship-wave`](ship-wave.md) integrator runs it after each merge, and it runs when the session start reports unsynced commits and you agree. |
| Reads | The product doc (through the snapshot: the seven delivery tabs plus Knowledge), the router mirror, `openspec/changes/` and its archive, `git log` since the last push, the reviewer's `review.json` |
| Writes | The doc (see below), the state file, the router mirror; one commit. Never prose in Product, Requirements sentences or Architecture, never status paragraphs. |
| Source | [`skills/doc-push/SKILL.md`](../../skills/doc-push/SKILL.md) |

## When to use it

You rarely start it yourself. After `openspec archive`, [`mark-archive.sh`](../scripts/mark-archive.md) leaves a marker and [`stop-doc-push.sh`](../scripts/stop-doc-push.md) keeps Claude going once for the push (see [Hooks](../hooks.md)). Start it by hand when the session start reports commits the doc does not know about, or when an earlier push could not finish.

Not for reading what changed in the doc: that is [`doc-pull`](doc-pull.md). Not for migrating an old Claude Doc: that is [`doc-migrate`](doc-migrate.md), which only you start.

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. A missing requirement stops it in one line. An outdated project never stops it: the report gets one line naming [`/groovio-delivery:upgrade`](upgrade.md), and the push goes on. It runs on `ship.base` in the main checkout, never in a worktree.
2. The snapshot is taken and [`mirror.py`](../scripts/mirror.md) rebuilds the mirror. Claude Doc: the tabs are exported in one message, and a tab is exported again before the first write when the snapshot is more than a few minutes old. Markdown doc: the files are read as they stand.
3. It finds what is new: archived changes whose Tracker row is missing or not `archived`, open changes without a row, and commits since the last push that belong to no change.
4. It writes each change's results into the doc (table below).
5. It reconciles the whole Inbox, every push, not only this change's rows: `change` and `review` rows of an archived change become `done`; a `change` row naming a change that is neither in the Tracker nor archived gets a Tracker row `proposed` so the router sees it. `decision` and `verify` rows are never closed here.
6. It moves old rows to the archives: ten or more Inbox rows `done` or `rejected` and older than 7 days go to Map › Inbox archive; ten or more Tracker rows `archived` or `rejected` and older than 14 days go to Delivery › Tracker archive. A missing archive tab is created first. Rows are copied from the snapshot, never retyped.
7. It stamps the state file ([`doc-snapshot.py`](../scripts/doc-snapshot.md)), rebuilds the mirror, commits as `chore: doc-push <change-ids>`, and deletes the pending marker.
8. It reports one line per change, then one line each for fixes applied from trailers, rows closed by the reconcile, rows archived, the mirror's warnings, and `CLAUDE.md` over `ship.claude_md_budget`.

## What goes where

| From | Into the doc |
|---|---|
| An archived change | Tracker row `archived` with its commit and date (a row is added when missing) |
| `## Cost` in the archived change's `design.md` | The Tracker's three cost cells, as [`forecast.py`](../scripts/forecast.md) `cells` prints them: `Model` (the model that built the change), `Forecast` (the one frozen at the claim) and `Actual` (`$4.10 (+37 %, rework)`, against that forecast). They replace what was planned. A Tracker without the columns gets nothing. |
| Criteria ending with the change-id | Ticked in Requirements; a requirement with every criterion ticked becomes `done`. A requirement the change added gets a new `R-NNN`, and "check its wording" goes into the `review` row. |
| `## Agent decisions` in the change's `design.md` that affect product behaviour, data formats or architecture | New AD rows `proposed` with a short rationale. Never `accepted`: that is your call. |
| An Architecture section the change made untrue | A note in the `review` row; the prose itself is never rewritten |
| UI built without a board or unlike it | A row in Design › Deviations and a note in the `review` row |
| `## Verification` agreed for after the archive | One `verify` row per change |
| `## Review notes` in the change's `design.md` | The lines marked `user`, one clause each in the `review` row; the others stay in the archive. The pack is removed last, after the commit, by [`ship-clean.sh`](../scripts/ship-clean.md) |
| A fact learned during the change | A Knowledge line with `Verified on <date>` and its source |
| A commit with `Delivery: fix` | `Doc:` trailers replace criterion words; `Board:` trailers add a row to Design › Deviations. Nothing goes to the Inbox. |
| Other commits without a change-id | Refactors, tests, tooling, docs and `chore:` → nothing. Anything else → one `review` row for the whole push: wrap it into a change, or fixes without a record? |

Journal › Releases is never written here; only [`release`](release.md) writes it.

## Silent mode

The push never asks and never waits. Whatever needs your judgement goes into ONE Inbox row per change, Kind `review`, Status `to review`, its text starting `From CLI: <change-id>:`. Each item is one clause that starts with what you do: reword, accept, redraw or keep, fix or leave. Test results, measurements and how something was built stay in the archived `design.md`. A change with nothing to check gets no row. You go through these rows later, in chat or in the doc.

## The two backends

| | Markdown doc | Claude Doc |
|---|---|---|
| Table cells and rows | [`doc-ops.py`](../scripts/doc-ops.md) writes the file | `doc-ops.py` prints the connector call, which is sent as printed |
| Prose (ticked criteria, ADs, Knowledge) | An edit of the tab's file | The connector shapes in [`doc-sync`](doc-sync.md)'s connector sheet |
| Commit | One commit of the state file and every doc file written. A file that held your uncommitted edits goes in with them, and the report says so. | The state file only |
| A write refused | The script exits with an error when a tab, row or column is not where it looks; said in one line | Export the tab again and retry once; then read the table and write by hand. Never forced. If it still fails, the marker stays and the next push retries. |

A Claude Doc still on schema 1 (no Kind column in the Inbox) is pushed without the parts that need that column, with the line "The Inbox has no Kind column yet: run /groovio-delivery:doc-migrate."

## Arguments

| Argument | Meaning |
|---|---|
| `change-id ...` | Push these changes. None means everything new since the last push (`pushedCommit` in the state file). |

## Related

- [`doc-sync`](doc-sync.md): the rules, the Inbox kinds and the quick-fix trailers.
- [`verify`](verify.md), [`decide`](decide.md): close the rows the push leaves for you.
- [Gates and review](../gates-and-review.md): where the reviewer's notes and the verification levels come from.
- [Hooks](../hooks.md): the marker and the Stop hook.
