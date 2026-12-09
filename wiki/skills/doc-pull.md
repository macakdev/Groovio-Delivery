# doc-pull

> The full report of what changed in the product doc and its Inbox since the last pull: what to ship, what waits on you, what to verify, and edits that look like they need code. Rows you confirm become Tracker rows with briefs.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:doc-pull [--dry-run]`, or ask "what's new?", "pull the docs", "what came into the Inbox?", "get the changes from the doc" |
| Starts on its own | Yes, from those phrases. The quiet pull Claude takes before the first behaviour change of a session is [`doc-sync`](doc-sync.md)'s, not this lane. |
| Reads | The product doc (Claude Doc: exported tabs; Markdown doc: the files and their `git log`), the copies kept at the last pull, the router mirror |
| Writes | The snapshot and the mirror (caches, also under `--dry-run`). After you confirm: briefs, Tracker rows and Inbox cells in the doc. The state file `.claude/doc-state.json`. |
| Source | [`skills/doc-pull/SKILL.md`](../../skills/doc-pull/SKILL.md) |

## When to use it

- You or someone else edited the doc (in chat, on claude.ai or in the files) and you want to see what follows from it.
- New rows came into the Inbox and you want them turned into changes that can ship.

Not needed before ordinary work: [`ship-change`](ship-change.md) does its own pull, and the quiet pull of [`doc-sync`](doc-sync.md) happens on its own. To answer the questions it lists, use [`decide`](decide.md); to check shipped changes, [`verify`](verify.md).

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. A stop line ends the lane. An outdated project is reported first (with [`/groovio-delivery:upgrade`](upgrade.md)), then the lane goes on.
2. It takes the snapshot. Claude Doc: [`doc-snapshot.py`](../scripts/doc-snapshot.md) lists the tabs and they are exported in one message; a tab it does not know yet (a new tab) is found from one read of the tab list. Markdown doc: nothing to export; `git log` and `git status` on the doc folder show who changed which tab and what is not committed yet. Then [`mirror.py`](../scripts/mirror.md) rebuilds the mirror.
3. `doc-snapshot.py diff` prints, per tab, the lines that differ from the last pull, on both backends. On the very first pull there is nothing to compare with: the whole Inbox counts as new, and the report says so.
4. It prints the report (below). With `--dry-run` it ends here.
5. After you confirm which rows to take:
   - a row that needs code and has no change yet gets a brief in Delivery › Briefs (shown to you in a few lines first), a Tracker row with Status `proposed`, and the change-id in its Inbox row. No OpenSpec proposal yet: that is written at ship time from the brief.
   - a row that needs only a doc fix: the doc is fixed and the row set to `done`.
6. It stamps the state file and remembers the current tabs, so the next pull compares against now. On `ship.base` it commits the state file (and, with a Markdown doc, the doc files it wrote) as `chore: doc-pull`. A file that already held your uncommitted edits goes into that commit with them, and the report says so. Off the base it commits nothing and says so.

## The report

| Group | What it lists |
|---|---|
| To ship | Each new `change` row with the change that delivers it, or a proposed action: a new change, fold into an open one, or a doc fix only. |
| Waiting on you | Each new `decision` row and the changes it blocks. Ends with `/decide`. |
| To verify | Each open `verify` row. Ends with `/verify`. |
| No brief | Tracker rows without a brief in Briefs. |
| Changed without an Inbox row | Edits in Requirements, Decisions, Design or Architecture that look like they need code. It asks whether to add an Inbox row and never acts on them silently. |
| Informational | Other changes, one line each; the mirror's `warning:` lines; with a Markdown doc, edits of the doc folder not committed yet. |

A Claude Doc whose Inbox has no Kind column has not migrated yet: the report says so and suggests [`/groovio-delivery:doc-migrate`](doc-migrate.md).

## Arguments

| Argument | Meaning |
|---|---|
| `--dry-run` | Report only. Nothing is written to the doc, the repo or the state file; the snapshot and the mirror are still refreshed, since they are caches. |

## Related

- [`doc-push`](doc-push.md): the other direction, delivery state back into the doc.
- [`doc-sync`](doc-sync.md): the rules both lanes follow (snapshot, Markdown doc, writing, Inbox kinds).
- [Product doc](../product-doc.md), [Files](../files.md): the state file, the snapshot and the mirror.
