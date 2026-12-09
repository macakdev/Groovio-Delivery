# release

> Publishes one release: release notes from the changes and fixes since the last build tag, your project's release command, and one Journal › Releases row.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:release [--site-only] [--notes-only] [<note>]`, or say "you can deploy", "deploy", "ship a new beta", "release a build", "deploy the site only" |
| Starts on its own | Only when you ask to publish. It is never started on the model's own initiative and never offered after a fix or a ship. |
| Reads | `ship.release`, git tags and the log since the last build tag, the proposals of the archived changes |
| Writes | The release notes file (one commit), whatever `ship.release.run` publishes, and one Journal › Releases row. Never pushes git branches. |
| Source | [`skills/release/SKILL.md`](../../skills/release/SKILL.md) |

## When to use it

- You want a new build or beta out, with what is new in it.
- You want only the site published again, without a new build: `--site-only`.
- You want the release notes written but nothing published yet: `--notes-only`.

Asking for it authorizes this one release and nothing beyond it: no new signing setup, no pushing of git branches, no other environment. Publishing is otherwise a gate (the project's "outside the repo" gate).

Not for checking shipped work on a device: use [`verify`](verify.md).

## Configuration

Everything project-specific comes from `ship.release` in `openspec/config.yaml` (see [Configuration](../configuration.md)):

```yaml
ship:
  release:
    run: make deploy                 # required: builds and publishes; may tag the build itself
    site: make deploy-site           # optional: publishes without a new build (--site-only)
    notes: release-notes.html        # optional: file the run reads the what's-new text from
    notes_format: html               # html | markdown | text (default text)
    tag: build-*                     # required: the tags that mark previous releases
```

Without `ship.release` the lane prints this block as a template and stops, even when it could find a deploy script of yours: a release it cannot record is not run from here.

## What happens

1. **Preflight.** [`preflight.py`](../scripts/preflight.md) checks the project; an outdated project stops first. The main checkout must be on `ship.base`, clean, with no change in progress.
2. **What is in it.** The newest tag matching `ship.release.tag` marks the last release. From there to `HEAD`: the changes archived (`<change-id>: archive` commits) and the fixes (commits with `Delivery: fix`). Everything else is left out. Nothing new: it says so and stops.
3. **Release notes** (not with `--site-only`). `ship.release.notes` is rewritten for users, in English: a short title, at most six bullets, new things first, then fixes and polish. No change-ids, no internal names. Committed as `chore: release notes for …`. `--notes-only` stops here.
4. **Run** `ship.release.run` (or `ship.release.site`) in the background. A failure shows its last 20 lines and stops; nothing is written to the doc.
5. **Build id.** The tag the run created, else the build number it printed, else the short `HEAD` hash.
6. **Journal › Releases.** One row, newest first: build, date, changes, fixes, your note. The table is created when missing. With a Markdown doc the row is committed on the base as `doc: release <build id>`. `--site-only` writes no row.
7. **Report** in two lines: what was published and what it contained. When `verify` rows wait for changes in this build, one more line points to [`verify`](verify.md).

## Arguments

| Argument | Meaning |
|---|---|
| `--site-only` | Runs `ship.release.site` instead of a new build. No release notes, no Journal row. |
| `--notes-only` | Writes and commits the release notes, then stops. |
| `<note>` | Goes into the Note column of the Journal row. |

## Related

- [`fix`](fix.md): how fixes are marked so a release finds them.
- [`ship-change`](ship-change.md): how a change is archived so a release finds it.
- [Product doc](../product-doc.md): Journal › Releases.
- [Configuration](../configuration.md): the `ship.release` keys.
