---
name: fix
description: Quick-fix lane for a project-docs product — fix or polish what the user describes directly on the base branch, without OpenSpec, a change, a ticket or an Inbox row; checks run, and the commit carries Delivery, Doc and Board trailers so doc-push and release record it.
when_to_use: The user reports a bug or asks for a small tweak and does not want ceremony — "no spec needed", "just fix it", "fix it directly", "no ticket", "small tweak", "… doesn't work", "it's broken"; in Slovak „netreba spec“, „rovno oprav“, „len to fixni“, „bez ticketu“, „drobná úprava“, „nefunguje …“, „je to rozbité“; a crash report or a screenshot of a glitch. Not for a new capability, several screens, or something that contradicts an AD — say so and use ship-change or design.
argument-hint: "<what to fix, screenshot welcome> [--no-tests]"
---

# Fix

For "no spec needed", "just fix it" („netreba spec“, „rovno oprav“, „len to fixni“). Arguments: `$ARGUMENTS` (empty when started from the user's words: the fix is what the message and screenshots describe; "don't run the tests" („testy nepúšťaj“) = `--no-tests`). Several small things in one message are several fixes, one commit each.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read those. Speak to the user in that language; commit messages stay in English.

## When it is not a fix

Stop and say so in one line, with the alternative, when the request:

- adds a capability no requirement describes, or needs more than about one screen or one module → `/ship-change` (a change, created from the request);
- contradicts an AD → it needs a new AD: ask in one line, or ship it as a change;
- needs a new board, or several variants to choose from → `/design` first.

Changing an acceptance criterion or deviating from a board is fine: that is what the trailers record.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"` (one JSON: the `ship:` keys, git, the project check, `backend`). `outdated` not empty → stop before anything else, show the lines and ask as the `upgrade` skill › "When a lane finds the project outdated" says. `stops` → say them and stop.
2. **Git** (from the same JSON): the main checkout on `ship.base`, clean apart from untracked files the user is working on (leave them alone). Not on the base branch or other changes staged → say so and stop.
3. **Find the cause** before changing code: read the code, reproduce with a test or `ship.ui.run` screenshot when it is visual. Say the cause in one line.
4. **Fix it.** Small outputs (`/ship-change`, Apply). A regression test when the bug is in logic.
5. **Check:** `ship.ci`; for a visible change also `ship.ui.run` (a project without it: whatever shows the result — a screenshot target, the simulator) and **Read the image of the fixed screen yourself**: a fix the user reported from a screenshot is done when a screenshot shows it fixed, in light and dark when the product has both. Use the platform's own navigation, bars, sheets and alerts; never replace one with something of your own in a fix. Both through `"<plugin root>/scripts/ship-check.sh"` (a check slot: a wave or another session may be checking in this repo right now); reproducing with one test file goes under `"<plugin root>/scripts/ship-lock.sh" run --shared -- bash -c '<command>'`. With `--no-tests`, or when the user said not to run the tests, skip only the slow steps (`ship.hooks` entries and UI flows) and say so in the commit body; `ship.ci` still runs. Product docs (`ship.docs`) are updated in the same commit when the visible behaviour of a documented feature changed.
6. **Commit** on the base branch:

   ```
   fix: <what changed for the user, English, one line>

   <optional body: cause in one or two sentences>

   Delivery: fix
   Doc: R-NNN „<old criterion words>“ → „<new criterion words>“   (only when a written criterion changed)
   Board: <Screen.State>                                           (only when the UI now differs from that board)
   ```

   The session's attribution lines follow the trailers directly, with no blank line between: git reads only the last paragraph as trailers, and a blank line hides `Delivery: fix` from it. The criterion words in `Doc:` are quoted as the doc writes them, in its language.
7. **Report** two lines: the cause and the fix, the commit hash, and for a visible fix the screenshot you looked at. When the UI now differs from a board, offer `/design <Screen.State>` in half a line if the user wants the canvas to follow. Do not offer a deploy unless asked; `/release` collects fixes.

Nothing is written to the product doc here, on either backend: a Markdown doc's folder is not touched by the fix commit either; the trailers are the record. The next `/doc-push` applies `Doc:` and `Board:` trailers without asking (Claude Docs: through the connector; Markdown doc: it edits the files and commits them on the base), and `/release` lists the fix in Journal › Releases.
