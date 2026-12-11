# doc-ops.py

> Prints the exact connector `update` for a table write (a state cell, a new row, a missing column), taken from the Markdown snapshot. For a Markdown doc it writes the file itself.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | Every lane that writes table cells or rows: [`ship-change`](../skills/ship-change.md) (the claim, a gate), the [`ship`](../skills/ship.md) integrator, [`doc-push`](../skills/doc-push.md) (with the `Actual` cell), [`doc-pull`](../skills/doc-pull.md), [`decide`](../skills/decide.md), [`verify`](../skills/verify.md), [`design`](../skills/design.md), [`business-analyst`](../skills/business-analyst.md), [`readiness`](../skills/readiness.md) (`column` for the cost columns, the `Forecast` cells), [`genesis`](../skills/genesis.md) (Inbox rows). The rules are in [`doc-sync`](../skills/doc-sync.md) and its `references/docs-ops.md`. |
| Reads | The snapshot (or the doc's files), `.claude/doc-state.json` (the tab body node id), the project's `CLAUDE.md`, the table-id cache |
| Writes | Claude Doc: only its cache `<git common dir>/groovio/doc/tables.json`. Markdown doc: the tab's file. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`MirrorAndPack`, `MarkdownEnglish`) |
| Source | [`scripts/doc-ops.py`](../../scripts/doc-ops.py) |

## Usage

```sh
python3 -I scripts/doc-ops.py cell <tab> <row key> <column>=<value> [<column>=<value> ...] [--table-id ID] [--repo DIR]
python3 -I scripts/doc-ops.py row <tab> <key column> <column>=<value> [...] [--table-id ID] [--top] [--repo DIR]
python3 -I scripts/doc-ops.py column <tab> <key column> <column> [<column> ...] [--table-id ID] [--repo DIR]
```

| Argument | Meaning |
|---|---|
| `cell` | Change cells of an existing row: the row whose first cell is `<row key>` (`IN-012`, `R-017`, a change-id), in the first table of the tab that holds it. |
| `row` | Add a row to the table of the tab whose header has `<key column>`. Columns not given get `–`. |
| `column` | Add the named columns the table whose header has `<key column>` does not have yet, after its last column, every cell `–`. Columns it already has are skipped. Made for the optional Tracker columns `model`, `forecast`, `actual`. |
| `<tab>`, `<column>` | A key (`tracker`, `map`, `state`, `change_id`) or the label in the doc's language (`Tracker`, `Stav`). Skills use keys, which resolve in every language. |
| `--table-id ID` | The table's id in the Claude Doc. Given once, it is remembered per tab and header. |
| `--top` | Put the new row first (a newest-first table such as Journal › Releases). Markdown doc only. |
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |

Examples from the skills:

```sh
python3 -I scripts/doc-ops.py cell tracker add-export "state=in progress"
python3 -I scripts/doc-ops.py row map id id=IN-004 kind=change "text=Dark icons" state=new
python3 -I scripts/doc-ops.py row journal build build=2 date=2026-11-30 --top
python3 -I scripts/doc-ops.py column tracker change_id model forecast actual
python3 -I scripts/doc-ops.py cell tracker add-export "forecast=M · sonnet · \$3.00"
```

## How it works

### Claude Doc

The script finds the row and the column indexes in the Markdown snapshot, then prints the arguments of the connector's `update`. The model only sends them.

- A `cell` write carries `ifRev`, the revision of the snapshot the row index came from: export the tab right before, so a row added meanwhile makes the connector refuse instead of writing into the wrong row. A `row` insert carries no `ifRev`.
- A table's id is not in the Markdown. The first time, `table` is `null` and `todo` says how to get it: one `search` read for the row key shows the `<table id='…'>` around the hit. Pass it once with `--table-id`; it is stored in `tables.json`.
- The tab body node id comes from `.claude/doc-state.json`. When it is missing, `todo` says so.
- `--top` is refused: the connector's insert appends. Write a newest-first row as `doc-sync › references/docs-ops.md` shows.
- `column` prints two steps per new column, as `references/docs-ops.md` › Add a column describes: an insert after the cells of the table's last column (their ids come from one `view` of the table, header row included), then the header cell's label. The new body cells are filled with `–` by `doc-ops.py cell` after a fresh export. The JSON carries `added`, `snapshotRev`, `steps` and a `todo` list.

### Markdown doc

There is no connector. The same command writes the cell, the row or the columns into the tab's file and prints `applied: true`. The integrator commits the file. `column` adds the labels of the project's language to the header and `–` to every row.

## Output

One JSON object. Claude Doc:

```json
{"tab": "tracker", "row": "add-export", "snapshotRev": 61,
 "current": {"state": "proposed"}, "table": "tbl-7",
 "ref": {"object": "node", "id": "n-tracker"}, "engine": "prose",
 "container": {"kind": "project", "id": "<doc id>"},
 "payload": {"ops": [{"op": "replace",
   "target": {"kind": "cell", "table": "tbl-7", "row": 2, "col": 4},
   "ifRev": 61, "with": {"from": {"kind": "inline", "content": "in progress"}, "as": "text"}}]}}
```

`ref`, `engine`, `container` and `payload` are the `update` arguments. `current` is the cells as they stand. When an id is unknown it shows as `<TABLE_ID>` or `<BODY_NODE_ID>` and a `todo` list says how to get it.

Markdown doc:

```json
{"tab": "Tracker", "row": "add-export", "file": "product/05.2-Tracker.md", "current": {"state": "proposed"}, "applied": true}
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Printed (Claude Doc) or applied (Markdown doc). |
| 2 | Tab, table, row or column not found, or `--top` on a Claude Doc. |
| 3 | Nothing to change: every cell already holds the value (`ops: []`, or `applied: false`), or `column` found every column already there (`added: []`). |
| 64 | An argument of `cell` or `row` is not `Column=value`. |

## Related

- [`doc-snapshot.py`](doc-snapshot.md) keeps the snapshot this script reads.
- [Product doc](../product-doc.md): the two backends.
- [Troubleshooting](../troubleshooting.md): what to do when the connector refuses a write.
