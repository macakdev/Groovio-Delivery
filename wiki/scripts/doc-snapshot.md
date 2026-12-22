# doc-snapshot.py

> The local snapshot of the product doc: a PostToolUse hook stores every Markdown export of a tab and hands the model one line instead; commands list, diff and stamp what is stored.

| | |
|---|---|
| Kind | Python, standard library. PostToolUse hook and command. |
| Called by | The PostToolUse hook in [`hooks/hooks.json`](../hooks.md) (matcher `mcp__.*Docs__export`, command `doc-snapshot.py hook`). The commands: [`doc-sync`](../skills/doc-sync.md) › Snapshot (`want`), [`ship-change`](../skills/ship-change.md), [`route`](../skills/route.md), [`doc-pull`](../skills/doc-pull.md) (`want`, `diff`, `stamp`, `mark`), [`doc-push`](../skills/doc-push.md) (`stamp --pushed HEAD`), [`init`](../skills/init.md) (`stamp --pushed HEAD`). |
| Reads | The hook input on stdin, the project's `CLAUDE.md` (`Product doc:`), the snapshot folder, `.claude/doc-state.json` |
| Writes | `<git common dir>/groovio/doc/<tab id>.md` and `<tab id>.meta.json` (hook, `ingest`), `<git common dir>/groovio/doc/seen/` (`mark`), the state file (`stamp`). Never the doc. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Snapshot`, `TitledExports`, `Stamp`, `MarkdownEnglish`) |
| Source | [`scripts/doc-snapshot.py`](../../scripts/doc-snapshot.py) |

## Usage

```sh
python3 -I scripts/doc-snapshot.py hook
python3 -I scripts/doc-snapshot.py ingest [FILE ...]
python3 -I scripts/doc-snapshot.py want [--json]
python3 -I scripts/doc-snapshot.py status [--json]
python3 -I scripts/doc-snapshot.py path <tab name | tab id>
python3 -I scripts/doc-snapshot.py mark
python3 -I scripts/doc-snapshot.py diff [<tab name> ...]
python3 -I scripts/doc-snapshot.py stamp [--pushed COMMIT] [--rev TAB=N ...]
```

Every command except `hook` also takes `--repo DIR` (default: `$CLAUDE_PROJECT_DIR`, else the current directory). `hook` ignores it: it takes the project from `$CLAUDE_PROJECT_DIR`, else the hook input's `cwd`, else the current directory.

| Command | What it does |
|---|---|
| `hook` | The PostToolUse hook. Reads the hook JSON on stdin, stores the export, replaces the tool output. |
| `ingest [FILE ...]` | Stores export results kept in files, or one result on stdin, under the tab id in the result. |
| `want` | The tabs delivery reads on every run, in the project's labels, with their tab ids when known (from the snapshot or the state file). For a Markdown doc: "nothing to export (Markdown doc)". |
| `status` | What is stored: tab, rev, bytes, when. |
| `path <tab>` | The stored file of one tab, by name or id. |
| `mark` | Copies the current tab files to `seen/`: the end of a pull. |
| `diff [<tab> ...]` | What changed since `mark`, as a unified diff per tab (lines cut at 400 characters). A tab not seen before is "new tab". |
| `stamp` | Writes the snapshot's tab revisions and `pulledAt` into the state file, and creates it when missing. |
| `--rev TAB=N` | With `stamp`: the revision of a tab just written (from the connector's ack). Repeatable. |
| `--pushed COMMIT` | With `stamp`: sets `pushedCommit` (short hash). A newly created state file gets `HEAD`. |
| `--json` | With `want` and `status`: JSON instead of tab-separated lines. |

The tabs `want` lists are Map, Requirements, Decisions, Design, Protocol, Tracker and Briefs.

## How the hook decides

- It acts only on an export with `format: "markdown"`.
- It finds the export result in whatever shape the tool result has: a dict, an MCP content array, or JSON inside a string. A result too large to be inlined arrives as a sentence "saved to `<file>`"; the hook reads the export from that file.
- It stores the tab only when the exported doc is the one the project's `CLAUDE.md` names as `Product doc:` (by the request's container id, or by the ids in the result). Any other export passes through untouched.
- It stores the tab under its own name. The connector names an export `<doc title> – <tab name>.md` (since 2026-12-22); the title is removed when a tab's name in the state file or a known tab label shows what it is, never at the first ` – `, which may belong to the tab's name. The exported name stays in the meta file as `export`. A name stored with the title is corrected on every read, and in the state file by `stamp`.
- It writes one meta file per tab, never a shared index: tabs are exported in parallel, so several hooks run at once.
- It replaces the tool output (`updatedMCPToolOutput`) with one line, so a whole tab costs the context about 300 characters.

The hook contract (`tool_response` shapes, `updatedMCPToolOutput` as a content array) is not documented by Claude Code. Recheck it after a Claude Code update when exports reach the model as base64 ([Hooks](../hooks.md)).

`stamp` writes to `ship.doc_state` when it is set, else `.claude/doc-state.json`. A newly created state file is put on schema 2 when the Inbox already has a Kind column.

## Output

The line the model sees after an export:

```text
Tab "Tracker" rev 61 (3660 B Markdown) is saved in <git common dir>/groovio/doc/<tab id>.md. Its content is not put into the context: scripts read it (mirror.py, pack.py, doc-ops.py), or Read or grep that file.
```

A meta file:

```json
{"name": "Tracker", "rev": 61, "bytes": 3660, "at": "2026-11-04T10:11:40+01:00", "file": "<tab id>.md", "id": "<tab id>", "doc": "<doc id>"}
```

It also has `"export": "App – Tracker"` when the connector put the doc's title in front of the name.

`want` (Claude Doc), one tab per line: name, tab id (`?` when unknown: one read of the doc gives the tab list), revision.

`stamp`:

```text
.claude/doc-state.json: 7 tabs, pulledAt 2026-11-04T10:15:02+01:00, pushedCommit abc1234
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done. The hook always exits 0. |
| 1 | `ingest`: nothing stored (no export of this project's doc). `path`: the tab is not in the snapshot. |

## Related

- [`groovio_lib.py`](groovio_lib.md) reads the snapshot for every other script.
- [`mirror.py`](mirror.md), [`pack.py`](pack.md), [`doc-ops.py`](doc-ops.md) read what it stores.
- [Product doc](../product-doc.md), [Files the plugin keeps](../files.md).
