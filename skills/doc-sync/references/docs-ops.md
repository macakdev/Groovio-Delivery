# Claude Docs connector — the shapes that work

**Only for the `claude-docs` backend** (`Product doc:` is a claude.ai link; `preflight.py` → `backend`). A Markdown doc has no connector: `doc-ops.py` writes its files and everything else is an edit of a file (`doc-sync` › Markdown doc), so nothing on this sheet applies to it except the last section, Artifact tool, when the project has a Design canvas.

Labels in the examples are English (`Status`, `done`, `Inbox archive`); write the project's labels (`preflight.py` → `vocab`).

This sheet is what the delivery skills actually use, plus the fix for every refusal seen in 2 684 calls on one project (Oct–Nov 2026). Read it before the first **write** of a session and again after a compaction instead of guessing a shape.

`C` = `{"kind":"project","id":"<doc id>"}`. Ids are always written in full (`mey1925c6zw.422`, never `.422`).

## Order of preference

1. **Read through the snapshot** (`doc-sync` › Snapshot): `export` a tab as Markdown, the plugin's hook stores it, scripts parse it. About 300 characters of context per tab instead of 15–90 thousand.
2. **Write table cells and rows with `doc-ops.py`**: it prints the `update` arguments below, already filled in.
3. **The shapes on this sheet** for everything else (prose, lists, tabs), and for reads when the hook is not running.

The connector's `guide` is 30–45 thousand characters. Load the docs skill when the session lists one (it is one line); neither `export` nor `read` nor an `update` taken from this sheet needs the guide. Call `guide(["topic.editing"])` or `guide(["topic.tabs"])` only before an operation this sheet does not show (moving blocks, restoring deleted text, comments), and never `topic.index` just to read.

## Export (the snapshot)

`export( container = C, file = "<tab id>", format = "markdown" )` — the tab id is `files[].id` of the tab list (`doc-snapshot.py want` prints the ones it knows). Send the exports of one lane in a single message. With the plugin's hook running the result is one line naming the stored file; a result holding `bytes_b64` means the hook is not running: do not decode it by hand, read as below.

## Reads

| Need | Call |
|---|---|
| Tab list (tab id, body node id, name) | `read( ref = {"object":"project","id":"<doc id>"} )` — **no** `container`, no `payload` |
| Outline of one tab | `read( ref = {"object":"node","id":"<body id>"}, engine = "prose", container = C, payload = {"projection":"outline"} )` |
| One table, list or section in full | `… payload = {"kind":"view","parentId":"<full block id>"}` |
| What changed since my last read | `… payload = {"kind":"view","sinceRev":<rev>}` (empty diff = ids and hashes still valid) |
| Find a term | `… payload = {"kind":"search","text":"G1"}` |
| Partial result (`complete:false`) | repeat with the keys of `next` added to the same `payload` |

- `read` takes only `ref`, `engine`, `container`, `payload`. Nothing else at the top level.
- Never send a tab read without `payload`: that is the whole tab (50–100k characters).
- `outline` takes no `parentId`.
- Body node id = `files[].content.id` from the tab list; `doc-state.json` keeps it per tab as `node`.

## Table cells and rows

`python3 -I "<plugin>/scripts/doc-ops.py" cell <tab key> <row key> <column key>=<value> …` and `… row <tab key> <key column key> <column key>=<value> …` (keys from `vocab`: `tracker state=…`, `map id …`) print these operations with the row, the column and `ifRev` taken from the snapshot; the shapes are here for the cases the script does not cover.

Row and column indexes count in the table as read: `row` 0 = the header row, `col` 0 = the first column. Take them from the `view` you just did, or from the Markdown export (the header line is row 0, the data lines follow in order). A `search` for the row's key shows the table's id and, as `<gap blocks='N'/>` before the row, its index.

**Set a whole cell** (the way to change a Status cell — `find` misses text split into runs such as `do` + `ne`):

```json
{"op":"replace","target":{"kind":"cell","table":"<table id>","row":7,"col":5},"ifRev":<rev of that view>,
 "with":{"from":{"kind":"inline","content":"done"},"as":"text"}}
```

**Words inside one cell** (`within` is an object, never a string id):

```json
{"op":"replace","target":{"kind":"find","text":"–","within":{"kind":"cell","table":"<table id>","row":7,"col":6}},
 "with":{"from":{"kind":"inline","content":"add-pr-list"},"as":"text"}}
```

**Append a row** (every cell spelled, in the order of the header row):

