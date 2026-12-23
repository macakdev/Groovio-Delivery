# ship-reviewer

> Reviews one built change with fresh eyes before archive: the brief, the diff and the evidence, never the builder's reasoning. Writes `review.json` with a verdict. Read-only for everything else.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`ship-change`](../skills/ship-change.md) (its Review step) and the integrator of [`ship-wave`](../skills/ship-wave.md) and `/ship-change all` (the [`ship`](../skills/ship.md) skill), when `change-check.py` says `review: required`. Always with the description `review <change-id>`: that is how [`usage.py`](../scripts/usage.md) counts its cost for the change. |
| Model | `ship.models.review` when set, else opus in a wave with `ship.models.integrator`, else the session's model. The agent file has no `model:` line. |
| Tools | The agent file has no `tools:` line. |
| Gets | `change`, `checkout` (the worktree or the main checkout), `pack`, `base`, `plugin`, `lang` |
| Writes | Only `<pack>/review.json` |
| Source | [`agents/ship-reviewer.md`](../../agents/ship-reviewer.md) |

## Why a separate agent

The builder's context is anchored on its own decisions. A reviewer that never saw them looks at what you will see. It reads the brief, the diff and the screenshots, and only then the builder's `## Agent decisions`.

A change needs a review when it is visible (it names boards, touches `ship.ui.paths`, or says it has no board) or safety-sensitive (tests removed or shrunk, check scripts touched, sensitive files or `ship.review.paths` touched). [`change-check.py`](../scripts/change-check.md) decides, and `--final` refuses the archive until `review.json` says `pass`. See [Gates and review](../gates-and-review.md).

## What it does

1. **Why it was called.** Runs `change-check.py` without `--final`; its `review:` line says visible, safety-sensitive, or both.
2. **Result against the brief.** For each acceptance criterion and "Done when": where in the diff is it delivered, and which test or scenario exercises it.
3. **What you will see**, for a visible change. Opens every image under `## Evidence` and the board files, and looks for what a person notices in the first five seconds: a missing state, broken layout, a platform convention replaced by something home-made, evidence that does not show the change.
4. **Decisions made on the way.** Now it reads `## Agent decisions` and `## Gate`. A decision that narrows specified behaviour, contradicts a cited decision or departs from the platform default belongs to you.
5. **Safety**, always: tests deleted, skipped or loosened; check scripts, CI or lint rules changed; destructive flags, confirmations, permissions, secret filters or entitlements touched.
6. **Left open:** "not run" lines, TODOs in changed code, a ticked task whose work is not in the diff.

At most five findings, the worst first. No style, naming or architecture taste. Before writing a blocker it reopens the exact lines and tries to prove it wrong, because a false blocker costs a whole fix round. A blocker names a `file:line` or an image path and the brief line it breaks.

Every note says whether you have something to do about it (`user`): `true` for behaviour or a look that differs from the brief or the board, words of a requirement that no longer fit, or a decision that is yours; `false` for code, tests, timing and measurements. Only the first kind reaches your Inbox.

After a fix it looks only at what changed since the `head` it reviewed, checks each blocker again and rewrites `review.json`.

Its calls are part of the change's actual cost in the `## Cost` section, and `forecast.py actual` lists its verdict and findings among the facts behind a difference from the forecast ([Cost](../cost.md)).

```sh
python3 -I scripts/change-check.py <change-id> --repo <checkout>
```

## Boundaries

- Read-only. It never edits code, tests, artifacts, `CLAUDE.md`, the doc or the canvas, never commits, never runs a build or a full suite (the builder's logs are in `<pack>/logs/`).
- No doc and no connector. The pack is what the change was built against. A Markdown doc in the checkout is not read.
- When the checkout is a worker's worktree, a diff that touches the doc folder or `CLAUDE.md` is a blocker: only the integrator writes them.
- Git always as `git -C <checkout> …`. The diff is read by file, not whole.

These rules are in the agent's prompt. [`worktree-gate.py`](../scripts/worktree-gate.md) acts only on `ship-worker`, so it does not enforce them for the reviewer.

## Output

`<pack>/review.json`:

```json
{
  "change": "add-export",
  "verdict": "fix",
  "head": "<the commit it reviewed>",
  "looked": ["out/ui/export.png", "boards/ExportDialog.dc.html"],
  "findings": [
    {"severity": "blocker", "where": "Sources/UI/ExportView.swift:42",
     "what": "the empty state from the board is missing: with no pages the dialog shows a blank sheet",
     "fix": "show the board's empty state"}
  ]
}
```

| Verdict | Meaning | Then |
|---|---|---|
| `pass` | No blocker | The change may be archived. Its notes go into `design.md` › `## Review notes` (`change-check.py --notes`) and are archived with it; those with `"user": true` also into the change's `review` row. |
| `fix` | Blockers the builder can resolve | The builder fixes them and sends the fix back for another look. |
| `ask` | At least one blocker only you can decide | A gate for this change, with the reviewer's question. |

Its final message is three lines in the project's language: the verdict, the number of blockers and notes, and the one finding you must know about.

## Related

- [Gates and review](../gates-and-review.md): visible and safety-sensitive changes, "seen before archived".
- [`ship-worker`](ship-worker.md): the builder it reviews.
- [`ship-change`](../skills/ship-change.md), [`ship`](../skills/ship.md): who spawns it and what happens with its verdict.
- [`change-check.py`](../scripts/change-check.md).
