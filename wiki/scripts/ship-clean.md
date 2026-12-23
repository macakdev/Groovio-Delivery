# ship-clean.sh

> Removes the context pack of an archived change, `.claude/ship/<id>/`, and nothing else.

| | |
|---|---|
| Kind | bash 3.2, needs `jq` and git |
| Called by | The [`ship`](../skills/ship.md) integrator (the last command of a change's clean-up) and [`doc-push`](../skills/doc-push.md) (after the reviewer's notes are in the doc); you, with `--all`, for packs left from before 1.3 |
| Reads | `.claude/ship/<id>/report.json`; `openspec/changes/` in the main checkout and its archive in the current commit; `.claude/worktrees/` |
| Writes | Removes `.claude/ship/<id>/` in the main checkout |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `ship-clean.sh`) |
| Source | [`scripts/ship-clean.sh`](../../scripts/ship-clean.sh) |

## Usage

```sh
scripts/ship-clean.sh <change-id> ...
scripts/ship-clean.sh --list
scripts/ship-clean.sh --all
```

| Form | Meaning |
|---|---|
| `<change-id> …` | The packs of these changes. |
| `--list` | What `--all` would remove, and why the others stay. Removes nothing. |
| `--all` | Every pack whose change is archived. |

The lanes run it as a command of its own, last. Until 1.2 the clean-up was an `rm -rf` in the same command as the doc stamp and the commit. Many permission setups refuse `rm -rf`, and then the whole command was refused with it.

## How it decides

A pack is removed only when all of this holds:

- the argument is a change-id (a slug, never a path), and the pack is a real folder, not a symbolic link;
- the change is archived in the commit the main checkout is on (`openspec/changes/archive/<date>-<id>`), so an archive that is not committed yet keeps its pack;
- the change is not open in `openspec/changes/`;
- its worktree `.claude/worktrees/<id>` is gone;
- its `report.json` does not say `running`.

## Output

```text
removed: .claude/ship/add-export
kept: add-sync — the change is still open
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Every named pack is removed. With `--all` and `--list` always, unless a removal failed. |
| 1 | A named pack was kept, or could not be removed. The line says why. |
| 2 | Not in a git repository. |
| 64 | Usage. |

## Related

- [`ship-reap.sh`](ship-reap.md): stops the processes a worker left, before its worktree is removed.
- [Files the plugin keeps](../files.md): what is in a pack.
