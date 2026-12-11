# pack.py

> Builds the context pack of one change: the Tracker row, the brief, the criteria, the decisions, the boards, the gates and the `ship:` block in one file, so the builder and the reviewer never read the doc.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | [`ship-change`](../skills/ship-change.md) (preflight step 5), the [`ship`](../skills/ship.md) integrator (one pack per change of a wave, before the claim), [`design`](../skills/design.md) (with `--stdout`, for a change's context), [`readiness`](../skills/readiness.md) (`--out <run>/packs/<id>` for its auditors) and [`readiness.py`](readiness.md) (reads the brief through it). The [`ship-worker`](../agents/ship-worker.md) and [`ship-reviewer`](../agents/ship-reviewer.md) agents read the pack it wrote. |
| Reads | The snapshot (Claude Doc) or the doc's files (Markdown doc): Tracker, Briefs, Requirements, Decisions, Design, Protocol; `openspec/config.yaml`; the project's `CLAUDE.md` (for a Design canvas) |
| Writes | `<out>/brief.md`, by default `.claude/ship/<change-id>/brief.md` (ignored by git). Nothing with `--stdout`. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`MirrorAndPack`, `MarkdownEnglish`) |
| Source | [`scripts/pack.py`](../../scripts/pack.py) |

## Usage

```sh
python3 -I scripts/pack.py <change-id> [--repo DIR] [--out DIR] [--stdout]
```

| Option | Meaning |
|---|---|
| `<change-id>` | The change, as in the Tracker's Change-id column. |
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |
| `--out DIR` | Write `brief.md` into this folder. Default: `<repo top>/.claude/ship/<change-id>`. |
| `--stdout` | Print the pack instead of writing it. The `warning:` lines follow it on stdout. |

## What goes into the pack

The sections of `brief.md`, in order. Headings name the tabs in the project's language.

| Section | Content |
|---|---|
| `## Tracker` | The change's Tracker row as a one-row table. |
| `## Brief (Delivery › Briefs)` | The section of Briefs whose heading holds the change-id. Without one: `MISSING.` |
| `## Acceptance criteria (Requirements)` | Whole sections of every `R-NNN` the row or the brief names, plus single `- [ ]` criteria of other requirements that end with this change-id. |
| `## Decisions (Architecture › Decisions)` | The register rows and the sections of every `AD-NN` the brief, the criteria or the row cite. |
| `## Design` | The Screens rows of the change's boards, the boards not drawn yet, where the board files are, and the section titles of the Design tab (the contract). |
| `## Gates (Delivery › Protocol)` | The Protocol tab without its title. Over 8000 characters, only the sections about gates and verifications. |
| `## ship:` | The raw `ship:` block. |
| `## Source` | Tab names and revisions the pack was built from. |

## What it warns about

One `warning:` line for each thing a builder would trip over:

- no brief (building without one is a scope gate, not a guess);
- the brief has no "Done when", or does not say how the result is verified ("Verification:" V1 to V4);
- no acceptance criterion names the change or its requirements;
- a cited decision is only `proposed`, or is not in the register;
- a board is not drawn on the canvas page;
- Protocol (the gates) is not in the snapshot.

The [`ship`](../skills/ship.md) integrator acts on these before it claims a wave.

## Output

```text
pack: <repo>/.claude/ship/add-export/brief.md (2140 B)
warning: AD-02 is only proposed, and the brief stands on it
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Written (or printed). Warnings do not change the code. |
| 2 | The change is not in the Tracker of the snapshot, or the snapshot has no Tracker. |

## Related

- [`mirror.py`](mirror.md): `pack.py` uses its `build()` to find the change and its boards.
- [`change-check.py`](change-check.md) reads `brief.md` to check the requirement mapping.
- [Gates and review](../gates-and-review.md).
- [Files the plugin keeps](../files.md).
