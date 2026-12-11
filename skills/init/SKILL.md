---
name: init
description: Set a project up for groovio-delivery in one conversation — choose the language everything works in (English, Slovak or any other), where the product doc lives (a Markdown folder in the repo, or a Claude Doc), detect the stack and its check commands, write the ship block, the CLAUDE.md lines, the .gitignore lines and the doc skeleton, verify the heavy-command gate, and commit. The first thing a new user runs.
when_to_use: The user wants to start using the plugin in a project that is not set up yet (no `Product doc:` line in CLAUDE.md, no `ship:` block) — "set up groovio", "init delivery", "use this plugin here", "start a product doc for this repo", „nastav projekt pre groovio“, „inicializuj delivery“. Also when another lane stopped with "CLAUDE.md has no line Product doc". Not for a project that is already set up (that is /upgrade), not for defining a whole new product from an idea (that is genesis, which runs this setup itself) and not for changing the plugin itself.
argument-hint: "[--lang <code>] [--doc <folder>|claude-doc] [--dry-run]"
---

# Init

Arguments: `$ARGUMENTS`. Sets up the current repository. The user starting it authorizes writing the files below and one local commit; it never pushes, never installs anything without asking, and never overwrites a `ship:` block or a `Product doc:` line (those mean the project is set up: offer `/groovio-delivery:upgrade` and stop).

## Steps

1. **Look.** `python3 -I "<plugin root>/scripts/init.py" detect`. Not a git repository → offer `git init` and stop until the user agrees. `has.productDoc` true or a `ship:` block present → offer `/upgrade`, stop. Check `openspec --version` (2.0 or newer); missing → tell the user to install the OpenSpec CLI (`npm install -g @fission-ai/openspec`), and go on: the lanes that write changes will stop until it is there.

2. **Ask, in one message** (an AskUserQuestion with up to four questions, skipping what `$ARGUMENTS` already answered):
   - **Language** for the conversation, the product doc and the OpenSpec artifacts. Offer English (default), Slovak, and "another language" (the user names it). `detect` → `languages` lists the built-in ones.
   - **Where the product doc lives.** *A Markdown folder in this repo* (default: `product/`; no account or connector needed, the doc is versioned with the code) or *a Claude Doc* (claude.ai; needs the Claude Docs connector in this session; comments and a Design canvas for boards).
   - **A Design canvas** for screen designs (a claude.ai artifact, with either doc): *yes* (created now; `/design` draws variants on it and the reviewer compares screenshots with its boards), *later* (run `/design` when the first screen needs one; until then boards are image files referenced from Design › Screens) or *no* (a product without screens). Only offer *yes* when the Artifact tool is available in this session.
   - **The checks**, only when `detect` → `notes` says the full check is missing or unclear: show what was found (`ship.ci`, `ci_task`, `ui.run`, `release.run`, `heavy`) and ask for the full check command.

3. **A language the plugin has no locale for** (not in `languages`): `python3 -I "<plugin root>/scripts/language.py" template <code>` gives the English locale; translate every **value** (never a key, never a `{placeholder}`), keep the meaning of each label short and natural for that language, keep lists as lists, and give each value of a group a distinct form. Write it to `.claude/groovio-locale.json`, then `python3 -I "<plugin root>/scripts/language.py" check .claude/groovio-locale.json` must say `ok` (fix and repeat on an `error:`; a `warning:` means the English label is used). Show the user the tab names and the Tracker states you chose in one line.

4. **Apply.** Show the `ship:` block you are about to write (from `detect`, with the user's answers) and write it in the same turn unless the user changed something:
   - Design canvas *yes*: create it first with the Artifact tool, following `project-docs` › Design canvas conventions (pages named with the chosen language's `canvas` labels: Current, Explore, Archive), and pass its URL as `--canvas <url>` below.
   - Markdown doc: `python3 -I "<plugin root>/scripts/init.py" apply --lang <code> --doc product/ [--canvas <canvas url>] [--set key=value …]`.
   - Claude Doc: first create the doc with the connector in the `project-docs` structure (skill `project-docs` › Creating a new project doc), with the tab names, column names and values of the chosen language (`python3 -I "<plugin root>/scripts/language.py" labels` after the locale exists, or the locale file itself). Then `init.py apply --lang <code> --doc <doc url> [--canvas <canvas url>] [--set …]`.
   `--set` takes dotted keys for nested ones (`--set ui.run='make ui-smoke' --set ui.screenshots=out/ui`). Keys the project has no real command for are left out, never guessed (README › `ship:` lists them all).

5. **The heavy-command gate.** When `ship.heavy` was written: run `python3 -I "<plugin root>/scripts/heavy-gate.py" --test '<command>' '<command>' …` for the project's real commands (`ship.ci`, `ci_task`, the build, a lint, an install); it prints `refused` or `allowed` per command. It must refuse full test runs and builds, and let lint, read-only and install commands through; adjust `heavy` and rewrite the block until it does.

6. **Fill what only the user knows**, in the chosen language, briefly: Product (one paragraph: what it is, for whom), Delivery › Protocol (the gates G1…Gn with the meanings in `project-docs` › Protocol: scope, new dependency, real data or accounts, outside the repo, privacy, stuck after three attempts, missing or contradictory board; the checks that must hold before archive), and each tab's **For the agent** line. Ask at most one question for it; leave a tab with its "Nothing yet." line when the user has nothing yet.

7. **Commit** on the current branch: `git add` the written files and `git commit -m "chore: groovio-delivery <version> (init)"`. Then stamp the sync state, `python3 -I "<plugin root>/scripts/doc-snapshot.py" stamp --pushed HEAD`, and commit the state file alone: `git commit -m "chore: doc-push" -- .claude/doc-state.json` (a commit of only that file is a sync commit, never counted as unsynced work). The checkout must end clean, or the first `/ship-wave` stops on it.

8. **Say what is next**, in the chosen language, in at most four lines: describe the first feature in your own words (it becomes an Inbox `change` row and a requirement), or `/groovio-delivery:genesis` to define a whole new product at once, `/groovio-delivery:route` shows what is ready, `/groovio-delivery:ship-change <change-id>` builds one change, `/groovio-delivery:ship-wave` builds several in parallel. A new session is needed for the hooks to see the project (SessionStart).

## Rules

- Everything the user reads from now on is in the chosen language; the plugin's scripts answer the model in English.
- Never write the product doc's content beyond the skeleton and step 6; requirements and briefs come from the user through doc-sync (Capturing features).
- `--dry-run`: steps 1–4 with `init.py apply --dry-run`, nothing written, nothing committed.
