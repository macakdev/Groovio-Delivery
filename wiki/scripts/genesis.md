# genesis.py

> The deterministic half of [`genesis`](../skills/genesis.md): checks the planner's `plan.json` and renders it as doc tabs in the project's language.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`genesis`](../skills/genesis.md) lane, and the [`genesis-planner`](../agents/genesis-planner.md) agent (`check-plan` before it finishes) |
| Reads | `plan.json`; the project's language (`ship.lang`, locale); `openspec/changes/archive/` (dependencies on archived changes); with `--write` the doc's files |
| Writes | `render --write` (Markdown doc only): the tab's file. Otherwise nothing. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Genesis`) |
| Source | [`scripts/genesis.py`](../../scripts/genesis.py) |

## Usage

```sh
python3 -I scripts/genesis.py check-plan <plan.json> [--repo DIR] [--json]
python3 -I scripts/genesis.py render <plan.json> --tab requirements|decisions|screens|tracker|briefs [--forecast FILE] [--write] [--repo DIR]
```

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

A criterion given as plain text belongs to every change that lists its requirement.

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
- a change with no criteria.

**Warnings:** a change with 1 or more than 5 criteria, and every L.

```
warning: add-sync is L: split it unless it cannot be
verdict: pass (2 changes, 2 requirements, 1 decisions)
```

## render

One tab's content after its header, under the labels of the project's language:

| `--tab` | Renders |
|---|---|
| `requirements` | The Overview table, then the P0/P1/P2 sections, each criterion ending in its change-ids |
| `decisions` | The register and `## Rationale` |
| `screens` | The Screens table of Design, every board `not drawn` |
| `tracker` | Every column, the cost columns included; Wave = the dependency level; with `--forecast` (the JSON of `forecast.py estimate --plan … --json`) the Forecast cells |
| `briefs` | One brief per change, the Size line included |

`--write` (a Markdown doc only) replaces that part of the tab's file: the whole body after the header, or for `screens` only the Screens section of Design. With a Claude Doc, the lane sends the printed Markdown through the connector.

## Exit codes

0; 1 `check-plan` failed; 2 a plan, tab or file that cannot be read, or `--write` on a Claude Doc.
