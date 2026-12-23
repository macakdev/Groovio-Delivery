# Languages

> One choice, `ship.lang`, sets the language of the conversation, the product doc's tabs, columns and values, the OpenSpec artifacts and the router's report. English and Slovak are built in; any other language gets its own locale file in your project.

## What the language changes

| | Follows `ship.lang` | Always English |
|---|---|---|
| Conversation with you | ✓ | |
| Product doc: tab, column, value and brief labels | ✓ | |
| OpenSpec artifacts (proposal, design, tasks, specs) | ✓ | |
| The router's report | ✓ | |
| IDs (`R-012`, `AD-07`, change-ids) | | ✓ |
| Skills, agents and messages from scripts and hooks to the model | | ✓ |

A doc in German routes exactly like a doc in English: the scripts work with language-neutral **keys** (`tracker`, `depends_on`, `archived`) and look the doc up by the **labels** of its language.

## Locale files

| File | Holds |
|---|---|
| `locale/en.json`, `locale/sk.json` (in the plugin) | The built-in languages |
| `.claude/groovio-locale.json` (in your project) | Your own language, or your overrides of a built-in one |

The labels are loaded in this order: the plugin's `locale/<lang>.json`, then your project's `.claude/groovio-locale.json`, then English for any key still missing.

A locale file has these groups:

| Group | Examples (English) |
|---|---|
| `tabs` | Map, Inbox, Requirements, Decisions, Tracker, Briefs, Journal |
| `sections` | Gates, Checks, Verifications, Evidence, Agent decisions, No board, Review notes |
| `canvas` | Current, Explore, Archive |
| `columns` | ID, Kind, Status, Change-id, Depends on, Boards |
| `values` | Tracker states, Inbox kinds and states, requirement and decision states |
| `brief` | Scope, Out of scope, Done when, Verification, AD, Boards |
| `header` | Authority, Valid as of, For the agent |
| `terms` | `no board`, `not drawn`, `not run`, `Nothing yet.` |
| `ui` | The router's report lines, with `{placeholders}` |

A value may be a list: the first form is written, every form is read. That is how English accepts both `Status` and `State`.

## Another language

[`init`](skills/init.md) handles it: it takes the English locale (`language.py template <code>`), translates every value, writes `.claude/groovio-locale.json` and checks it:

```sh
python3 -I scripts/language.py check .claude/groovio-locale.json
```

The check refuses a file that drops a key, changes a `{placeholder}` or gives two values of one group the same form. Keys and placeholders are never translated.

To add a language to the plugin itself, see [CONTRIBUTING › Adding a language](../CONTRIBUTING.md#adding-a-language).

## Projects from before 1.0

Before 1.0 every project worked in Slovak. A project whose `ship.plugin` is older than 1.0 and has no `ship.lang` is still read as Slovak; [`upgrade`](skills/upgrade.md) writes `lang: sk` into it, and [`project-check.py`](scripts/project-check.md) reports the missing key.

## Commands

| Command | Prints |
|---|---|
| `language.py lang` | The project's language |
| `language.py labels` | Every label of the doc in that language, as JSON |
| `language.py check` | Checks locale files against `locale/en.json` |
| `language.py template <code>` | A new locale file to translate |
| `language.py guess` | The language an existing doc is written in, from its tab names |

See [`language.py`](scripts/language.md).
