# project-check.py

> Is this project up to date with the plugin? One line per thing that is not: the installed plugin, the project's config version and language, the doc schema, `.gitignore`, retired `ship:` keys, project skills that compete with plugin skills. Read-only.

| | |
|---|---|
| Kind | Python, standard library. Does not use [`groovio_lib.py`](groovio_lib.md). |
| Called by | [`session-start.sh`](session-start.md) (said first at session start), [`preflight.py`](preflight.md) (its `outdated` and `blocking:` stops, so every lane that writes stops on it), [`upgrade`](../skills/upgrade.md) (steps 1 and 10, and `--all`), [`delivery-retro`](../skills/delivery-retro.md) (step 1), [`business-analyst`](../skills/business-analyst.md) (`--all`, to list the products) |
| Reads | The project's `CLAUDE.md`, `openspec/config.yaml`, `.claude/doc-state.json`, `.gitignore` (through `git check-ignore`), `.claude/skills/` and `.claude/commands/`; the plugin's `plugin.json`; Claude Code's `known_marketplaces.json` and the marketplace's `marketplace.json`; with `--all`, Claude Code's `installed_plugins.json` |
| Writes | Nothing |
| Tests | [`tests/test_project_check.py`](../../tests/test_project_check.py) |
| Source | [`scripts/project-check.py`](../../scripts/project-check.py) |

## Usage

```sh
python3 -I scripts/project-check.py [--repo DIR]
python3 -I scripts/project-check.py --all
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current git top level, else the current directory. |
| `--all` | Every project that has this plugin installed (from Claude Code's `installed_plugins.json`). Each line starts with the project folder's name and its installed version; a project with no finding prints `up to date`. |

## What it checks

A folder with neither a `Product doc:` line in `CLAUDE.md` nor a `ship:` block is not a project of this plugin: no output, exit 0. Otherwise, in order:

| Check | Finding |
|---|---|
| plugin | The plugin running here is older than the version its marketplace offers. The fix names the `claude plugin` commands, then a new session and `/upgrade`. A `notice`: no lane stops on it. |
| config | `ship.plugin` is missing, or its major.minor is older than `CONFIG_SINCE`, the last version that asked a project to change something (1.0). Older than the running plugin but not than that is a `notice`: nothing has to change. A patch release is not mentioned. |
| key | A `ship:` key in `DEPRECATED` (keys a version removed or renamed). Empty in this version. |
| lang | `ship.lang` is not set. |
| doc | The state file (`ship.doc_state`, default `.claude/doc-state.json`) has a schema other than 2. This one is `blocking`: it stops the lanes that write the doc until [`/doc-migrate`](../skills/doc-migrate.md) runs. `route`, `doc-pull` and the quiet `doc-push` go on ([`preflight.py`](preflight.md) `--allow-old-schema`). |
| ignore | A `.gitignore` line the plugin needs is missing: `.claude/.doc-push-pending`, `.claude/worktrees/`, `.claude/ship/`. |
| skill | A project skill (`.claude/skills/<name>`) or command (`.claude/commands/<name>.md`) has the name of a plugin skill and competes for the same sentences. |

It reads the `ship:` block with the shared parser of [`groovio_lib.py`](groovio_lib.md): comments, quoted values and any indentation are read as YAML.

A version that removes or renames a `ship:` key adds it to `DEPRECATED`, raises `CONFIG_SINCE` to itself and adds the change to the [`upgrade`](../skills/upgrade.md) skill's steps ([CONTRIBUTING.md](../../CONTRIBUTING.md)). A test holds the two together.

## Output

`<level>: <what> — <how to fix>`, one line per finding, nothing when up to date:

```text
outdated: the project config is for 0.9.0, the plugin is 1.0.1 — /groovio-delivery:upgrade
notice: the project config is for 1.1.0, the plugin is 1.3.0; nothing has to change — /groovio-delivery:upgrade offers the new optional keys, when it suits
outdated: ship.lang is not set (the language of the doc and of the conversation) — /groovio-delivery:upgrade
blocking: the product doc is on schema 1, the plugin writes schema 2 — the user runs /groovio-delivery:doc-migrate --dry-run, then for real
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Up to date or only notices, or not a project of this plugin. |
| 1 | Outdated. |
| 2 | Outdated, and a finding blocks doc writes. With `--all`: the worst code of all projects. |

## Related

- [`preflight.py`](preflight.md) turns `blocking:` lines into stops.
- The [`upgrade`](../skills/upgrade.md) lane fixes what it finds.
- [Configuration](../configuration.md): `ship.plugin` and `ship.lang`.
- [Hooks](../hooks.md): what SessionStart says.
