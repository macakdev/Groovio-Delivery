---
name: release
description: Release lane for a project-docs product — release notes from the changes and fixes since the last build tag, the project's ship.release command (deploy), and one Journal › Releases row. The user asking for it authorizes that one release.
when_to_use: Only when the user explicitly asks to publish — "you can deploy", "deploy", "ship a new beta", "release a build", "deploy the site only" (site only); in Slovak „môžeš deploy“, „nasaď“, „pusti novú betu“, „vydaj build“, „deploy len stránky“. Never on your own initiative, never offered after a fix or a ship; publishing is a gate unless the user asks.
argument-hint: "[--site-only] [--notes-only] [<note for the Journal row>]"
---

# Release

For "you can deploy" („môžeš deploy“). Arguments: `$ARGUMENTS` (empty when started from the user's words: "site only" („len stránku“) = `--site-only`, anything said about the release = the note). The user asking for it authorizes this one release — the publishing part of the gate that otherwise covers it (the project's "outside the repo" gate) — and nothing beyond it: no new signing setup, no pushing of git branches, no other environment.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc in it.

Everything project-specific comes from `ship.release` in `openspec/config.yaml`:

```yaml
ship:
  release:
    run: make deploy                 # required: builds and publishes; may tag the build itself
    site: make deploy-site           # optional: publishes without a new build (--site-only)
    notes: release-notes.html        # optional: file the run reads the what's-new text from
    notes_format: html               # html | markdown | text (default text)
    tag: build-*                     # required: the tags that mark previous releases
```

Missing `ship.release` → say so, print the block above as the template, and stop.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"`. `outdated` not empty → stop before anything else, show the lines and ask as the `upgrade` skill › "When a lane finds the project outdated" says; `stops` → say them and stop; `ship.release` missing → the stop above, also when the project has a deploy script you could find: a release this lane cannot record is not run from here. `backend` says where the doc lives (step 6). Then **Git:** main checkout on `ship.base`, clean working tree, no change in progress on this checkout (`openspec/changes/` has no folder of an unmerged change of this session). Otherwise stop and say what is open.
2. **What is in it:** `last` = the newest tag matching `ship.release.tag` (`git tag -l '<pattern>' --sort=-v:refname | head -1`; none → the first commit). From `git log last..HEAD`:
   - **Changes:** change-ids archived in that range (`<change-id>: archive` commits);
   - **Fixes:** commits whose body has the line `Delivery: fix` (`git log --grep='^Delivery: fix' --format='%h %s' last..HEAD`), their subject;
   - everything else (`chore:`, `doc:`, doc-push, release notes) is left out.
   Nothing in either list and no `--site-only` → say "Nothing new since <last>" and stop.
3. **Release notes** (skip with `--site-only`): rewrite `ship.release.notes` for users, in English, in the format named: a short title, then at most six bullets — new things first (one per change, from its proposal's Why), then "Fixes and polish" as one bullet or a short list. No change-ids, no internal names. Commit `chore: release notes for <short summary>`.
4. **Run** `ship.release.run` (or `ship.release.site` with `--site-only`; `--notes-only` stops after step 3). It may take minutes: run it in the background and wait for it to finish; never poll in a tight loop. A failure → show the last 20 lines and stop; nothing is written to the doc.
5. **Build id:** the tag the run created (`git tag --points-at HEAD` matching the pattern), else the build number the run printed, else the short HEAD hash.
6. **Journal › Releases** (one row, newest first): `Build | Date | Changes | Fixes | Note` = build id, today, the change-ids, the fix subjects (shortened, separated by `;`), the note from `$ARGUMENTS` or `–`. Create the table at the top of Journal when it is missing. Claude Docs: through the connector (`references/docs-ops.md` of `doc-sync`). Markdown doc: insert the row (or the table) at the top of the Releases section of the Journal file with an edit, then commit it on `ship.base` (`doc: release <build id>`); never push. `--site-only` writes no row.
7. **Report** two lines: what was published (build, URL if the run printed one) and what it contained (n changes, m fixes). When `verify` rows wait for changes in this build, add one line: how many, and `/verify`.
