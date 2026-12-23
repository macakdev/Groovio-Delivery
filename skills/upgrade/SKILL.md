---
name: upgrade
description: Bring a project up to date with the groovio-delivery plugin — update the installed plugin, add the ship keys and .gitignore lines newer versions need (only for commands the project really has), record ship.lang and ship.plugin, allow rules for waves, competing old skills, and say when the product doc needs doc-migrate. Never writes to the product doc.
when_to_use: The project check says the project is outdated (SessionStart or a lane's preflight printed "outdated" or "blocking") and the user agrees to update, or the user asks — "update the project", "upgrade the plugin", "move to the new version", "is the project up to date?", "which projects are outdated?"; in Slovak „aktualizuj projekt“, „upgrade pluginu“, „prejdi na novú verziu“, „je projekt aktuálny?“, „ktoré projekty sú zastarané?“. Not for changing the plugin itself.
argument-hint: "[--dry-run] [--all]"
---

# Upgrade

Arguments: `$ARGUMENTS`. `--dry-run`: steps 1–3 only, print what would change, write nothing. `--all`: run `python3 -I "<plugin root>/scripts/project-check.py" --all`, print its lines (one per outdated thing per project, `up to date` for the rest) and stop; each project is upgraded in its own session.

**Language.** The script lines below are English. Speak to the user in the project's language (`python3 -I "<plugin root>/scripts/language.py" lang`; before step 4 sets it, a project from before 1.0 without `ship.lang` is Slovak).

The user asking for it, or answering "Update now" to a lane's question, authorizes the plugin update, the config and `.gitignore` edits and one local commit on the base branch. Allow rules and removing competing skills are asked separately. Never pushes; never writes to the product doc, on either backend (a Markdown doc's folder is not touched either).

## Steps

