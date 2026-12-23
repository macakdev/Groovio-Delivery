# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

groovio-delivery is a Claude Code plugin (no build step): skills hold the delivery procedure, `scripts/` hold the deterministic parts, `hooks/hooks.json` wires the automatic mode. README.md is the reference for every lane, every `ship:` key and the hooks; CONTRIBUTING.md lists the principles a change must keep. Read both before changing behaviour.

## Commands

```sh
python3 -I tests/all.py                             # all seven test files side by side (about 30 s); one by one:
python3 -I tests/test_route.py                      # router (anonymised notes-app snapshot in tests/fixtures + wave rules)
python3 -I tests/test_route.py Waves.<test_name>    # one router test (unittest names)
python3 -I tests/test_heavy_gate.py                 # the PreToolUse heavy-command and worktree gates
python3 -I tests/test_project_check.py              # is a project up to date (project-check.py)
python3 -I tests/test_doc_scripts.py                # snapshot hook, mirror, pack, doc-ops, preflight, change-check, init, languages, Markdown doc, decision page
python3 -I tests/test_usage.py                      # worker cost per change, 5-hour peaks (usage.py); retro.py
python3 -I tests/test_wiki.py                       # wiki/ covers every skill, agent, script, hook and ship: key; links and flags
tests/test-hooks.sh                                 # hooks, check slots, ship-check, reaper, preflight (tests/.tmp, rebuilt each run)
python3 -I scripts/language.py check                # every locale file against locale/en.json
python3 -I .github/privacy-check.py --all           # no home paths, e-mails, tokens (hooks: --install-hooks)
claude plugin validate .                            # manifest and components
python3 -I evals/build.py                           # regenerate evals/<group>/<case>/ from the table in build.py
RUNS=1 evals/run.sh claude-opus-5-6                 # eval suite on a model; costs real money ($10–20 at 3 runs), ask first
python3 -I scripts/route.py --repo <project> [--parallel N] [--json]   # the router against a real project's mirror
python3 -I scripts/init.py detect --repo <project>  # what /init would propose for a project
python3 -I scripts/project-check.py --all           # which installed projects are behind the plugin, and why
```

All seven test files must pass before a commit. Evals run only when a skill's trigger text (`description`, `when_to_use`) or a lane's procedure changed, and only after the user agrees to the cost.

## Architecture

