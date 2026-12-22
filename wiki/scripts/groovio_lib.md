# groovio_lib.py

> The shared library of the delivery scripts: git paths, the `ship:` block reader, the doc snapshot, Markdown tables and the project's vocabulary. Not a command.

| | |
|---|---|
| Kind | Python module, standard library |
| Called by | Imported by [`mirror.py`](mirror.md), [`pack.py`](pack.md), [`doc-ops.py`](doc-ops.md), [`doc-snapshot.py`](doc-snapshot.md), [`preflight.py`](preflight.md), [`change-check.py`](change-check.md), [`init.py`](init.md), [`language.py`](language.md) and [`route.py`](route.md). Not by [`project-check.py`](project-check.md), which has its own `ship:` reader. |
| Reads | `openspec/config.yaml`, the project's `CLAUDE.md`, the snapshot in `<git common dir>/groovio/doc/`, the files of a Markdown doc, `locale/<lang>.json`, the project's `.claude/groovio-locale.json` |
| Writes | Nothing |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (class `Lib`, and every script test that goes through it) |
| Source | [`scripts/groovio_lib.py`](../../scripts/groovio_lib.py) |

## Usage

The scripts run with `python3 -I`, which keeps the script's own folder off `sys.path`. Each importer adds it first:

```python
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib
```

The language script is called `language.py`, not `locale.py`, for the same reason: with the script folder on `sys.path`, a file called `locale.py` would shadow the standard library module.

## What it provides

### Git paths

| Function | Returns |
|---|---|
| `git(repo, *args)` | The stripped stdout of `git -C repo …`, or `''` when git fails. |
| `top(repo)` | The checkout's top level, or the absolute path of `repo` when it is not a git repository. |
| `common_dir(repo)` | The git common dir (absolute). It is never tracked and every worktree of the repo shares it. `None` outside git. |
| `groovio_dir(repo, *parts)` | `<git common dir>/groovio/<parts>`: where the snapshot, the mirror and the table-id cache live. |

### The `ship:` block

| Function | Returns |
|---|---|
| `ship_text(repo)` | The raw lines under `ship:` in `openspec/config.yaml`, or `None` when there is no block. The block ends at the next line that is not indented and not a comment. |
| `parse_block(text)` | A small YAML subset: nested maps, lists of maps or scalars, flow lists `[a, 'b c']`, quoted strings, literal and folded blocks, `true`/`false`, integers, `#` comments. |
| `ship(repo)` | The parsed block as a dict, or `None` when it is missing. |

It is not a full YAML parser. It covers what the `ship:` block uses; see [Configuration](../configuration.md) for the keys.

### Project links

| Function | Returns |
|---|---|
| `claude_md_links(repo)` | `{'doc': …, 'canvas': …}` from the `Product doc:` and `Design canvas:` lines of `CLAUDE.md`. |
| `doc_id(url)` | The id at the end of a claude.ai link: a UUID, or its last 22 characters. |
| `backend(doc)` | `claude-docs` for an `http(s)://` link, `markdown` for anything else (a folder in the repo), `None` when empty. |
| `markdown_dir(repo)` | The absolute folder of a Markdown doc, or `None` for a Claude Doc. |

### The doc snapshot

The [`doc-snapshot.py`](doc-snapshot.md) hook stores each exported tab of a Claude Doc as `<tab id>.md` plus `<tab id>.meta.json`. There is one meta file per tab and no shared index, because tabs are exported in parallel and a shared file would lose entries.

