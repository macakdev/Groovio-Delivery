# init.py

> Sets a project up for the plugin: `detect` proposes a `ship:` block from what the repo has, `apply` writes the doc link, the `ship:` block, the `.gitignore` lines, the state file and, for a Markdown doc, the skeleton of tabs.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`init`](../skills/init.md) lane (step 1 `detect`, then `apply`, or `apply --dry-run`); the [`genesis`](../skills/genesis.md) lane (`detect` first, then the setup, and at its skeleton step the check commands the skeleton brings as `--set ci=…`; a `ship:` block that exists already has only those keys edited). [`project-docs`](../skills/project-docs.md) describes the skeleton it creates. |
| Reads | The repo: `Makefile`, `package.json` and lock files, `./check`, `go.mod`, `Cargo.toml`, Python project files, Xcode/Swift files, `project.godot`, git branches; `CLAUDE.md`, `openspec/config.yaml`, `.gitignore`; the plugin's `plugin.json` and `locale/` |
| Writes | `detect`: nothing. `apply`: `CLAUDE.md`, `openspec/config.yaml`, `.gitignore`, `.claude/doc-state.json`, and for a Markdown doc the doc folder (one file per tab and a `README.md`). Nothing with `--dry-run`. It does not commit. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Init`, `QuickStart`) |
| Source | [`scripts/init.py`](../../scripts/init.py) |

## Usage

```sh
python3 -I scripts/init.py detect [--repo DIR]
python3 -I scripts/init.py apply --lang LANG --doc DOC [--canvas URL] [--set KEY=VALUE ...] [--no-skeleton] [--dry-run] [--repo DIR]
```

| Option | Meaning |
|---|---|
| `detect` | Print what it found and the `ship:` block it would write, as JSON. |
| `apply` | Write the setup. |
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |
| `--lang LANG` | The project's language. It needs a locale: the plugin's `locale/<lang>.json`, or the project's `.claude/groovio-locale.json` written before (see [`language.py`](language.md) `template`). |
| `--doc DOC` | `Product doc:`. A claude.ai link (Claude Doc) or a folder such as `product/` (Markdown doc). |
| `--canvas URL` | `Design canvas:`, optional. |
| `--set KEY=VALUE` | Set a `ship:` key over the proposal. Repeatable. A dotted key sets a nested one (`--set ui.run='make ui'`). Digits become numbers, `true`/`false` booleans. |
| `--no-skeleton` | Do not create the Markdown tab files (the folder already holds a doc). |
| `--dry-run` | Print what it would write, write nothing. |

## How it proposes the `ship:` block

`detect` looks at what the repo has, in this order, and keeps the first value for each key:

| Found | Proposes |
|---|---|
| `Makefile` targets | `ci` from `ci`/`check`/`test`; `ci_task` from `test-fast`/`test-unit`/`unit`/`test`; `ui.run` from `ui-smoke`/`e2e`/`ui`/`test-ui`; `release.run` from `deploy`/`release`; heavy targets into `heavy` |
| an executable `./check` | `ci: ./check` |
| `package.json` scripts | the same keys through `npm`, `pnpm`, `yarn` or `bun` (chosen by the lock file) |
| `go.mod`, `Cargo.toml`, `pyproject.toml`/`setup.py`/`requirements.txt` | a default `ci` (`go vet … && go test ./...`, `cargo test`, `python -m pytest`) |
| `Package.swift` or an Xcode project | only `heavy`; a note asks for the full check command |
| `project.godot` | only `heavy` (`godot … --headless`) |

Every proposal also has `base` (the remote's default branch, else `main`, `master`, `trunk` or `develop`, else the current branch), `branch: change/<change-id>`, `doc_state: .claude/doc-state.json`, `parallel: 2` and `slots: 1`. With no full check found, a note says that `ship.ci` is required. `apply` adds `lang` and `plugin` (the running version).

See [Configuration](../configuration.md) for every key.

## What `apply` refuses

`apply` never overwrites a setup. It stops with exit 1 when:

- `CLAUDE.md` already has a `Product doc:` line, or `openspec/config.yaml` already has a `ship:` block (that project wants [`/upgrade`](../skills/upgrade.md));
- the language has no locale;
- the Markdown doc folder already holds tab files (use `--no-skeleton`, or another folder).

When `openspec/config.yaml` does not exist, it is created with `schema: spec-driven` and a `context:` that names the stack and asks for artifacts in the project's language.

## The Markdown skeleton

For a Markdown doc, one file per tab, labelled in the project's language, each with its header (authority, valid as of, for the agent) and the fixed tables empty:

```text
00-Map.md  01-Product.md  02-Requirements.md  03-Architecture.md  03.1-Decisions.md  04-Design.md
05-Delivery.md  05.1-Protocol.md  05.2-Tracker.md  05.3-Briefs.md  06-Roadmap.md  07-Knowledge.md  08-Journal.md
```

(English names shown.) The Tracker's header is `Change-id | Capability | R | Depends on | Status | Commit | Date | Wave | Boards | Model | Forecast | Actual`: the last three are the cost columns ([Cost](../cost.md)). See [Product doc](../product-doc.md).

## Output

`detect`:

```json
{
 "repo": "<repo>",
 "stack": ["make", "node"],
 "ship": {"base": "main", "branch": "change/<change-id>", "doc_state": ".claude/doc-state.json",
          "ci": "make ci", "ci_task": "make test-fast", "heavy": "make (build|ci|test)\\b|…",
          "parallel": 2, "slots": 1},
 "notes": [],
 "has": {"claudeMd": true, "openspec": false, "productDoc": false, "projectLocale": false},
 "languages": ["en", "sk"],
 "plugin": "1.0.1"
}
```

`apply`: `wrote:` (or `dry run, would write:`), the files, then the `ship:` block.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | Refused: already set up, no locale for the language, or a Markdown folder that already holds tabs. |
| 64 | `apply` without `--lang` or `--doc`. |

## Related

- [`language.py`](language.md): `template` for a language the plugin has no locale for.
- [Getting started](../getting-started.md).
- [`project-check.py`](project-check.md): what keeps the project in step afterwards.
