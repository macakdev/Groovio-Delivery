# upgrade

> Brings a project in step with a newer plugin version: updates the installed plugin, adds the `ship:` keys and `.gitignore` lines the new version needs, records `ship.lang` and `ship.plugin`, and offers allow rules for waves. Never writes to the product doc.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:upgrade [--dry-run] [--all]`, or ask "update the project", "upgrade the plugin", "is the project up to date?", "which projects are outdated?". Also "Update now" when a lane finds the project outdated. |
| Starts on its own | Yes, from those phrases. |
| Reads | [`project-check.py`](../scripts/project-check.md) output, `openspec/config.yaml`, the project's Makefile, `package.json`, scripts and `CLAUDE.md`, the plugin's README and changelog |
| Writes | The `ship:` block of `openspec/config.yaml`, `.gitignore`, one local commit on the base branch. With your yes: allow rules in `.claude/settings.local.json`, removal of a competing skill. Never the product doc, on either backend. Never pushes. |
| Source | [`skills/upgrade/SKILL.md`](../../skills/upgrade/SKILL.md) |

## When to use it

- SessionStart or a lane's preflight said the project is `outdated`.
- You updated the plugin and want the project to follow.
- You want to know which of your projects are behind (`--all`).

Not for changing the plugin itself. Not for migrating an old doc schema: a `blocking:` line is fixed by [`doc-migrate`](doc-migrate.md), which only you start.

## What happens

1. [`project-check.py`](../scripts/project-check.md) runs. No output means the project is up to date, and the lane stops.
2. **Plugin first.** If a newer plugin is available (a `notice:` line), the lane runs the two `claude plugin` commands the check names, then stops. The running session still has the old skills. Close it, open a new one and say "update the project" again.
3. **Project state.** The main checkout must be on `ship.base`, clean, with no open change in `openspec/changes/`. The lane lists what the versions since `ship.plugin` changed for this project before it changes anything.
4. **Config.** It adds only keys for commands the project really has, and shows each proposed line with the command it came from. It never changes an existing key except `plugin`. The optional keys of 1.3 (`models.review`, `models.integrator`, `fresh_session`) are named in one line and added only when you pick one. `ship.lang` follows the language the doc is already written in ([`language.py`](../scripts/language.md) `guess`). A new `ship.heavy` regex is tested against the real commands with [`heavy-gate.py`](../scripts/heavy-gate.md). `ship.plugin` is written last.
5. **`.gitignore`**: only the missing lines the check named.
6. It shows the diff and commits on the base branch: `chore: groovio-delivery <version>`.
7. **Waves.** [`wave-preflight.sh`](../scripts/wave-preflight.md) lists missing allow rules. You are asked once whether to write them.
8. **Competing skills.** A project skill with a plugin skill's name is shown, and you are asked whether to delete it or rename it.
9. **Cost columns** (1.1). When the Tracker has no `Model`, `Forecast` and `Actual` columns, you are told once that [`/groovio-delivery:readiness`](readiness.md) adds them (with [`doc-ops.py`](../scripts/doc-ops.md) `column`) and fills the Size lines and forecasts of the planned changes. This lane writes nothing to the doc. Without the columns everything works; the forecast and the actual cost are then only in the reports and in each archived change's `## Cost`.
10. **Doc.** A doc on an old schema is never fixed here. You are told to run `/groovio-delivery:doc-migrate --dry-run` in a fresh session. Until then the lanes that write the doc stop; `route`, `doc-pull` and the quiet `doc-push` go on without the Inbox's `Kind` column.
11. The check runs again, and you get the report.

```sh
python3 -I scripts/project-check.py
python3 -I scripts/project-check.py --all
```

## Arguments

| Argument | Meaning |
|---|---|
| `--dry-run` | Steps 1–3 only: print what would change, write nothing. |
| `--all` | Print one line per outdated thing per project (`up to date` for the rest), then stop. Each project is upgraded in its own session. |

## What you get

```
## Upgrade: <project> → <version>
**Plugin:** <old> → <new> | already current
**Config:** <keys added> · **.gitignore:** <lines> · **Commit:** <short sha>
**Waves:** allow rules <written | already there | declined> · **Skills:** <removed / kept / none>
**Still open:** <doc-migrate, a locale for /init, or "nothing">
**Next:** close the other sessions of this project and open a new one.
```

## When a lane finds the project outdated

Every lane that writes (ship-change, ship-wave and ship-change all, fix, design, decide, verify, release, business-analyst, readiness, doc-push) runs [`preflight.py`](../scripts/preflight.md) first. If it prints `outdated` lines, the lane stops and asks once:

| Option | When offered | What happens |
|---|---|---|
| Update now | an `outdated:` line | This lane. Then start the original lane again (in a new session after a plugin update). |
| Migrate the doc | a `blocking:` line | You are told to type `/groovio-delivery:doc-migrate --dry-run`. The lane stops. |
| Go on this time without updating | not for a `blocking:` line in a lane that writes the doc | The lane goes on and says in its report that the project is outdated. |
| Cancel | always | Nothing. |

`doc-push` asks nothing: it puts the lines into its report. `route`, `doc-pull` and `delivery-retro` print the lines first and go on. `notice:` lines (a newer version, a config that misses nothing) stop no lane. `hint:` lines from `preflight.py` never stop a lane; step 4 of this lane is where they get fixed.

## Related

- [Configuration](../configuration.md): every `ship:` key.
- [`project-check.py`](../scripts/project-check.md): what "outdated" and "blocking" mean.
- [Languages](../languages.md): how `ship.lang` is chosen.
- [`doc-migrate`](doc-migrate.md): the one fix this lane leaves to you.
