# genesis.py

> The deterministic half of [`genesis`](../skills/genesis.md): renders the definition and the plan as doc tabs in the project's language, reads them back, gates the architecture decisions, and checks the planner's `plan.json` against the doc.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`genesis`](../skills/genesis.md) lane (`render` in steps 6 and 11, `gate` in step 7, `read-doc` in step 9, `check-plan` in step 10), and the [`genesis-planner`](../agents/genesis-planner.md) agent (`check-plan` before it finishes) |
| Reads | `definition.json` or `plan.json`; the doc's Requirements, Decisions, Design and Map (`read-doc`, `gate`, `check-plan`; a Claude Doc from its snapshot); the project's language (`ship.lang`, locale); `openspec/changes/archive/` (dependencies on archived changes) |
| Writes | `render --write` (Markdown doc only): the tab's file; `read-doc --out`: that file. Otherwise nothing. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Genesis`) |
| Source | [`scripts/genesis.py`](../../scripts/genesis.py) |

## Usage

```sh
python3 -I scripts/genesis.py render <definition.json | plan.json> --tab requirements|decisions|screens|tracker|briefs [--forecast FILE] [--write] [--repo DIR]
python3 -I scripts/genesis.py read-doc [--out FILE] [--repo DIR]
python3 -I scripts/genesis.py gate <definition.json> [--dry-run] [--json] [--repo DIR]
python3 -I scripts/genesis.py check-plan <plan.json> [--definition FILE] [--repo DIR] [--json]
```

## definition.json

What the main thread writes after the checkpoint (step 6): `plan.json` without `changes`, the criteria as plain text, and every decision with `blocks`, the list of what it holds back:

```json
{"decisions": [{"id": "AD-01", "title": "Local store", "decision": "SQLite on the device", "state": "accepted",
                "why": "Offline first.", "against_spec": "–", "blocks": ["data"]},
               {"id": "AD-02", "title": "Conflicts", "decision": "…", "state": "proposed", "why": "…",
                "blocks": ["R-002", "spike-sync-merge"]}]}
```

`stack`, `skeleton`, `data` and `testing` are structural: they decide how the phase is cut into changes. Otherwise a requirement id, the `spike-…` change that will decide it, or `[]`.

## plan.json

```json
{"requirements": [{"id": "R-001", "title": "Notes list", "priority": "P0", "sentence": "…", "board": "List.Main",
                   "criteria": ["The list shows every note", {"text": "…", "changes": ["add-list"]}]}],
 "decisions":    [{"id": "AD-01", "title": "…", "decision": "…", "state": "accepted", "why": "…", "against_spec": "–"}],
 "screens":      [{"board": "List.Main", "r": ["R-001"], "route": "/", "note": ""}],
 "changes":      [{"id": "add-list", "capability": "list", "r": ["R-001"], "depends_on": [], "size": "M", "tag": "",
                   "size_why": "…", "boards": ["List.Main"],
                   "brief": {"scope": "…", "out_of_scope": "…", "done_when": "…", "verification": "V2", "ad": ["AD-01"]}}]}
```

A criterion given as plain text belongs to every change that lists its requirement. `doc_issues` (`[{"id": "R-003", "problem": "…", "proposal": "…"}]`) is what the planner found wrong in the doc's requirements; it never changes them itself.

## read-doc

Requirements (ids, titles, priorities, boards, sentences, criteria), Decisions (ids, states, titles, decisions, why) and Design › Screens as the doc holds them, in the definition's shape, plus `files`: the tab files of Product, Requirements, Architecture, Decisions, Design and Roadmap. The planner reads this, never the draft. A Claude Doc is read from its snapshot, so the lane exports those tabs first.

## gate

The architecture gate before the skeleton and the plan. It reads Decisions and the Inbox from the doc (`--dry-run`: the decisions of the definition, no Inbox) and `blocks` from the definition, and prints one row per decision:

```
| AD | state | blocks | Inbox |
| --- | --- | --- | --- |
| AD-01 | accepted | data | – |
| AD-02 | proposed | R-002, spike-sync-merge | IN-001 |
verdict: pass (2 decisions)
```

**Errors:** a `proposed` decision that blocks `stack`, `skeleton`, `data` or `testing`; a `proposed` decision with no open Inbox `decision` row that names it (not in a dry run); a decision in the doc but not in the definition, or the other way round; a decision without a `blocks` list. `accepted`, `rejected` and `superseded` pass.

## check-plan

**Errors** (`verdict: fail`, exit 1):

- ids that are not of the form `R-NNN`, `AD-NN` or a slug, or that repeat;
- a requirement with fewer than 2 or more than 5 criteria, or a priority other than P0, P1 or P2;
- a P0 requirement that no change delivers;
- a criterion without a change;
- a change naming an unknown requirement, decision or board, or no requirement;
- a dependency neither in the plan nor archived, and dependency cycles;
- a size other than S, M or L, or a tag other than spike, protocol, format, journal or performance;
- a brief without scope, out of scope, done when or a verification with a level V1–V4;
- a change with no criteria;
- against the doc (`--definition FILE`: against that file, in a dry run): a requirement or decision in one and not the other, another priority, other criteria (compared as text, without the change-ids), another decision state, other boards;
- a change standing on a `rejected` or `superseded` decision, or on a `proposed` one without depending on a spike that decides it.

**Warnings:** a change with 1 or more than 5 criteria, every L, and every `doc_issues` entry (settled by one edit of the doc).

```
warning: add-sync is L: split it unless it cannot be
verdict: pass (2 changes, 2 requirements, 1 decisions)
```

## render

One tab's content after its header, under the labels of the project's language:

| `--tab` | Renders |
|---|---|
| `requirements` | The Overview table, then the P0/P1/P2 sections, each criterion ending in its change-ids (`–` from a definition) |
| `decisions` | The register and `## Rationale` |
| `screens` | The Screens table of Design, every board `not drawn` |
| `tracker` | Every column, the cost columns included; Wave = the dependency level; with `--forecast` (the JSON of `forecast.py estimate --plan … --json`) the Forecast cells |
| `briefs` | One brief per change, the Size line included |

`--write` (a Markdown doc only) replaces that part of the tab's file: the whole body after the header, or for `screens` only the Screens section of Design. With a Claude Doc, the lane sends the printed Markdown through the connector.

## Exit codes

0; 1 `check-plan` or `gate` failed; 2 a plan, tab, doc or file that cannot be read, or `--write` on a Claude Doc.