```json
{"op":"insert","target":{"kind":"blocks","ids":["<table id>"]},"side":"end",
 "source":{"as":"blocks","from":{"kind":"inline","content":[{"type":"row","content":[
   {"type":"cell","content":[{"type":"paragraph","content":[{"type":"text","text":"IN-119"}]}]},
   {"type":"cell","content":[{"type":"paragraph","content":[{"type":"text","text":"2026-11-05"}]}]}]}]}}}
```

**Delete rows** (several row ids, `ifRev` alone): `{"op":"delete","target":{"kind":"blocks","ids":["<row id>","<row id>"]},"ifRev":<rev>}`

**Add a column** after a given column (one op; the ids are that column's cell in every row, header included):

```json
{"op":"insert","target":{"kind":"blocks","ids":["<cell id row 0>","<cell id row 1>","…"]},"side":"after","each":true,
 "source":{"as":"text","from":{"kind":"inline","content":""}}}
```

Then fill the new cells with whole-cell replaces (header first).

**Move rows to another tab** (no cross-tab move exists): append them to the target table (`as: blocks`, cells copied from the read), then delete them from the source with `ifRev`. Never retype from memory: copy from the `view`.

## Whole blocks

- `replace` / `delete` of a whole block carries `"ifHash":"<its h>"` **and** `"ifRev":<rev of the read that showed it>` beside `"op"`.
- Block ids are paragraph, listItem, table, row or cell ids. `<text id=…>` runs are character ids: quote their words with `find` instead.
- Markdown goes in `with` / `source`: `{"from":{"kind":"inline","content":"…"},"as":"markdown"}`; never `"markdown":` as a key of the op.
- At most 64 ops per `update`; keep each call small (a JSON payload of ~9 kB failed to parse once).

## Tabs

Create a sub-tab (e.g. Map › Inbox archive) with ONE `batch`, as in the guide's topic.tabs ex.1, with the placing member:

```json
{"verb":"update","ref":{"object":"project","id":"<doc id>"},
 "payload":{"kind":"patch","patch":[{"op":"set","path":["tabs","$lid:f"],"value":{"name":"Inbox archive","order":"b1","subtabOf":"<Map tab id>"}}]}}
```

Without the placing member the tab exists but does not show. Insert mention chips to it only after it exists with its final name.

## Refusals seen in practice and their fix

| Refusal (`reason` / `detail`) | Cause | Fix |
|---|---|---|
| `bad_request` „ref.id names a file, not a node“ | used the tab id to read content | read the body: `{"object":"node","id":"<content.id>"}` |
| `bad_request` „unknown key on the view arm“ / „belongs to another arm“ | mixed keys of `view`, `search`, `outline` | one arm per read, keys exactly as in Reads |
| `intent-shape` „query: unknown argument“ | extra top-level argument | only `ref`, `engine`, `container`, `payload` |
| `intent-shape` „ref: required“ | `ref` missing | every call names `ref` |
| `container` „a project … is a root“ | `container` on a doc-level read or patch | doc-level calls take `ref` alone |
| `bad_request` „the last id in blocks is a character id“ | a `<text id>` in `kind:"blocks"` | use the block id, or a `find` |
| `bad_request` „target.within is wrong_type“ | `within` given as a string | `within` is `{"kind":"cell","table":…,"row":…,"col":…}` |
| `bad_request` „markdown is unknown_key“ | content put on the op | `with`/`source` = `{"from":{…},"as":"markdown"}` |
| `bad_request` „outline … parentId does not ride beside“ | `parentId` with outline | outline alone, then `view` + `parentId` |
| `find_none` | quoted words are not as they stand (often split runs in a Status cell) | re-read that block; for cells use the whole-cell replace |
| `guard_mismatch` | the block changed since the read | The user's edit wins: re-read with `sinceRev`, redo from what stands, retry once, never `force` |
| `shape_mismatch` „a table cell keeps at least one block“ | deleted a cell's last paragraph | replace the cell's content instead |
| `unknown_id` | stale or shortened id | ids from the current read, in full |
| `too_many` | over 64 ops | split the call |
| `anchors_affected` | the edit removes words a comment hangs on | narrow the edit; never `allowDetach` in delivery commands |

## Artifact tool (design canvas, either backend)

- The user edits the canvas while the agent works, so the most common Artifact refusal is „you haven't viewed the latest version“. Read the canvas (`action: "read"`) right before every publish, merge your change into what came back, publish. Never `force`.
- A publish with `files` also needs `file_path` (the page itself).
- `read` with `path` takes only `url`, `path`, `paths`, `out_dir`; `list` with `scope: "files"` takes only `url`.
- Board files: `project/canvas.json` maps pages and titles; a board is `project/<File>.dc.html` (`File` of Design › Screens) and may import others (`<dc-import name="…">`) — fetch those too when you hand boards to a worker.
