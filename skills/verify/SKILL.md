---
name: verify
description: Go through what waits for the user's own verification in a project-docs product — shipped changes the user agreed to check after archive on a real device, by playing, on a host machine or over days of real data — install the build when the project can, ask each item, record the result, and turn a failure into a fix or a change.
when_to_use: The user wants to check shipped work themselves or asks what waits for their check — "what should I verify?", "let's verify on the device", "put it on my device", "install the build for me", "let's go through the verifications"; in Slovak „čo mám overiť?“, „poďme overiť na zariadení“, „pusti to na mojom zariadení“, „nainštaluj mi build“, „prejdime overenia“ — or the router shows "To verify" and the user says to go ahead. Not for decisions (decide) and not for publishing a release (release).
argument-hint: "[IN-NNN ...] [--list] [--install]"
---

# Verify

The user's half of quality: what only they can see. Arguments: `$ARGUMENTS` (Inbox ids; none = every open `verify` row; `--list` = only print them; `--install` = only put the current build where the user can try it).

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc in it.

A change reaches this queue only when the user agreed, before it was built, to verify it after archive (`doc-sync` › Verification levels). Nothing here is decided for the user, and a row is closed only on their word.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"`. `outdated` → stop and ask as the `upgrade` skill › "When a lane finds the project outdated" says; `stops` → say them and stop. `backend: claude-docs` → the Claude Docs connector is available; `markdown` → the doc is the folder named by `Product doc:`. Snapshot of Map and Tracker (`doc-sync` › Snapshot; Markdown doc: nothing to export), then `mirror.py`.
2. **What waits:** the mirror's `inbox` rows with `type: verify`, the oldest first, grouped by where they are checked (the same device, the same build). With `--list`: one line per row (`IN-NNN · <change-id> · <what to check>`) and stop. Nothing waiting → say so and stop.
3. **Put it in the user's hands.** With `ship.device` in the `ship:` block (a command that installs or opens the current build where the user verifies: a phone, a simulator they watch, a local URL), run it once for the whole batch, in a check slot when `ship.heavy` matches it (`"<plugin root>/scripts/ship-lock.sh" run --shared -- bash -c '<ship.device>'`), on `ship.base` with a clean checkout. A failure → show its last 20 lines and stop; nothing is marked. Without the key, say in one line how the project is run by hand (from `CLAUDE.md`) and go on to the questions. `--install` ends here.
4. **Ask**, up to four rows per `AskUserQuestion`, each with what to do and what should be seen, in the words of the row (from the change's Verification section of `design.md` and **Done when:**): **OK** / **Bug** (the user says what they saw, a screenshot welcome) / **Later** / **No need to verify**. A V4 row (time, real data) whose date has not come is only listed with its date.
5. **Record each answer** (`doc-ops.py cell map IN-NNN state=<done>`, tab and column by key, the value from `vocab.values.inbox_state.done`; Item ending ` → <one line of the result>`; Claude Docs: send the `update` it prints and write the Item ending with a `find` insert; Markdown doc: doc-ops writes the file, the Item ending is an edit of the Map file):
   - OK, No need → `done`;
   - Later → unchanged;
   - Bug → the row stays open with the finding appended, and the fix starts from the user's words: a small defect is `/fix` (say so and continue there when the user agrees), a wrong behaviour or a missing state is a new `change` row naming the change it corrects. Never reopen an archived change.

   Markdown doc: commit the doc folder's changes on `ship.base` in one commit (`doc: verified IN-NNN, …`) before `/fix` starts or the lane ends; never push.
6. **Report:** one line per row answered, what failed and where it went (`/fix` or `IN-NNN`), what still waits, and the router's next line.
