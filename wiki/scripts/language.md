# language.py

> The project's language and the locale files: prints the language and its labels, checks locale files, writes a template for a new language, and guesses the language of an existing doc.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | [`session-start.sh`](session-start.md) (`lang`, for the session's first lines), [`init`](../skills/init.md) (`template` for a language the plugin has no file for, then `check`), [`upgrade`](../skills/upgrade.md) (`lang`, and `guess` for a project without `ship.lang`), [`delivery-retro`](../skills/delivery-retro.md) (`lang`), the [`ship-worker`](../agents/ship-worker.md) agent (`labels`, for section titles in another language). The plugin's own check before a commit runs `check`. |
| Reads | `openspec/config.yaml` (`ship.lang`, `ship.plugin`), `locale/*.json`, the project's `.claude/groovio-locale.json`, the snapshot or the Markdown doc, `.claude/doc-state.json` |
| Writes | Nothing (`template` prints to stdout) |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Languages`, `MarkdownEnglish`) |
| Source | [`scripts/language.py`](../../scripts/language.py) |

## Usage

```sh
python3 -I scripts/language.py lang [--repo DIR]
python3 -I scripts/language.py labels [--repo DIR]
python3 -I scripts/language.py check [FILE ...] [--repo DIR]
python3 -I scripts/language.py template LANG
python3 -I scripts/language.py guess [--repo DIR]
```

| Command | What it does |
|---|---|
| `lang` | The project's language: `ship.lang`; without it `sk` when `ship.plugin` is older than 1.0, else `en`. |
| `labels` | Every label of the doc in that language, as JSON (group → key → label), with the project's own locale merged in. |
| `check [FILE ...]` | Check locale files against `locale/en.json`. Default: every file in `locale/`, plus the project's `.claude/groovio-locale.json` when `--repo` is given. |
| `template LANG` | A new locale to translate: `en.json` with `lang` set and `name` empty, on stdout. |
| `guess` | The language the existing doc is written in, from its tab names (snapshot, Markdown files, `.claude/doc-state.json`). |
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |

It is called `language.py`, not `locale.py`: the scripts put their folder on `sys.path`, which would shadow the standard library module.

## What `check` checks

A locale file holds the labels of the product doc (`tabs`, `sections`, `canvas`, `columns`, `values`, `brief`, `header`, `terms`) and the `ui` lines a skill prints as they are. A label may be a list: the first form is written, every form is read.

Errors (exit 1):

- the file is not valid JSON, or has no `lang`;
- a label is empty;
- two keys of one value group share a form (the doc could not be read back);
- a `ui` line is missing, or its `{placeholders}` differ from English.

Warnings (exit 0): a label or a value is missing. English is used for it.

## How `guess` decides

It counts the tab names that are distinctive for each known locale: labels two languages share (Tracker, Delivery, Inbox) say nothing. The locale with the most hits wins.

## Output

```text
$ language.py lang
en
$ language.py guess
en 7/7
$ language.py check
locale/en.json: ok
locale/sk.json: ok
```

`labels`:

```json
{"lang": "en", "labels": {"tabs": {"map": "Map", "tracker": "Tracker"}, "columns": {"depends_on": "Depends on"},
 "values": {"tracker_state": {"archived": "archived"}}}}
```

(Shortened.)

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done; `check`: no errors. |
| 1 | `check`: a file has errors. `guess`: no tab names, or none is distinctive (prints `unknown: …`). |
| 64 | `template` without LANG. |

## Related

- [Languages](../languages.md): how `ship.lang` and the locales work.
- [`groovio_lib.py`](groovio_lib.md): `vocab()`, which every script uses to read the doc.
- [`init.py`](init.md): `apply --lang` needs a locale.
