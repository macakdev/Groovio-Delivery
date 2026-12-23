# Troubleshooting

> What a stop or a refusal means, and what to do about it. Each lane stops and names what is missing rather than guessing; this page collects those messages.

## Setting up and staying in step

| You see | Meaning | Do |
|---|---|---|
| `STOP:` … `Product doc` | `CLAUDE.md` has no `Product doc:` line: the project is not set up | `/groovio-delivery:init` |
| `ship: required keys missing: …` | `base`, `branch`, `ci` or `doc_state` is missing from the `ship:` block | Add them ([Configuration](configuration.md)) or run `upgrade` |
| `outdated:` lines at session start or before a lane | The project's config or the installed plugin is behind | `/groovio-delivery:upgrade`; restart the session after a plugin update |
| `notice:` lines at session start | A newer version exists, or the config was written by an older one and misses nothing | Nothing now; `/groovio-delivery:upgrade` when it suits |
| A lane says the Inbox has no `Kind` column | An old Claude Doc, before schema 2 | `/groovio-delivery:doc-migrate` (only you start it) |
| The OpenSpec CLI is missing or too old | Lanes that write changes stop | `npm install -g @fission-ai/openspec` (2.0 or newer) |
| A new skill or hook behaviour does not show | Skills and hooks load at session start | Restart the session |

## The doc

| You see | Meaning | Do |
|---|---|---|
| A Claude Doc export comes back as base64 | The snapshot hook is not running: an old session or hooks switched off | Restart the session. The lane falls back to small reads. |
| `warning:` lines from `mirror.py` | A table in the doc is malformed, e.g. a `Depends on` cell that is not a change-id, or a Status written in words of its own: the router then leaves the change out | Fix the row it names; a status takes one of the labels, the reason goes into the brief |
| Graph error in the router | `Depends on` names a change that is neither in the Tracker nor archived | Fix the Tracker row |
| `doc-ops.py` exit 2 (Markdown doc) | The tab, row or column is not where the script looks: a renamed file, a broken table | Fix the file name or the table |
| `doc-ops.py` exit 3 (Markdown doc) | The cell already holds that value | Nothing |
| A Claude Doc write refused (`guard_mismatch`, `cell_none`, `find_none`) | The tab changed since the export | The lane exports it again and retries once; the next push retries a failed write |

## A change does not start

| You see | Meaning | Do |
|---|---|---|
| No brief | Delivery › Briefs has no brief for the change; it is never started | Write the brief, or ask Claude to write it and review it |
| Waiting on you | An open `decision` Inbox row names the change | `/groovio-delivery:decide` |
| Waiting on design | A board it names is not drawn | `/groovio-delivery:design <id>`, or set its Boards to `no board` |
| Paused | Its Tracker state is not `proposed` | Set it back to `proposed` |
| A wave starts nothing new: review limit | `ship.review_limit` open `review` and `verify` rows wait on you | `/groovio-delivery:decide`, `/groovio-delivery:verify` |
| A wave starts nothing new: budget | `usage.py --window --budget` reached `ship.budget` in the last 5 hours | Wait, continue over the budget for this wave, or stop ([Cost](cost.md)) |

## During a build

| You see | Meaning | Do |
|---|---|---|
| A command refused by `heavy-gate.py`, naming a `ship-lock.sh` form | It matches `ship.heavy` and ran outside a check slot | Run the wrapped form the message names ([A shared machine](shared-machine.md)) |
| `ship-lock.sh` exit 75 | No slot was free within the timeout | Another check holds the machine; `ship-lock.sh status` shows who |
| `env` verdict from `ship-check.sh` (exit 3) | The output matched `ship.env_error`: the machine is not ready (a dialog, a locked screen, a missing device) | Fix the machine; an `env` step is never retried |
| `flaky` | Red, then green on the rerun | Counts as passed; the step and the failure are reported |
| A worker's write or `cd` refused | `worktree-gate.py`: the worker tried to leave its worktree or pack | Nothing: the worker must stay inside; the integrator handles the rest |
| `waiting at gate G<n>` | The build stopped at one of your gates | Answer the question it asked |
| `change-check.py` says `red` before archive | A task unticked, a gate open, something "not run", evidence missing, or no `pass` review | The lane fixes it; a reviewer blocker you disagree with comes to you as a gate |
| A wave stalls on a permission prompt | A command shape is not in your allow rules | Before a wave, `wave-preflight.sh` prints the rules to add to `.claude/settings.local.json` |
| Processes left after a crashed worker | Servers or browsers still hold ports and CPU | `ship-reap.sh --kill .claude/worktrees/<id>` ([`ship-reap.sh`](scripts/ship-reap.md)) |
| `CLAUDE.md` over its budget at session start | It grew past `ship.claude_md_budget` | Move per-change knowledge into the specs it describes |

## Reporting a problem

Open an issue with the lane, the message you saw and, if you can, the numbers (how long, how many workers, what the router said). Most rules in this plugin came from a measured failure. See [CONTRIBUTING](../CONTRIBUTING.md).
