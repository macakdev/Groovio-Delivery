# Contributing to groovio-delivery

Thanks for helping. This plugin runs unattended for hours on people's machines, so a change must hold up in a real run, not just read well. This guide explains how the repo is organised, what every change must keep consistent, and how to get a pull request merged.

## Ground rules

- **Open an issue first** for anything larger than a fix: a new lane, a new `ship:` key, a change to how waves integrate. A short description of the failure you saw, with numbers if you have them, is the best start. Most rules in this plugin come from a measured failure.
- **Small pull requests.** One behaviour per PR, with its tests.
- **Be kind.** Assume good intent; critique code, not people.

## How the repo is organised

| Path | What lives there |
|---|---|
| `skills/<lane>/SKILL.md` | The procedures (lanes). The frontmatter `description` and `when_to_use` are the routing contract: they decide which sentence starts which lane. `ship`, `doc-sync` and `project-docs` are reference skills the lanes load. |
| `agents/` | Subagents: `ship-worker` (builds one change in a worktree), `ship-reviewer` (fresh-eyes review before archive), `ba-critic`, `readiness-auditor`, and the genesis team (`genesis-market`, `genesis-scope`, `genesis-architect`, `genesis-design`, `genesis-critic`, `genesis-planner`). |
| `scripts/` | Everything deterministic, in stdlib-only Python and bash: doc parsing (`groovio_lib.py`, `mirror.py`, `pack.py`, `doc-ops.py`, `doc-snapshot.py`), routing (`route.py`), checks (`change-check.py`, `preflight.py`, `project-check.py`, `readiness.py`), locks (`ship-lock.sh`, `ship-check.sh`, `ship-reap.sh`), the clean-up of context packs (`ship-clean.sh`), hooks, `init.py`, `genesis.py`, `language.py`, cost (`usage.py`, `forecast.py`), `retro.py`. |
| `hooks/hooks.json` | Wires the scripts into Claude Code's hooks (automatic mode). |
| `locale/` | One file per built-in language: the labels of the product doc and the router's report lines. |
| `tests/` | Seven test files; see below. |
| `wiki/` | The user documentation: a page for every skill, agent and script, plus concepts and configuration. `tests/test_wiki.py` checks that it covers everything. |
| `evals/` | Model-level checks built on `claude plugin eval`; `build.py` generates every case from one table. |

## Principles a change must keep

1. **Scripts parse, the model decides.** Anything deterministic, such as reading a doc table, writing a cell, routing or checking a change, is a script command with a test. A skill never tells the model to read tables as XML or compose writes by hand.
2. **Language-neutral code.** Scripts work in keys (`tracker`, `depends_on`, `archived`). The labels a user sees come from the vocabulary (`lib.vocab(repo)`), never hard-coded. Messages from scripts and hooks to the model are English. Only what a skill prints verbatim to the user is localised (the `ui` keys).
3. **Both doc backends.** Every read and write of the product doc works for a Markdown folder and for a Claude Doc. `lib.snapshot_tabs` and `doc-ops.py` hide the difference; a skill names it where the steps differ.
4. **Generic text.** Skills, agents, scripts and hooks speak of "the user" and contain no project or person names.
5. **One writer.** Only the integrator (main thread) writes the doc, the base branch and `CLAUDE.md`. Workers stay inside their worktree and pack.
6. **The machine is shared.** Any heavy command runs inside a check slot. A change to how checks run must keep `ship-lock.sh`, `ship-check.sh`, `heavy-gate.py`, `ship-reap.sh` and the `ship`, `ship-worker`, `ship-change` and `fix` texts consistent.
7. **Seen before archived.** `change-check.py --final`, `agents/ship-reviewer.md`, `skills/ship-change`, `skills/ship`, `agents/ship-worker.md` and `skills/doc-push` must agree on what blocks an archive.
8. **macOS-safe shell.** `/bin/bash` 3.2 (no `wait -n`, no associative arrays), BSD `sed`/`stat`, no `timeout`. Python is stdlib only and runs with `python3 -I`. Never rely on process groups: Claude Code's sandbox refuses `setpgid`.
9. **No new permission prompts.** A command shape that needs a permission prompt stalls a wave for hours. A new integration command goes into `wave-preflight.sh`'s allow-rule list.

## Adding a language

1. `python3 -I scripts/language.py template <code> > locale/<code>.json`.
2. Translate every value. Never translate keys or `{placeholders}`. A value may be a list: the first form is written, every form is read (aliases). Every value in a group needs a distinct form.
3. `python3 -I scripts/language.py check` must print `ok` for your file.
4. Add a fixture-based test if your language has grammar the router's ID ranges or regexes might trip on (for example the word for "to" in `R-004 to R-006`, see `groovio_lib.ids_in`).
5. Add the language to the README section "Works in your language".

## Tests

All seven must pass before a PR is merged:

```sh
python3 -I tests/all.py            # all seven, side by side; or one by one:
python3 -I tests/test_route.py
python3 -I tests/test_heavy_gate.py
python3 -I tests/test_project_check.py
python3 -I tests/test_doc_scripts.py
python3 -I tests/test_usage.py
python3 -I tests/test_wiki.py
tests/test-hooks.sh
claude plugin validate .
```

**Personal data.** `python3 -I .github/privacy-check.py --install-hooks` installs a pre-commit and a commit-msg hook that refuse home paths, e-mail addresses (other than example and GitHub noreply ones), tokens and private keys. CI runs the same check on every file. Your own extra patterns (names, hosts) can go in `docs/owner/private-patterns.txt`; `docs/` is git-ignored.

A new script command gets a test in the matching file (most go into `tests/test_doc_scripts.py`). Fixtures are fictional. Never commit real project data.

**Evals** (`evals/run.sh <model>`) call a real model and cost money ($10–20 for a full run). Run them when you change a skill's `description` or `when_to_use`, or a lane's procedure, and say in the PR which cases you ran and on which model. `evals/build.py` generates the cases; never edit a generated `case.yaml` by hand, and rerun `build.py` after a version bump.

## Versioning and the changelog

- **Patch** (1.0.x): a fix, no config change.
- **Minor** (1.x.0): new behaviour. Existing projects see one `notice:` line and go on. A minor release that asks something of a project (a required key, a `.gitignore` line, a doc change) raises `CONFIG_SINCE` in `scripts/project-check.py` to itself, which stops the lanes until `/upgrade`, and says in the `upgrade` skill what a project needs.
- A release that removes or renames a `ship:` key adds it to `DEPRECATED` in `scripts/project-check.py` (with its version, and `CONFIG_SINCE` raised) and to the `upgrade` skill.

Bump `.claude-plugin/plugin.json`, the badge and the `plugin:` line of the README `ship:` example, rerun `python3 -I evals/build.py`, and add a `CHANGELOG.md` entry that says what changed and why, with numbers when the change came from a real run.

## Pull request checklist

- [ ] Tests green, `claude plugin validate .` clean
- [ ] New labels in every `locale/*.json`, `language.py check` ok
- [ ] Both doc backends considered
- [ ] README tables, `ship:` example and CHANGELOG updated for new keys, scripts or hooks
- [ ] The wiki page of every skill, agent or script whose behaviour changed (`wiki/`), and a page for anything new
- [ ] No project names, personal paths or real data
- [ ] Evals run (or why not) when trigger text or a procedure changed
