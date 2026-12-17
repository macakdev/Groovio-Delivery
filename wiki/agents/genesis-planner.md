# genesis-planner

> Slices the first phase of a new product, as its product doc defines it, into OpenSpec-sized changes with complete briefs, sizes, dependencies and boards, so a wave of workers can build them side by side. Writes `plan.json`, which `genesis.py` checks against the doc and renders into the Tracker and Briefs.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 9, after the doc is written, the architecture gate passed and the skeleton's check is green. When [`genesis.py`](../scripts/genesis.md) `check-plan` fails, the lane sends the `error:` lines back to the same planner (`SendMessage`), at most three rounds. |
| Model | The agent file has no `model:` line. |
| Tools | `Read`, `Grep`, `Glob`, `Bash`, `Write` |
| Gets | `doc` (`doc.json` from [`genesis.py read-doc`](../scripts/genesis.md): Requirements, Decisions and Screens as the doc holds them, and the paths of the Product, Architecture, Design and Roadmap tabs; in a dry run the `definition.json`), `repo` (with its skeleton; read only), `out` (where to write `plan.json`), `lang`, `plugin` (the plugin root, for `genesis.py`) |
| Writes | Only `plan.json` at `out`, in the genesis run folder inside the git directory |
| Source | [`agents/genesis-planner.md`](../../agents/genesis-planner.md) |

## Why a separate agent

Each planned change is later built by a fresh [`ship-worker`](ship-worker.md) from its brief alone, side by side with others, and checked by one command. A vague brief costs a stopped worker, a change too big costs a context that runs out, and two changes editing the same files cost a conflict. The planner does only this slicing, from the doc, without the draft, the researchers' files or the lane's conversation. The doc is settled: it copies requirements, criteria, decisions and boards exactly, and reports what it finds wrong in them in `doc_issues` instead of changing them.

## Rules for the changes

- **One capability, one change:** a vertical slice a user can see or a test can prove, never "the data layer" then "the UI". The first change builds on the skeleton the repo already has. A spike from the architecture comes before what depends on it, with an id `spike-…` and the tag `spike`.
- **Size:** S ≤ 2 days, M ≤ 1 week of AI-first work; L only when it cannot be split, with the reason in `size_why`. The tag is set only for `spike`, `protocol`, `format`, `journal` or `performance`, because it decides the model ([Cost](../cost.md)); never for "big".
- **Criteria:** every P0 criterion belongs to exactly one change (it may name several only when each delivers a part); each change delivers 2–5 criteria, one scenario each.
- **Decisions:** a change stands only on `accepted` decisions, or on a `proposed` one that a `spike-…` change of the plan decides, and then depends on that spike. Never on a `rejected` one.
- **Dependencies** only where a change truly needs another's code, as few as possible so the wave can run wide. Two changes that would edit the same files either depend on each other or are merged.
- **Briefs complete:** `scope` (in the user's terms), `out_of_scope` (what a builder would otherwise drift into), `done_when` (one checkable sentence), `verification` (V1–V4; V3 and V4 say what and where), `ad` (the decisions it stands on).
- **Boards:** the `Screen.State` titles a visible change implements, or `[]`. A board whose note in Design › Screens says it comes first stays named, so the router waits for it.
- **Ids:** change-ids are lowercase slugs (`add-notes-list`), requirement ids `R-001`…, decision ids `AD-01`…, exactly as the doc numbers them.

Every requirement, decision and screen of the doc goes into the plan: P1 and P2 requirements too, with no change when phase 1 does not deliver them.

Before it finishes it runs the plan check itself and fixes every `error:`:

```sh
python3 -I scripts/genesis.py check-plan <out> --repo <repo>     # dry run: --definition <doc>
```

## Output

`plan.json`; keys in English, values in the project's language:

```json
{"requirements": [{"id": "R-001", "title": "…", "priority": "P0", "sentence": "…", "board": "List.Main",
                   "criteria": [{"text": "…", "changes": ["add-notes-list"]}]}],
 "decisions":    [{"id": "AD-01", "title": "…", "decision": "…", "state": "accepted", "why": "…", "against_spec": "–"}],
 "screens":      [{"board": "List.Main", "r": ["R-001"], "route": "/", "note": ""}],
 "changes":      [{"id": "add-notes-list", "capability": "notes-list", "r": ["R-001"], "depends_on": [],
                   "size": "M", "tag": "", "size_why": "one screen and the store", "boards": ["List.Main"],
                   "brief": {"scope": "…", "out_of_scope": "…", "done_when": "…", "verification": "V2: …",
                             "ad": ["AD-01"]}}],
 "doc_issues":   [{"id": "R-003", "problem": "…", "proposal": "…"}]}
```

Its final message is three lines: the number of changes, the longest dependency chain, and the change it is least sure about and why (and the number of `doc_issues`, when there are any).

What happens next: the lane settles `doc_issues` in one edit of the doc, forecasts the plan ([`forecast.py`](../scripts/forecast.md) `estimate --plan`) and renders it into the Tracker and Briefs, and Requirements and Decisions again with their change-ids ([`genesis.py`](../scripts/genesis.md) `render`).

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it.
- [`genesis.py`](../scripts/genesis.md): `read-doc`, `check-plan` and `render`.
- [`genesis-architect`](genesis-architect.md), [`genesis-design`](genesis-design.md): the research behind the doc it plans from.
- [Product doc](../product-doc.md): the brief and the Tracker it fills.
