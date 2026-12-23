# ship-change

> Ships one OpenSpec change end to end in the current session: claim, propose, self-check, apply, verify with evidence and a review where needed, archive, and a local fast-forward merge. It stops only at a gate.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:ship-change <change-id> \| R-NNN \| IN-NNN \| next \| all \| <text> [--dry-run]`, or say "ship …", "let's ship", "build R-017", "let's do the next one" |
| Starts on its own | Only when you ask for a change to be built, in those words or with the command. Never on the model's own initiative. |
| Reads | The product doc (through the snapshot), the router mirror, the context pack, the code, the board files |
| Writes | Three state cells in the doc when it claims the change (Tracker, Requirements, Inbox), the OpenSpec change, code and local commits on the change branch, the archive, a fast-forward of the base branch. Never pushes. |
| Source | [`skills/ship-change/SKILL.md`](../../skills/ship-change/SKILL.md) |

## When to use it

- You want one planned change built now, in this conversation.
- A design you picked with [`design`](design.md) should now become code.
- You want "the next one": `next` takes the router's first truly ready change.

Not for:

- a small fix without a spec: use [`fix`](fix.md);
- several changes side by side: use [`ship-wave`](ship-wave.md);
- `all` is accepted, but it hands over to `ship-wave --parallel 1`, so each change gets its own fresh workers instead of one long context.

## What happens

1. **Preflight.** [`preflight.py`](../scripts/preflight.md) checks the project, git and the `ship:` block. An outdated project stops first, with the offer of [`upgrade`](upgrade.md). Uncommitted work of yours stops the run.
2. **Snapshot and input.** The doc snapshot is refreshed, [`mirror.py`](../scripts/mirror.md) rebuilds the mirror, and [`route.py`](../scripts/route.md) resolves the input to one Tracker row.
3. **Context pack.** [`pack.py`](../scripts/pack.md) writes `.claude/ship/<change-id>/brief.md`: the row, the brief, the criteria, the decisions, the boards, the gates and the `ship:` block. This one file replaces every doc read for the rest of the run. The board files are copied next to it.
4. **Your verification, agreed up front.** When the brief needs you (a real device, playing it, days of real data), you are asked once, before any code: archive and verify later, verify before archive, or not needed.
5. **Claim.** [`doc-ops.py`](../scripts/doc-ops.md) sets the Tracker row and its requirements to `in progress` and its Inbox rows to `taken`. The claim is committed on the base branch. Then [`forecast.py`](../scripts/forecast.md) `estimate <change-id> --freeze --inline <the session's model>` freezes the forecast in `.claude/ship/<change-id>/forecast.json`, once, priced as an inline build in the session's model (its own buckets, apart from waves), and the change branch is created. When the router would pick another model for a worker, you are told in one line with both forecasts (you may stop and run `ship-wave --parallel 1 <change-id>`, whose workers take the router's model). See [Cost](../cost.md).
6. **Propose and self-check.** The OpenSpec CLI drives the artifacts, written from the pack. [`change-check.py`](../scripts/change-check.md) must print `verdict: pass`; it also says whether a reviewer will be needed.
7. **Apply.** Tasks are done and ticked one by one, each after its fast check. Heavy commands run inside a check slot ([`ship-check.sh`](../scripts/ship-check.md), [`ship-lock.sh`](../scripts/ship-lock.md)). A commit after each task group.
8. **Verify.** The full checks run. A change you can see gets screenshots the agent reads itself and compares with the boards. `change-check.py --final` and, where required, a fresh [`ship-reviewer`](../agents/ship-reviewer.md) (spawned with the description `review <id>`, so its cost counts for the change) must both pass. See [Gates and review](../gates-and-review.md).
9. **Cost.** `forecast.py actual <change-id>` prints the `## Cost` block: the frozen forecast, what the change cost so far at API price and in tokens, the variance, and the facts behind a difference. Between half and double of the forecast (`ship.forecast.variance`) it is written as it is; outside it, with a category and one sentence of reason. It goes into `design.md` and is archived with it.
10. **Archive and merge.** `openspec archive`, then a fast-forward of `ship.base`, and the branch is deleted. The doc is updated afterwards by the Stop hook's silent [`doc-push`](doc-push.md), not by this lane.

The full procedure, with every rule, is in the [SKILL.md](../../skills/ship-change/SKILL.md).

## Arguments

| Argument | Meaning |
|---|---|
| `<change-id>` | That Tracker row. A folder in `openspec/changes/` without a row is a change born in the CLI; its proposal is the brief. |
| `R-NNN` | The open Tracker row that lists this requirement. None: a new change is created from it. |
| `IN-NNN` | The change named in that Inbox row. None: a new change is created from the row. |
| `next` | The router's first Ready row. |
| `all` | Every ready row, one fresh worker each, through [`ship-wave`](ship-wave.md) `--parallel 1`. |
| `<text>` | Matched against change-ids, capabilities, brief titles, requirements and Inbox items. Exactly one clear match is built; otherwise the candidates are listed. |
| `--dry-run` | Resolve, build the pack and print what would run, with a Forecast line (size, model, dollars, tokens, range). No doc cell, no commit, no branch. |

## A change without a brief

A change created from `R-NNN` or `IN-NNN`, or listed by the router under "No brief", gets its brief written first: scope, out of scope, done when, verification, decisions, boards and size. You see it in at most eight lines and answer once: build it like this, edit, or cancel. A brief nobody confirmed is never built.

## Gates

Only the gates in your project's Delivery › Protocol stop the run. Every other choice the agent makes itself and writes under `## Agent decisions` in `design.md`.

A gate the brief's `Pre-answered` line already answers (written by [`readiness`](readiness.md) with you, such as `G2: may add the package X`) does not stop the run: when the situation is the one it names, the answer is applied and recorded under `## Agent decisions` as `pre-answered G<n>: <answer>`. It covers only what it names. Money, accounts, contracts, secrets, the data of real users and a security warning stop the run even with a line that seems to cover them.

At a gate, the work so far is committed as `WIP <change-id>: gate G<n>`, the Tracker row is set to `waiting at gate G<n>`, and you get one short block: the question, a recommended option, the options with their consequences, what happened, and where the change stands. When you answer, the same run continues where it stopped.

With a Markdown doc the `waiting at gate` state is committed on the change branch, not on the base, so the base shows `in progress` until the change is integrated (README › Known limitations).

## It stops without writing anything when

- the input matches several rows or none;
- the change is archived, rejected, or its requirement is done or deferred;
- `next` finds nothing ready (the router's blocked lines are shown);
- the change waits on a board, a decision, a brief or a dependency. You can still say "ship it anyway" for the first three.

## What you get

A `Shipped` block in your language: tasks done, specs touched, the merge commit, the screenshots and the review, the cost against the forecast (`forecast $… · actual $… (±n %, category | within the forecast) · <tokens>M tok`), the agent's decisions, what now waits on you (in [`verify`](verify.md), board deviations, reviewer notes), and the next step.

## Related

- [How it works](../how-it-works.md): where this lane sits between the doc and the merge.
- [Gates and review](../gates-and-review.md): evidence, `change-check.py --final`, the reviewer.
- [Shared machine](../shared-machine.md): why heavy commands wait for a slot.
- [`ship`](ship.md): how `all` and waves split the same work across workers.
- [`route`](route.md): what `next` picks from.
- [Cost](../cost.md): the forecast, the model router and the `## Cost` section.