- **Lanes are skills** (`skills/<lane>/SKILL.md`): `init`, `route`, `ship-change`, `ship-wave`, `design`, `fix`, `release`, `decide`, `verify`, `doc-pull`, `doc-push`, `doc-migrate`, `upgrade`, `delivery-retro`, `business-analyst`, `readiness`, `genesis`. Their `when_to_use` lines are the routing contract the evals test (English phrases first, Slovak kept as examples). `ship`, `doc-sync` and `project-docs` are reference skills the lanes load. Everything project-specific lives in the project (`CLAUDE.md` links, `openspec/config.yaml` `ship:` block, the doc's Delivery › Protocol gates); a skill stops and names what is missing instead of guessing.
- **Language** (1.0): `ship.lang` picks the project's language (default `en`; no key and `ship.plugin` < 1.0 means `sk`, the pre-1.0 default). `scripts/groovio_lib.py` › `vocab(repo)` loads `locale/<lang>.json`, then the project's `.claude/groovio-locale.json`, English for missing keys. Code speaks in keys (`tracker`, `depends_on`, `archived`), the doc in labels; reading accepts the language's forms and the English ones. Messages to the model are English; only what a skill prints verbatim (the router's report, `ui` keys) is localised. `doc-ops.py` takes keys for tabs and columns, so skills write their commands with keys. `scripts/language.py` (not `locale.py`: scripts put their folder on `sys.path`, which would shadow the stdlib module) prints the language, the labels, a template, and checks locale files.
- **Doc ↔ repo.** The product doc (`project-docs` structure, Inbox schema 2) is the source of intent; the repo is the execution copy. `Product doc:` in the project's CLAUDE.md picks the backend: a claude.ai URL → Claude Doc (tabs exported as Markdown, the PostToolUse hook `doc-snapshot.py` stores them in `<git common dir>/groovio/doc/` and replaces the tool result with one line; writes through the connector with the arguments `doc-ops.py` prints); a folder → Markdown doc (`lib.snapshot_tabs` reads the files, `NN-Label.md`; `doc-ops.py` writes them; the integrator commits). `.claude/doc-state.json` holds `pushedCommit` (and tab revisions for a Claude Doc). The router reads a mirror at `<git common dir>/groovio/tracker.json` (schema 2: keys plus `stateLabel`), rebuilt by `mirror.py`, never committed.
- **Scripts parse, the model decides.** `mirror.py`, `pack.py`, `doc-ops.py`, `preflight.py`, `change-check.py`, `init.py` (all on `groovio_lib.py`) do the parsing and writing. A skill must never go back to reading doc tables as XML or to hand-composed cell writes; a new need is a new script command with a test in `tests/test_doc_scripts.py`. The snapshot hook contract (`tool_response` as a content array or a "saved to <file>" sentence, `updatedMCPToolOutput` as a content array) is undocumented: recheck it with a one-call `claude -p` run after a Claude Code update when exports start arriving as base64.
- **Business analysis:** `business-analyst` is the one lane that looks at the product rather than the delivery. It writes only Product › Business analysis (moving the previous report to Journal), Inbox `decision` rows `BA-NN: …` and one Map › ID glossary row, and with a Markdown doc commits those files; `agents/ba-critic.md` attacks its draft in a fresh context. Its proposals reach code only through `/decide` → doc-sync capture → `/ship-change`; keep its handoff block, `decide` and `doc-sync` › Capturing features consistent. Its run folder is `<git common dir>/groovio/ba/<date>/`.
- **Cost before and after** (1.1): `forecast.py` prices a change from its brief's `Size` line (priors in the script until 5 archived `## Cost` sections per bucket), picks the worker model (`model`: the Tracker's `Model` cell, else the narrow heavy rule; never "big → opus"), freezes the forecast at the claim and writes `## Cost` into `design.md` before archive (`actual`, from `usage.py --change`; a category and a reason beyond `ship.forecast.variance`). `ship-change`, `ship` (claim, spawn, integrate 6) and `doc-push` (`Actual` cell) must stay consistent with it.
- **Readiness and genesis** (1.1): `readiness` settles a wave's questions up front; its `Pre-answered` brief line is honoured by `ship-worker`, `ship-change` and `ship` (never for money, accounts, contracts, secrets, real users' data, security), and `readiness.py record/check` hands the focus and budget answers to `ship`. `genesis` runs researcher agents, a critic and a planner into `<git common dir>/groovio/genesis/<date>/`; only the main thread writes the doc, and `genesis.py check-plan` gates the plan.
- **The decision page** (1.2): `decisions.py` collects what waits on the user, checks the model's `items.json` and serves `decisions.html` on 127.0.0.1; its end (run in the background) is the signal that the answers are there. The procedure is one file, `skills/decide/references/decision-page.md`, used by `decide`, `design`, `readiness`, `genesis` and `ship`; a lane never copies it. The page gets text only (no HTML from the doc, no local paths); its strings are the `decide.*` keys of the locales. A gate's answer goes into `report.json` (`gate.answer`), which `ship` resumes the worker with. Look at the page in a browser, light and dark, after a change of `decisions.html`: no test sees it.
- **Seen before archived:** `change-check.py --final` (evidence for a visible change, nothing "not run", `review.json` = pass; `--notes` puts the reviewer's notes into `design.md` before the pack is deleted) and `agents/ship-reviewer.md` gate the archive in `ship-change`, `ship` and `ship-worker`; these three and `doc-push` (the `review` and `verify` rows) must stay consistent.
- **Waves** (`skills/ship`, `agents/ship-worker.md`): one integrator (main thread, the only doc writer) and two `ship-worker` subagents per change, one after the other (propose → `proposed`, then a fresh one with `resume: apply`), in `.claude/worktrees/<id>` with a context pack in `.claude/ship/<id>/`. Workers never rebase, merge, archive or touch the doc; the integrator integrates one change at a time. Workers get opus only by the narrow rule in `skills/ship`. The main thread is more than half of the price in most projects: measure a change to the lanes with `scripts/usage.py --roles` (the price of an archived change with its main thread), not by the workers alone (`--window --budget` is the `ship.budget` check before each spawn). `scripts/worktree-gate.py` (PreToolUse, keyed on the hook input's `agent_type` and `agent_id`) keeps a worker's writes, `cd` and git inside its own worktree and pack and refuses the integrator's steps; keep it in step with the boundaries in `agents/ship-worker.md`.
- **The machine is shared:** `scripts/ship-lock.sh` keeps `ship.slots` check slots in the git common dir (shared by every worktree and session), exclusive mode drains them; `ship-check.sh` runs every step in a slot; `heavy-gate.py` (PreToolUse) refuses a `ship.heavy` command outside a slot (`--test CMD…` shows how a regex treats commands); `ship-reap.sh` stops what a dead worker left. A change to how checks run must keep these four consistent with the `ship`, `ship-worker`, `ship-change` and `fix` skills.
- **Hooks:** the doc hooks act only in a project whose `CLAUDE.md` has `Product doc:`; the heavy-command gate acts on `ship.heavy` alone and the worktree gate on any `ship-worker`. bash cannot read YAML, so hook scripts read single `ship:` keys with `sed`/regex, or call a Python script.
- **Staying in step:** `scripts/project-check.py` compares a project with the plugin (installed version vs its marketplace, `ship.plugin` vs the running version, `ship.lang`, doc schema, `.gitignore`, `DEPRECATED` keys, project skills named like plugin skills). SessionStart says it first; every lane that writes runs it in its preflight and stops on an `outdated:` or `blocking:` line with the offer of `/upgrade`. A `notice:` (a newer plugin, a config that misses nothing) stops nobody. Only `CONFIG_SINCE` and `DEPRECATED` decide what a new version asks of a project.
- **Evals** (`evals/`): `build.py` is the single table of cases and graders; generated `case.yaml`/`fixture.sh` are never edited by hand. The fixture is a Slovak Claude Doc project (`lang: sk`); its `ship.plugin` is `@PLUGIN_VERSION@`, filled from `plugin.json` by `build.py`: rerun `build.py` after every version bump. They cannot grade doc writes (no connector in eval runs).

## Constraints that bit before

- macOS first: `/bin/bash` 3.2 (no `wait -n`, associative arrays, `case` inside `$(...)`), BSD `sed`/`stat`, no `timeout`. Python is stdlib only and runs with `-I`.
- Claude Code's sandbox refuses `setpgid`: never rely on process groups (`set -m`, `kill -- -PGID`); find processes by cwd or command line (`ship-reap.sh`).
- Text under `skills/`, `agents/`, `scripts/`, `hooks/` is generic: "the user", no person or project names. Test fixtures are fictional.
- A worker or integrator command shape that needs a permission prompt stalls a wave for hours: a new integration command goes into `wave-preflight.sh`'s allow-rule list. Never add an allow rule for `ship-lock.sh run` itself: it wraps any command.

## Where a change reaches — do all of it, in this order

A plugin change is finished only when every place below agrees with it. Skip a step only when it truly does not apply, and say which.

1. **Tests and manifest.** All seven test files green, `python3 -I scripts/language.py check` ok, `claude plugin validate .` clean.
2. **Version.** `.claude-plugin/plugin.json` `version`, the version badge in README and the `plugin:` line of the README `ship:` example bumped; `python3 -I evals/build.py` rerun.
3. **Docs.** A CHANGELOG entry (what and why, with numbers when it came from a real run); README tables and the `ship:` example updated for new keys, scripts or hooks; the wiki page of every skill, agent or script whose behaviour, arguments or output changed (`wiki/<section>/<name>.md`), plus `wiki/configuration.md` for a key and `wiki/hooks.md` for a hook. `tests/test_wiki.py` catches a missing page, not a stale one.
4. **Locales.** Every new label or `ui` line exists in every `locale/*.json`.
5. **Projects.** A version that removes or renames a `ship:` key adds it to `DEPRECATED` in `scripts/project-check.py`; one that asks anything of a project raises `CONFIG_SINCE` there. Both go into the `upgrade` skill's steps.
6. **Sessions.** Skills and hooks load at session start: say that running sessions need a restart.

When `docs/owner/CLAUDE.md` exists (the maintainer's checkout), follow it too.
