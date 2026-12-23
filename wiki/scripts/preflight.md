# preflight.py

> Everything a lane checks before it starts, in one call and one JSON document: the stops, the project check, the language and its labels, git, the state file, the snapshot, the mirror and left-over workers. Read-only.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The first step of every lane that reads or writes the doc: [`ship-change`](../skills/ship-change.md), the [`ship`](../skills/ship.md) integrator ([`ship-wave`](../skills/ship-wave.md)), [`fix`](../skills/fix.md), [`design`](../skills/design.md), [`decide`](../skills/decide.md), [`verify`](../skills/verify.md), [`release`](../skills/release.md), [`doc-push`](../skills/doc-push.md), [`business-analyst`](../skills/business-analyst.md); with `--text`: [`route`](../skills/route.md), [`doc-pull`](../skills/doc-pull.md), [`upgrade`](../skills/upgrade.md) (for the `hint:` lines). It runs [`project-check.py`](project-check.md). |
| Reads | The project's `CLAUDE.md`, `openspec/config.yaml`, the plugin's `plugin.json`, git, the state file, the snapshot, the mirror, `.claude/ship/*/report.json`, the `openspec` CLI (`--version`) |
| Writes | Nothing |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`MirrorAndPack`, `MarkdownEnglish`) |
| Source | [`scripts/preflight.py`](../../scripts/preflight.py) |

## Usage

```sh
python3 -I scripts/preflight.py [--repo DIR] [--text] [--allow-old-schema]
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |
| `--text` | A few readable lines instead of the JSON. |
| `--allow-old-schema` | A doc on an old schema is not a stop. Used by [`route`](../skills/route.md), [`doc-pull`](../skills/doc-pull.md) and the quiet [`doc-push`](../skills/doc-push.md): they work without the Inbox's `Kind` column, so you still see the state and no archived change goes unrecorded before the migration. |

The environment variable `GROOVIO_OPENSPEC` names the `openspec` executable when it is not on `PATH`.

## What it checks

**Stops** (no lane may go on):

- `CLAUDE.md` has no `Product doc:` line;
- `openspec/config.yaml` has no `ship:` block;
- a required key is missing: `ship.base`, `ship.branch`, `ship.ci`, `ship.doc_state`;
- a `blocking:` line of the project check (the doc is on an old schema), except with `--allow-old-schema`.

**Not a stop for every lane:** `openspec.problem` is set when the `openspec` CLI is not found or is older than 2.0. Only the lanes that write OpenSpec artifacts (`ship-change`, `ship-wave`) stop on it.

**Outdated:** the `outdated:` and `blocking:` lines of [`project-check.py`](project-check.md). The lanes that write stop and offer [`/upgrade`](../skills/upgrade.md); read-only lanes print the lines and go on.

**Notices:** its `notice:` lines (a newer plugin version, a config that misses nothing). No lane stops on them.

**Hints** (weak setup, never a stop):

- the product has drawn boards but `ship.ui.run` is missing (visible changes cannot be verified);
- `ship.ci_task` is missing;
- `openspec/config.yaml` has no `rules:` or no `context:`;
- `CLAUDE.md` is over 12000 bytes and `ship.claude_md_budget` is not set;
- the project has another spec system (speckit);
- the repo has release tags (`build-*`, or `v` and a digit) but `ship.release` is missing.

**Unsynced commits.** `state.unsynced` counts the non-merge commits since `pushedCommit` that touch more than the state file (and, for a Markdown doc, its folder): the commits the doc has not heard about.

## Output

JSON keys:

| Key | Content |
|---|---|
| `stops` | The stops above. Empty means go. |
| `openspec` | `{found, version, ok, problem}`. |
| `outdated` | The project check's lines (`outdated: …`, `blocking: …`). |
| `notices` | Its `notice:` lines. |
| `hints` | The hints above. |
| `lang` | The project's language (`ship.lang`). The user is spoken to in it and the doc is written in it. |
| `vocab` | The doc's labels in that language: `tabs`, `sections`, `canvas`, `columns`, `brief`, `header`, `terms`, `values`. |
| `backend` | `claude-docs` or `markdown`. |
| `backendRules` | With `markdown` only: the path of `doc-sync`'s `references/markdown-doc.md`, which the lane reads before going on. |
| `repo`, `doc`, `canvas`, `ship`, `plugin` | The checkout, the doc and canvas links, the parsed `ship:` block, the plugin's version and folder. |
| `git` | `branch`, `base`, `onBase`, `dirty` (first 20), `dirtyCount`, `openChanges`, `archived` (count). |
| `state` | From the state file: `path`, `schema`, `pulledAt`, `pushedCommit`, `unsynced`, `tabs` (name → id and node). `null` when there is none. |
| `snapshot` | Tab name → `rev` and `ageMin`. |
| `mirror` | `path`, `ageMin`, `builtBy`, or `null`. |
| `workers` | Pack reports with status `running`, `proposed` or `gate`: a wave someone left. |

With `--text`:

```text
lang: en (speak to the user and write the doc in it; labels: preflight.py without --text, key vocab)
backend: markdown (read <plugin>/skills/doc-sync/references/markdown-doc.md before the next step: what differs with it)
git: main, clean, open changes: add-export
doc: schema 2, unsynced commits: 0
snapshot: Briefs rev 1793000000 (3 min), Tracker rev 1793000000 (3 min)
hint: ship.ci_task is missing: after each task either the full check runs or only a guess of the affected tests
```

A stop shows as a first line `STOP: …`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | No stops. |
| 1 | At least one stop. |

## Related

- [`project-check.py`](project-check.md): the `outdated` lines.
- [Configuration](../configuration.md): the `ship:` keys it reads.
- [Languages](../languages.md): `lang` and `vocab`.
