# change-check.py

> The self-check of one change: what must hold before code is written and, with `--final`, before the change may be archived (tasks, open checks, evidence, review).

| | |
|---|---|
| Kind | Python, standard library |
| Called by | [`ship-change`](../skills/ship-change.md) (after the proposal, and with `--final` before archive), the [`ship`](../skills/ship.md) integrator (`--final` in the worker's worktree), the [`ship-worker`](../agents/ship-worker.md) agent (self-check, then final self-check, with `--pack`), the [`ship-reviewer`](../agents/ship-reviewer.md) agent (to learn why it was called) |
| Reads | `openspec/changes/<change-id>/` (`proposal.md`, `tasks.md`, `design.md`, `specs/`, `.openspec.yaml`), `openspec/config.yaml`, the pack (`brief.md`, `report.json`, `review.json`), `git diff` against the base, the `openspec` CLI |
| Writes | Nothing; with `--notes` the `## Review notes` section of the change's `design.md` |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`ChangeCheck`) |
| Source | [`scripts/change-check.py`](../../scripts/change-check.py) |

## Usage

```sh
python3 -I scripts/change-check.py <change-id> [--repo DIR] [--pack DIR] [--base BRANCH] [--final] [--visible | --not-visible] [--no-validate]
python3 -I scripts/change-check.py <change-id> --notes [--repo DIR] [--pack DIR]
```

Run it in the checkout that holds the change: the main checkout for an inline `/ship-change`, the worktree for a worker or the integrator.

| Option | Meaning |
|---|---|
| `<change-id>` | The change folder under `openspec/changes/`. |
| `--repo DIR` | The checkout. Default: the current directory (not `$CLAUDE_PROJECT_DIR`). |
| `--pack DIR` | The context pack. Default: `.claude/ship/<change-id>` in the main checkout, found through the git common dir, so it works from a worktree. |
| `--base BRANCH` | The branch to diff against. Default: `ship.base`, else `main`. |
| `--final` | Also the checks before archive. |
| `--visible` | Treat the change as visible even when nothing says so. |
| `--not-visible` | Treat it as not visible, whatever the signals. |
| `--no-validate` | Skip `openspec validate`. |
| `--notes` | Checks nothing. Writes the `note` findings of the pack's `review.json` into `design.md` › `## Review notes` (replaced on a second run), so they are archived with the change. A note you have to act on starts `- user · `; one without the reviewer's `user` flag counts as yours. |

The environment variable `GROOVIO_OPENSPEC` names the `openspec` executable when it is not on `PATH`.

## What it checks

**Always:**

- `openspec validate <change-id> --strict` passes.
- `proposal.md`, `tasks.md` and `design.md` exist, and so does a spec delta (none only with `skip_specs: true` in `.openspec.yaml`).
- `design.md` has `## Agent decisions` (in the project's language or English) and `## Measured values` (this title is matched in English only).
- Every requirement of the Tracker row, as the pack's `## Tracker` section shows it, is named in `design.md` or `proposal.md`. Without a pack this is only a warning.
- When the brief has "Done when", the delta has at least one `#### Scenario:`.

**With `--final`:**

- Every task in `tasks.md` is ticked. A `## Gate` section in `design.md` says it is resolved.
- No line of `design.md` or `tasks.md` says something was "not run" (the project's words, `terms.not_run`). This is red for a visible change and a warning otherwise. `## Review notes` is not searched.
- A visible change has evidence: `## Evidence` in `design.md` names screenshots that exist, each with at least 15 characters about what it shows. Entries in the pack's `report.json` `evidence` list count as well.
- A change that needs a review has `<pack>/review.json` with `verdict: pass`. When the code changed after the review's `head` commit, the review is required again.

## When a change is visible, when it needs a review

A change is **visible** when its Tracker row names boards (the pack's `## Design` section has rows), `design.md` has `## No board`, or it changes files matching `ship.ui.paths`.

A change needs a **review** when it is visible, or when it is safety-sensitive:

- tests deleted, or a test file that lost more lines than it gained (at least 5);
- check scripts or CI touched (`Makefile`, `check`, `justfile`, `scripts/ci*`, `scripts/check*`, `scripts/test*`, `.github/workflows/`, `fastlane/`);
- files matching `ship.review.paths`, or file names with auth, secret, token, keychain, entitlement, privacy, permission, purchase, payment, paywall, licence/license (test files excepted).

See [Gates and review](../gates-and-review.md).

## Output

One line per finding (`ok:`, `red:`, `warning:`), then the review line and the verdict:

```text
ok: openspec validate --strict
ok: the requirements of the brief are in the design: R-002
ok: tasks 6/6
ok: evidence: 2 shots with a description
review: done — visible: the Tracker row names boards
verdict: pass
```

The `review:` line is `required`, `optional` or `done`, followed by why.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | `verdict: pass`. |
| 1 | `verdict: red`: at least one `red:` line. |
| 2 | The change folder is missing. |

## Related

- [`pack.py`](pack.md) writes the `brief.md` this script reads.
- The [`ship-reviewer`](../agents/ship-reviewer.md) agent writes `review.json`.
- [Gates and review](../gates-and-review.md).
