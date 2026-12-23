# mirror.py

> Builds the router mirror `<git common dir>/groovio/tracker.json` from the doc snapshot: every Tracker row, priorities, drawn boards and the open Inbox rows, in language-neutral keys.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The lanes after each snapshot: [`route`](../skills/route.md), [`doc-pull`](../skills/doc-pull.md), [`doc-push`](../skills/doc-push.md), [`decide`](../skills/decide.md), [`verify`](../skills/verify.md), [`ship-change`](../skills/ship-change.md), the [`ship`](../skills/ship.md) integrator, [`doc-migrate`](../skills/doc-migrate.md), [`readiness`](../skills/readiness.md), [`genesis`](../skills/genesis.md); the rules are in [`doc-sync`](../skills/doc-sync.md). [`pack.py`](pack.md), [`forecast.py`](forecast.md) and [`readiness.py`](readiness.md) import its `build()`. |
| Reads | The snapshot (Claude Doc) or the doc's files (Markdown doc): Tracker, Map (its Inbox), Requirements (Overview), Design (Screens), Decisions, Briefs |
| Writes | `<git common dir>/groovio/tracker.json` (never committed). Nothing with `--print`. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`MirrorAndPack`, `MarkdownEnglish`), [`tests/test_route.py`](../../tests/test_route.py) |
| Source | [`scripts/mirror.py`](../../scripts/mirror.py) |

## Usage

```sh
python3 -I scripts/mirror.py [--repo DIR] [--print] [--max-age MINUTES]
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |
| `--print` | Print the mirror as JSON instead of writing it. |
| `--max-age MINUTES` | Refuse (exit 3) when a tab the mirror uses was stored longer ago than this. |

## How it reads the doc

Tabs, columns and values are found under the labels of the project's language (`ship.lang`, see [Languages](../languages.md)), and under the English ones.

- **Changes.** The first Tracker table with a Change-id and a Status column. Each row gives `id`, `capability`, `r` (ranges such as `R-004 to R-006` expanded), `dependsOn`, `state`, `stateLabel`, `wave` and `boards`.
- **State.** The Status label is turned into a key (`proposed`, `archived`, `at_gate`, …). An empty Status counts as `proposed`. A label it does not know becomes `other`, the router leaves the change out, and a `warning:` names the row. The label itself stays in `stateLabel`.
- **Depends on.** Only change-ids (`a-b` slugs) count. Anything else (an `R-009`, a note) goes into `warnings`.
- **Boards.** From the Tracker's Boards column. A board title that holds a comma is joined back when Design › Screens knows it. `no board` (in the project's words) means none. A Tracker without a Boards column takes the boards of the requirements the change delivers.
- **Brief.** `brief` is true when a heading in Delivery › Briefs holds the change-id (in code ticks, or alone). Without a Briefs tab in the snapshot the key is left out.
- **Size.** From the brief's `**Size:** S|M|L (tag)` line (under the project's label): `size` is `S`, `M` or `L`, and `tag` the word in brackets when it is one of `spike`, `protocol`, `format`, `journal`, `performance`, else empty. A brief without the line leaves both keys out.
- **Cost columns.** When the Tracker has the optional `Model`, `Forecast` or `Actual` column, a filled cell (not `–`) becomes `model`, `forecast` or `actual`, as written. [`forecast.py`](forecast.md) reads `size`, `tag` and `model`; [`route.py`](route.md) sums `forecast`.
- **Priorities.** `R-NNN` → `P0`–`P3` from Requirements › Overview.
- **Drawn boards.** Rows of Design › Screens with a File that is not empty and not marked `not drawn`.
- **Inbox.** Open rows of the Inbox (or of Map, when there is no Inbox tab): `IN-NNN` rows whose Status is not `done` or `rejected`. A Status or Kind it does not know is named in a `warning:`; the row counts as open. A `decision` row that cites an `AD-NN` also names the changes that decision lists in Decisions.

## Output

Without `--print`, one line, then one `warning:` line per warning:

```text
mirror: 5 changes (4 open), 1 boards, 2 open Inbox rows; no brief: add-sync, add-later → <git common dir>/groovio/tracker.json
```

The file (schema 2):

```json
{
 "schema": 2, "lang": "en", "writtenAt": "2026-11-04T10:12:00+01:00", "builtBy": "mirror.py",
 "revs": {"product/05.2-Tracker.md": 1793000000},
 "snapshotAt": {"Tracker": "2026-11-04T10:11:40+01:00"},
 "changes": [
  {"id": "add-export", "capability": "export", "r": ["R-002"], "dependsOn": ["add-base"],
   "state": "proposed", "stateLabel": "proposed", "wave": "2", "boards": ["Export.Dialog"], "brief": true,
   "size": "M", "tag": "", "forecast": "M · sonnet · $3.00"}
 ],
 "priorities": {"R-002": "P0"},
 "boards": ["Export.Dialog"],
 "inbox": [{"id": "IN-001", "type": "decision", "state": "new", "changeIds": ["add-sync"], "text": "Confirm AD-03"}],
 "warnings": []
}
```

`revs` maps each tab id to its revision (for a Markdown doc, the file's modification time). `snapshotAt` says when each tab was stored. Inbox `text` is cut to 140 characters.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Written (or printed). |
| 2 | The snapshot has no Tracker tab with a Change-id and Status table: export the tabs first. |
| 3 | A tab is older than `--max-age`. |

## Related

- [`route.py`](route.md) reads the mirror.
- [`doc-snapshot.py`](doc-snapshot.md) stores the tabs it reads.
- [`pack.py`](pack.md) builds on the same parsing.
- [Files the plugin keeps](../files.md).
