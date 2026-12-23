# Gates, evidence and review

> A run asks you only at a gate. Everything else is work to do and evidence to produce. A change you can see is not archived until someone has looked at it: the agent at its evidence, and a reviewer who did not build it.

## Gates

Gates `G1`…`Gn` are defined in your doc's Delivery › Protocol, under `## Gates`. They are the only reasons a build stops and asks you. Each is a situation, not a step. Every project keeps these meanings and may add its own after them:

- the scope cannot be met as written (the **scope gate**);
- a new dependency;
- real data or accounts;
- anything outside the repo;
- privacy;
- three failed attempts (the **stuck gate**);
- a missing or contradictory board (the **design gate**).

A change stopped at a gate shows `waiting at gate G<n>` in the Tracker and "At a gate" in [`route`](skills/route.md). Decisions the agent took on its own, without a gate, are written into the change's `design.md` under `## Agent decisions` for you to review.

## Pre-answered gates

A wave that stops at night waits for you until morning. [`readiness`](skills/readiness.md) asks the likely gates before the wave instead: its [`readiness-auditor`](agents/readiness-auditor.md) agents read the briefs and the code as the builder will, and propose an answer for each gate a change would probably hit (a new dependency, a sandbox account, a board). What you accept is written into the brief:

```
**Pre-answered:** G2: may add the package X; G4: use the sandbox account
```

The builder, a [`ship-worker`](agents/ship-worker.md) or an inline [`ship-change`](skills/ship-change.md), applies the answer when the situation is the one the line names, records `pre-answered G<n>: <answer>` under `## Agent decisions` and goes on. The line covers only what it names: anything else is still a gate.

**Never pre-answered**, whatever the line says: money, accounts, contracts, secrets, the data of real users, a security warning. A change that needs one of them stays a stop, and `readiness` leaves it out of the wave with a `decision` Inbox row.

## Checks

Delivery › Protocol also lists **checks** (`## Checks`): what must hold before any change is archived, such as a green build, tests for new behaviour, screenshots compared with the boards. Checks are never questions. Written as gates they would get skipped with "not run"; as checks they are done, or the change is not archived.

The automatic checks run through your project's commands: `ship.ci` (the full check before archive), `ship.ci_task` (a fast check before a task is ticked), `ship.ui` (UI checks with screenshots), `ship.hooks` (steps tied to a kind of task). See [Configuration](configuration.md). Heavy ones run in check slots ([A shared machine](shared-machine.md)).

## The self-check

[`change-check.py`](scripts/change-check.md) is the self-check of a change.

Always, before code is written:

- `openspec validate <id> --strict` passes;
- `proposal.md`, `tasks.md`, `design.md` and a spec delta exist;
- `design.md` has `## Agent decisions` and `## Measured values`;
- every requirement of the Tracker row is named in `design.md` or `proposal.md`.

With `--final`, before archive, also:

- every task is ticked and no gate is open;
- for a visible change, no line of `design.md` or `tasks.md` says something was "not run" (or the project's words for it); for any other change such a line is a warning;
- a **visible** change has `## Evidence` in `design.md` naming screenshots that exist, each with what it shows;
- a change that needs a review has a `review.json` with verdict `pass`.

## Visible and sensitive changes

| A change is | When |
|---|---|
| Visible | Its Tracker row names boards, its `design.md` has `## No board`, or it touches files matching `ship.ui.paths` |
| Sensitive | It removes or shrinks tests, touches check scripts or CI, or touches files matching `ship.review.paths` or names like auth, secret, token, keychain, entitlement, privacy, permission, purchase, payment, license |

Both need a review.

## The reviewer

[`ship-reviewer`](agents/ship-reviewer.md) runs in a fresh context. It reads the brief, the diff and the evidence, never the builder's reasoning, and writes `review.json` with a verdict. Before it writes a blocker down it reopens it and tries to disprove it, because a false blocker costs a whole fix round. The builder fixes every blocker and sends the fix back until the verdict is `pass`. A blocker the builder believes is wrong goes to you as a gate. `ship.models.review` picks its model. Its notes are archived with the change (`design.md` › `## Review notes`); only those you have to confirm, reword or decide become items of the change's `review` row.

In a wave, open `review` and `verify` rows count against `ship.review_limit`: at that number the wave stops starting new changes until you catch up.

## Verification levels

The brief's `Verification:` line says what proves a change:

| Level | Who | When | Blocks archive |
|---|---|---|---|
| V1 automatic checks (`ship.ci`) | The agent | Before archive | Yes |
| V2 looking at the result (screenshots, a scenario run, the boards) | The agent, and the reviewer for a visible change | Before archive | Yes |
| V3 a real device, a host machine, playing it | You | After archive when you agreed to that before the build; otherwise as the run's last step | Only without that agreement |
| V4 time and real data (a week of use, production numbers) | You | After archive, with a date | Never |

When a change needs V3 or V4, [`ship-change`](skills/ship-change.md) asks once, before any code: archive and verify later, verify before archive, or not needed. A brief that already says "V3 after archive" is the answer; [`readiness`](skills/readiness.md) writes that into the brief when you agree before a wave. The agreement is recorded in `design.md` under `## Verification`. After archive, [`doc-push`](skills/doc-push.md) writes one `verify` row to the Inbox, and [`verify`](skills/verify.md) asks you for the result. A failed verification becomes a fix or a new change.

## Business analysis has its own critic

The same idea, fresh eyes before you see it, guards the [`business-analyst`](skills/business-analyst.md) lane: [`ba-critic`](agents/ba-critic.md) attacks the draft, checks its sources and grades findings by what you would do on the draft as written. For a new product, [`genesis-critic`](agents/genesis-critic.md) attacks the [`genesis`](skills/genesis.md) draft the same way before its checkpoint with you.
