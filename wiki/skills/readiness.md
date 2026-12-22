# readiness

> Audits the Tracker before a wave so that `/ship-wave` can deliver it without stopping. It finds every gap a worker would stop on, settles them with you in one sitting, writes the answers into the briefs and reports what the wave will cost.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:readiness [<change-id> …] [--parallel N] [--dry-run]`, or ask "is the tracker ready for a wave?", "what would stop the wave?", "prepare everything for ship-wave", "how much will the wave cost?" |
| Starts on its own | Yes, from those phrases; also as the last step of [`genesis`](genesis.md). |
| Reads | The product doc through the snapshot, the context packs of the changes, the code (through [`readiness-auditor`](../agents/readiness-auditor.md) agents) |
| Writes | Briefs (missing lines, Size, Verification after archive, Pre-answered gates), decisions and their Inbox rows, the Tracker's cost columns and Forecast cells, and `<git common dir>/groovio/readiness.json`; with a Markdown doc one commit on the base branch. Never code, never OpenSpec, never pushes. |
| Source | [`skills/readiness/SKILL.md`](../../skills/readiness/SKILL.md) |

## When to use it

- Before a wave you want to run unattended, for example overnight.
- When you want to know what a wave will cost before you start it.
- After [`genesis`](genesis.md), which runs it for you.

Not for what to ship next ([`route`](route.md)) and not for a single decision ([`decide`](decide.md)).

## What happens

1. Preflight, a fresh snapshot and the mirror. The checkout must be clean on the base branch.
2. [`readiness.py`](../scripts/readiness.md) audits every startable change and the wave as a whole:

   | Status | Meaning |
   |---|---|
   | `blocked` | Cannot start until something outside this sitting happens: an unknown dependency, or a board not drawn |
   | `question` | You answer it now: an open decision, a cited AD still `proposed`, or a V3/V4 verification without "after archive" |
   | `fix` | The brief is missing or lacks a line (Size included), or the criteria are outside 2–5 |
   | `risk` | It will run, but may stop or cost more: a visible change without `ship.ui.run`, or size L |
   | `waits` | Its dependencies come first: a later round of the wave |

   For the wave it reports the parallel set, the `focus` hooks, the open review and verify rows against `ship.review_limit`, and the forecast: dollars, tokens, range, rounds, 5-hour windows and hours.
3. [`readiness-auditor`](../agents/readiness-auditor.md) agents, one per batch of up to five changes and run in parallel, read each pack and the code as the builder would. They return likely gates with a proposed answer (a new dependency, an account, something outside the repo, privacy), criteria that cannot be checked, missing infrastructure, and files that two changes would both edit.
4. The lane drafts the missing brief lines and the Size.
5. **One sitting with you**, on [one page](../scripts/decisions.md#the-page) you click through and send once: the drafts, the decisions, the proposed pre-answers, verifications after archive, the `focus` steps and a budget cap for the wave.
6. The answers are written into the doc. A brief gets `**Pre-answered:** G2: …; G4: …`, and the workers apply that answer when the situation arises instead of stopping ([Gates and review](../gates-and-review.md)).
7. `readiness.py record` keeps the wave-level answers (focus, and the 5-hour cap: USD per rolling 5 hours for the whole account, which replaces `ship.budget` while this wave runs; not a total for the wave) with a fingerprint of the briefs. [`ship`](ship.md) reuses them through `readiness.py check` and asks again only when those briefs or Tracker rows changed, or after 7 days.

**Never pre-answered:** money, accounts, contracts, secrets, the data of real users, and security warnings. A change that needs one of them stays out of the wave with a decision row.

## Output

```
## Readiness: <n> ready for a wave
**Wave:** <ids> · --parallel <N> · <rounds> rounds · about <h> h
**Forecast:** $<usd> ($<low>–<high>) · <tokens>M tok · <windows> window(s) at $<5-hour cap> per 5 h
**Answered now:** <n> decisions · <n> pre-answered gates · <n> verifications after archive · focus <now|later|skip>
**Left out:** <id — reason>, or "none"
**Risks:** <one line each, or "none">
**Next:** `/clear`, then `/groovio-delivery:ship-wave --parallel <N> --until-empty`
```

## Related

- [What it costs](../cost.md): the forecast and the actual cost per change.
- [`ship-wave`](ship-wave.md), which runs the wave readiness prepared.
