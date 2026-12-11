# genesis-planner

> Slices the accepted definition of a new product's first phase into OpenSpec-sized changes with complete briefs, sizes, dependencies and boards, so a wave of workers can build them side by side. Writes `plan.json`, which `genesis.py` checks and renders into the doc.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 9, after the skeleton and its check are in place. When [`genesis.py`](../scripts/genesis.md) `check-plan` fails, the lane sends the `error:` lines back to the same planner (`SendMessage`), at most three rounds. |
| Model | The agent file has no `model:` line. |
| Tools | `Read`, `Grep`, `Glob`, `Bash`, `Write` |
| Gets | `draft` (`draft.md` as you accepted it at the checkpoint), `architecture` (`architecture.md`), `design` (`design.md`), `repo` (with its skeleton; read only), `out` (where to write `plan.json`), `lang`, `plugin` (the plugin root, for `genesis.py`) |
| Writes | Only `plan.json` at `out`, in the genesis run folder inside the git directory |
| Source | [`agents/genesis-planner.md`](../../agents/genesis-planner.md) |

## Why a separate agent

Each planned change is later built by a fresh [`ship-worker`](ship-worker.md) from its brief alone, side by side with others, and checked by one command. A vague brief costs a stopped worker, a change too big costs a context that runs out, and two changes editing the same files cost a conflict. The planner does only this slicing, from the accepted draft and the researchers' files, without the lane's conversation.

## Rules for the changes

- **One capability, one change:** a vertical slice a user can see or a test can prove, never "the data layer" then "the UI". The first change builds on the skeleton the repo already has. A spike from the architecture comes before what depends on it, with an id `spike-…` and the tag `spike`.
- **Size:** S ≤ 2 days, M ≤ 1 week of AI-first work; L only when it cannot be split, with the reason in `size_why`. The tag is set only for `spike`, `protocol`, `format`, `journal` or `performance`, because it decides the model ([Cost](../cost.md)); never for "big".
- **Criteria:** every P0 criterion belongs to exactly one change (it may name several only when each delivers a part); each change delivers 2–5 criteria, one scenario each.
- **Dependencies** only where a change truly needs another's code, as few as possible so the wave can run wide. Two changes that would edit the same files either depend on each other or are merged.
- **Briefs complete:** `scope` (in the user's terms), `out_of_scope` (what a builder would otherwise drift into), `done_when` (one checkable sentence), `verification` (V1–V4; V3 and V4 say what and where), `ad` (the decisions it stands on).
- **Boards:** the `Screen.State` titles a visible change implements, or `[]`. A board marked "board first" in `design.md` stays named, so the router waits for it.
- **Ids:** change-ids are lowercase slugs (`add-notes-list`), requirement ids `R-001`…, decision ids `AD-01`…, exactly as the draft numbers them.

Every requirement, decision and screen of the draft goes into the plan: P1 and P2 requirements too, with no change when phase 1 does not deliver them.

Before it finishes it runs the plan check itself and fixes every `error:`:

```sh
python3 -I scripts/genesis.py check-plan <out> --repo <repo>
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
                             "ad": ["AD-01"]}}]}
```

Its final message is three lines: the number of changes, the longest dependency chain, and the change it is least sure about and why.

What happens next: the lane forecasts the plan ([`forecast.py`](../scripts/forecast.md) `estimate --plan`) and renders it into Requirements, Decisions, Design › Screens, the Tracker and Briefs ([`genesis.py`](../scripts/genesis.md) `render`).

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it.
- [`genesis.py`](../scripts/genesis.md): `check-plan` and `render`.
- [`genesis-architect`](genesis-architect.md), [`genesis-design`](genesis-design.md): the files it plans from.
- [Product doc](../product-doc.md): the brief and the Tracker it fills.