| Function | Returns |
|---|---|
| `snapshot_index(repo)` | `{'doc': id, 'tabs': {tab id: entry}}` from the meta files. Entries whose `.md` file is gone are skipped. |
| `state_tabs(repo)` | `{tab id: {'name', 'rev', …}}` as the state file has them, `{}` without one. |
| `tab_names(repo)` | `{tab id: tab name}` for every tab in the snapshot and the state file, without the doc's title an export's name starts with. |
| `strip_title(raw, state, labels)` | The rule behind `tab_names`: works out the title from the tabs whose name is known and removes it from all of them. |
| `snapshot_tabs(repo)` | Tab name → entry (`id`, `name`, `rev`, `bytes`, `at`, `file`, `path`). When a name is stored twice, the newest `rev` wins. For a Markdown doc the files in the repo are the snapshot (`markdown_tabs`). |
| `markdown_tabs(repo, folder)` | One entry per `.md` file of the folder (recursively, `README.md` skipped). `id` is the path relative to the repo; `rev` is the file's modification time. |
| `tab_name(filename)` | `03-Requirements.md` → `Requirements`, `05.2-Tracker.md` → `Tracker`. A leading number only orders the files. |
| `read_tab(repo, name)` | The Markdown of one tab, or `None`. |
| `read_tab_key(repo, vocab, key)` | A tab by its key (`tracker`, `briefs`) under any name it may have in the project's language. |
| `tab_entry(vocab, key, tabs)` | The snapshot entry of a tab by its key. |

### Markdown tables and sections

These read Markdown as the Docs connector exports it.

| Function | Returns |
|---|---|
| `tables(md)` | Every pipe table: `{'header': [...], 'rows': [[...]], 'line': <index of the header line>}`. Cells stay raw. A pipe escaped with a backslash does not split a cell. |
| `find_table(md, *columns)` | The first table whose header has all the columns (case-insensitive). A column may be a list of names. |
| `col(table, name)`, `cell(table, row, name)` | A column index, and a cell as plain text. |
| `clean(cell)` | A cell or heading without code ticks, bold and backslash escapes. |
| `sections(md)` | Headings as `(level, title, first line, end line)`. Headings inside code fences are ignored. |
| `section_text(md, start, end)` | The lines of one section. |
| `ids_in(text, pattern)` | Every id matching `pattern`, with ranges expanded (`R-020 to R-024`; also `–`, `až`, `bis`, `à`), unique and sorted. |
| `split_list(text)` | A comma-separated cell as a list. What follows a `;` is a note. A dash means empty. |
| `NONE` | The values that mean an empty cell: `''`, `–`, `-`, `—`. |

### Language and vocabulary

Code speaks in keys (`tracker`, `depends_on`, `archived`). The doc speaks in labels (`Tracker`, `Depends on`, `archived`, or the Slovak forms). See [Languages](../languages.md).

| Name | What it does |
|---|---|
| `project_lang(repo)` | `ship.lang` when set. Without it: `sk` when `ship.plugin` is older than 1.0 (the pre-1.0 default), else `en`. |
| `vocab(repo, lang)` | A `Vocab` for the project: `locale/<lang>.json`, then the project's `.claude/groovio-locale.json` merged over it (only when its `lang` matches). Missing keys fall back to English. |
| `load_locale(lang)` | One locale file of the plugin, or `None`. |
| `Vocab.label(group, key)` | The form to write: the first form in the project's language, else English, else the key. |
| `Vocab.forms(group, key)` | Every name to accept when reading: the language's forms, then the English ones. |
| `Vocab.tab(key)`, `Vocab.col(key)` | A tab label; every name a column may have (for `find_table`, `col`, `cell`). |
| `Vocab.key(group, label)` | A value label back to its key (`archivované` → `archived`). A label that starts with a known form matches only for `at_gate` (`waiting at gate G3`). |
| `Vocab.value(group, key)` | The label of a value. |
| `Vocab.ui(key, **kw)` | A `ui` line of the locale with its placeholders filled. Used for what a skill prints as it is (the router's report). |
| `PLUGIN_ROOT`, `LOCALE_DIR`, `PROJECT_LOCALE` | The plugin folder, its `locale/` folder, and `.claude/groovio-locale.json`. |

## Rules for changing it

- Standard library only. Python runs with `-I`.
- A new parsing need goes into a script command with a test in `tests/test_doc_scripts.py`, not into a skill that reads tables by hand ([CONTRIBUTING.md](../../CONTRIBUTING.md)).

## Related

- [How it works](../how-it-works.md): where the snapshot and the mirror sit.
- [Product doc](../product-doc.md): the two backends.
- [Files the plugin keeps](../files.md).
