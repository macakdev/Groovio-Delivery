# route

> Answers "what's next?": what can ship now, what waits on you, on a brief, on a design or on another change, and which changes can run side by side. Read-only.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:route [--parallel N] [<change-id>]`, or ask "what's next?", "where are we?", "what can run in parallel?" |
| Starts on its own | Yes, from those phrases. Other lanes also run the router before they choose a change. |
| Reads | The product doc (through the snapshot), the router mirror, `openspec/changes/archive/` |
| Writes | Only the router mirror inside the git directory, when it is stale. Never the doc, the canvas or git. |
| Source | [`skills/route/SKILL.md`](../../skills/route/SKILL.md) |

## When to use it

- You open a project and want to know where things stand.
- You are about to pick a change, a wave or a decision, and want the order that unblocks the most.
- You want to check one change: `/groovio-delivery:route add-export` says which bucket it is in and why.

Not for building anything: `route` names the next lane and stops. Use [`ship-change`](ship-change.md) or [`ship-wave`](ship-wave.md) to build.

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. A missing `Product doc:` line or required `ship:` key stops the lane. An outdated project is reported first, then the lane goes on.
2. The doc snapshot is refreshed, and [`mirror.py`](../scripts/mirror.md) rebuilds the router mirror from it. With a Markdown doc the files are the snapshot. With a Claude Doc the tabs are exported once.
3. [`route.py`](../scripts/route.md) sorts every change into buckets and prints a report in the project's language.
4. The report is shown as printed. At most two lines follow: what to decide first when a decision blocks the critical path, and whether the suggested wave is worth running in parallel.

## Arguments

| Argument | Meaning |
|---|---|
| `--parallel N` | Size of the suggested wave. Default: `ship.parallel`, else 2. |
| `<change-id>` | Report one change: its bucket and what it waits on. |

## The report

| Bucket | Meaning | Next step |
|---|---|---|
| Ready | `proposed`, every dependency archived, every board drawn, no open decision names it | `/groovio-delivery:ship-change <id>` |
| Parallel | Ready changes that share no capability, requirement or board | `/groovio-delivery:ship-wave --parallel N` |
| Forecast | The sum of the Tracker's `Forecast` cells of the ready changes, and how many of them have one. Only when the Tracker has that column. | [`/groovio-delivery:readiness`](readiness.md) before a wave |
| No brief | Dependencies archived, but Delivery › Briefs has no brief for it. It is never started. | Write the brief |
| Waiting on you | An open `decision` Inbox row names it | [`/groovio-delivery:decide`](decide.md) |
| Waiting on design | A board it names is not drawn yet | [`/groovio-delivery:design <id>`](design.md) |
| In progress | A session or a wave is on it | – |
| At a gate | Stopped at a gate `G<n>` | Answer the gate |
| Paused | Any other state that is not done, such as `paused`. Never offered. | Unpark it in the Tracker |
| Design ahead | Not ready yet, and its boards are missing too | `/groovio-delivery:design ahead` |
| Waiting on a dependency | A `Depends on` change is not archived. The longest such chain is the critical path. | – |
| Levels | How many startable changes sit at each dependency level | – |
| Graph error | `Depends on` names a change that is neither in the Tracker nor archived | Fix the Tracker row |
| To verify | A shipped change waits for your check on a device, in play or with real data | [`/groovio-delivery:verify`](verify.md) |
| Inbox drift | An Inbox row and the Tracker disagree | The next [`doc-push`](doc-push.md) reconciles it |
| Next | The router's suggestion | As printed |

The labels are printed in the project's language. See [Languages](../languages.md).

## Related

- [Product doc](../product-doc.md): where the Tracker, Briefs and Inbox live.
- [`route.py`](../scripts/route.md), [`mirror.py`](../scripts/mirror.md): the scripts behind this lane.
- [`ship`](ship.md): how a wave uses the router's Parallel list.
- [Cost](../cost.md): where the Forecast cells come from.