1. **Check:** `python3 -I "<plugin root>/scripts/project-check.py"`. No output → "The project is up to date (plugin <version>)." and stop.
2. **Plugin first.** A line `notice: plugin … is available`: run the two commands it names (`claude plugin marketplace update <marketplace>`, `claude plugin update <plugin>@<marketplace> --scope project`), then stop: "The plugin is updated to <version>. Close this session, open a new one and say "update the project"." This session still runs the old skills; the rest is done by the new version.
3. **Project state:** main checkout on `ship.base`, `git status --porcelain` empty, no open change in `openspec/changes/` (other than `archive/`). Otherwise say what and stop. Then read the plugin's `CHANGELOG.md` for every version after `ship.plugin` (all of it when the key is missing) up to the running one, and the README's Configuration section (the `ship:` keys, the `CLAUDE.md` lines and `.gitignore`). List for the user, before changing anything, what of it concerns this project: `ship:` keys, `.gitignore`, `CLAUDE.md`, permissions, the doc migration.
4. **Config** (`openspec/config.yaml`, block `ship:`):
   - add only the keys for which the project has a real command (read its Makefile, `package.json`, scripts, `CLAUDE.md`); never change an existing key except `plugin`; gates never go here;
   - **`lang`** (1.0; `project-check.py` reports it missing as `outdated: ship.lang is not set …`): the language of the doc and of the conversation. A project whose config has no `ship.lang` gets the language its doc is written in: `python3 -I "<plugin root>/scripts/language.py" guess` compares the doc's tab names (snapshot, Markdown files, `.claude/doc-state.json`) with every locale and prints `<lang> <hits>/<tabs>` (a pre-1.0 doc prints `sk`); when it prints `unknown`, ask the user once. Never translate an existing doc: the key follows the doc, not the other way round. A language without a built-in locale (`locale/<lang>.json`) also needs the project's `.claude/groovio-locale.json` (`language.py template <lang>`, translated, `language.py check` passing): that is the `/init` lane's job, say so and leave it to it. `language.py lang` prints what the plugin assumes until the key is written;
   - `heavy` (when the README of the running version has it and the key is missing): a regex for the project's builds, full test runs, UI and device runs. Check it before writing: `printf '%s' '{"tool_input":{"command":"<cmd>"}}' | CLAUDE_PROJECT_DIR=<repo> python3 -I "<plugin root>/scripts/heavy-gate.py"` with the config written, for each real command: builds and full suites must come back `deny`, lint, read-only, install and `live` commands must not;
   - `claude_md_budget` when missing: the size of `CLAUDE.md` in bytes, rounded up to thousands;
   - **what makes results visible and checkable** (0.8.0; `python3 -I "<plugin root>/scripts/preflight.py" --text` lists what is weak as `hint:` lines): `ui.run` + `ui.screenshots` when the project has any command that produces screenshots or a scenario run (a Makefile target such as `shot`, a simulator script) and the key is missing; `ui.paths` (globs of the source files that are UI, so a change touching them counts as visible even without a board); `ci_task` when a fast check exists; `device` (the command that installs or opens the current build where the user tries it); `review.paths` (globs of files where a mistake is costly: auth, payments, entitlements, privacy manifests); `release` when the project publishes with a script and the key is missing. Show each proposed line with the command it came from; never invent a command;
   - `rules:` and `context:` of `openspec/config.yaml` when missing: propose a short `context` (stack, language of the artifacts, architecture rules an agent cannot infer) and say that `rules` are the user's to write; a second specification system in the repo (speckit commands, `.specify/`) is named, never removed without asking;
   - `models.review`, `models.integrator`, `fresh_session` (1.3.0): optional and never added on your own; name them in one line (what each does: the README's Configuration section) and add one only when the user picks it;
   - a key from an `outdated: ship.<key> is no longer used` line: change it as the line says;
   - `plugin: <running version>` last, always.
5. **`.gitignore`:** add only the missing lines the check named.
6. **Show the diff, then commit** on the base: `chore: groovio-delivery <version>`. Do not push.
7. **Waves:** `"<plugin root>/scripts/wave-preflight.sh" <ship.base>`. Missing allow rules → show them and ask once (`AskUserQuestion`) whether to write them to `.claude/settings.local.json`; that file must be git-ignored (the preflight says when it is not).
8. **Competing skills** (a `competes with the plugin skill` line): show what the file says and ask whether to delete it; a project-specific variant the user wants to keep is renamed instead, so it no longer shares the plugin skill's name.
9. **Cost columns** (1.1): when the Tracker has no `Model`, `Forecast` and `Actual` columns, say once that `/groovio-delivery:readiness` adds them (with `doc-ops.py column tracker change_id model forecast actual`) and fills the Size lines and forecasts of the planned changes; this lane writes nothing to the doc. Without them everything works; the forecast and the actual cost are then only in the reports and in each archived change's `## Cost`.
10. **Doc:** a `blocking: the product doc is on schema …` line is never fixed here. Tell the user to run `/groovio-delivery:doc-migrate --dry-run` in a fresh session, check the classification, then run it for real while nobody else edits the doc. Until then every lane that writes the doc stops at its preflight, except `/route`, `/doc-pull` and the quiet `/doc-push` (`preflight.py --allow-old-schema`): they work without the `Kind` column and remind the user in one line, so the state stays visible and no archived change is lost.
11. **Check again** (`project-check.py`), then report.

## Report

In the project's language:

```
## Upgrade: <project> → <version>
**Plugin:** <old> → <new> | already current
**Config:** <keys added, one line each> · **.gitignore:** <lines> · **Commit:** <short sha>
**Waves:** allow rules <written | already there | declined> · **Skills:** <removed / kept / none>
**Still open:** <doc-migrate, a locale for /init, or "nothing">
**Next:** close the other sessions of this project and open a new one.
```

## When a lane finds the project outdated

Every lane that writes (ship-change, ship-wave and ship-change all, fix, design, decide, verify, release, business-analyst, readiness, doc-push) runs `preflight.py` first, whose `outdated` lines are the project check's output. When there are any it stops before anything else and shows the lines, then asks once (`AskUserQuestion`, the options in the project's language):

- **Update now** (when a line is `outdated:`) → this skill, then the user starts the lane again (after a plugin update in a new session);
- **Migrate the doc** (when a line is `blocking:`) → tell the user to type `/groovio-delivery:doc-migrate --dry-run` (only they can start it) and stop;
- **Go on this time without updating** → the lane goes on and says in its report that the project is outdated; not offered when a line is `blocking:` and the lane writes the doc;
- **Cancel**.

`doc-push` asks nothing (it is silent): it puts the lines into its report as one line and pushes as before (on schema 1 without the parts that need the Kind column). `route`, `doc-pull` and `delivery-retro` only print the lines first and go on. With `--dry-run` a lane only prints them. The `notices` (`notice:` — a newer version, or a config from an older one that misses nothing) never stop a lane and are never asked about; at most one line of the report. The `hints` of `preflight.py` (`hint:`) never stop a lane: they are one line of a report, and this skill's step 4 is where they get fixed.
