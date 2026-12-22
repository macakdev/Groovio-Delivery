---
name: readiness
description: Audit the Tracker before a wave so that /ship-wave can deliver it without stopping — find every gap a worker would stop on (missing or thin briefs, sizes, open decisions, proposed ADs, boards not drawn, broken dependencies, verifications only the user can do, likely gates such as a new dependency or an account), settle them with the user in one sitting, write the answers into the briefs (Size, Verification after archive, Pre-answered gates), and report the wave's forecast in dollars and tokens with its rounds and 5-hour windows.
when_to_use: The user wants the planned changes made ready to run unattended, or asks what would stop a wave and what it will cost — "is the tracker ready for a wave?", "what would stop the wave?", "prepare everything for ship-wave", "find the gaps in the tracker", "how much will the wave cost?", "readiness"; in Slovak „je tracker pripravený na vlnu?“, „čo by zastavilo vlnu?“, „priprav všetko na ship-wave“, „nájdi nedostatky v trackeri“, „koľko bude stáť vlna?“. Also as the last step of genesis. Not for what to ship next (route), not for one decision (decide), not for building anything (ship-change, ship-wave).
argument-hint: "[<change-id> …] [--parallel N] [--dry-run]"
---

# Readiness

Arguments: `$ARGUMENTS` (change-ids to audit; none = every change the router could start). The goal: after this sitting, `/ship-wave` runs the ready changes to the end with no question to the user, except what must never be decided for them, and the user knows up front what it will cost. Every question of the wave is asked here, once, instead of in the middle of the night.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc in it. Script output is English: it is for you.

The user asking for it authorizes writing the answers into the doc (briefs, decisions, Inbox rows, Tracker cost cells and the cost columns) and, with a Markdown doc, one commit of those files on the base. It builds nothing, creates no OpenSpec change and never pushes. `--dry-run`: steps 1–3, print the report, write nothing.

## Steps

1. **Preflight:** `python3 -I "<plugin root>/scripts/preflight.py"`. `outdated` not empty → stop before anything else and ask as the `upgrade` skill › "When a lane finds the project outdated" says; `stops` → say them and stop. Snapshot (`doc-sync` › Snapshot: Map, Requirements, Decisions, Design, Protocol, Tracker and Briefs; a Markdown doc: nothing to export) and `mirror.py`. The main checkout is on `ship.base` and clean (a Markdown doc's uncommitted edits are the user's work: stop and say so).
2. **The deterministic audit:** `python3 -I "<plugin root>/scripts/readiness.py" [<ids>] --parallel <N> --json` (N = `ship.parallel`, default 2). Per change a status and its findings: `blocked` (a dependency nobody knows, a board not drawn), `question` (an open decision row, a cited AD still `proposed`, a V3/V4 verification without "after archive"), `fix` (no brief, a missing brief line, Size included, criteria outside 2–5), `risk` (a visible change without `ship.ui.run`, size L), `waits` (its dependencies come first); then the wave: the router's parallel set, `focus` hooks, open review and verify rows against `ship.review_limit`, and the forecast (`forecast.py`: dollars, tokens, range, rounds at N, 5-hour windows at `ship.budget`, hours from the project's history).
3. **What a worker would trip over** (judgement the script cannot make): spawn `groovio-delivery:readiness-auditor` agents **in one message**, one per batch of at most 5 changes that are not `blocked`, each with `changes: <ids>` / `repo: <absolute path of the main checkout>` / `packs: <run>/packs` / `out: <run>/audit-<n>.json` / `plugin: <plugin root>` / `lang: <ship.lang>`, where `<run>` is `"$(git rev-parse --git-common-dir)/groovio/readiness/<YYYY-MM-DD>"`. First build the packs they read: `python3 -I "<plugin root>/scripts/pack.py" <id> --out <run>/packs/<id>` per change. Each auditor reads the pack and the code and returns, per change: likely gates with a proposed pre-answer, a Done when that cannot be checked, criteria that cannot be tested here, missing infrastructure (a check, a fixture, a simulator target), files that two changes of the wave would both change, and a brief fix when one is needed. Skip this step for 3 or fewer changes whose briefs are complete: read their packs yourself.
4. **Draft the fixes yourself** (in the project's language, from the requirement's criteria, the Inbox rows and the auditors' notes): a missing brief or brief line (Scope, Out of scope, Done when, Verification, AD, Boards, **Size** with its tag only when it is one of `spike`, `protocol`, `format`, `journal`, `performance`); a criterion count outside 2–5 → a proposal to split or merge criteria. Never invent scope the requirement does not hold: what is unclear becomes a question.
5. **One sitting with the user, on one page** (the decision page, `references/decision-page.md` of the `decide` skill; `decisions.py collect <the wave's change-ids>` brings the open decisions, the rest are your items of kind `question`):
   - the drafted briefs and fixes, grouped (accept all / edit / leave these changes out of the wave);
   - each open `decision` row and each `proposed` AD the wave stands on, as collected;
   - each likely gate an auditor found, with its proposed pre-answer (accept / another answer / keep it as a stop);
   - each V3/V4 verification: archive and verify later / verify before archive (that change then waits for the user at its end) / not needed;
   - `focus` hooks, once for the wave: run now / later / skip;
   - the budget: the wave's forecast (dollars, tokens, and the 5-hour windows it needs at `ship.budget`), then the **5-hour cap for this wave**: USD at API price per rolling 5 hours, the whole account, the same quantity as `ship.budget`, which it replaces while this wave runs (keep `ship.budget` / a higher cap so the wave needs fewer windows / no cap). Without `ship.budget` a cap turns the check on for this wave. It is not a total for the wave; the total is the forecast.
   Whatever they leave open keeps its change out of the wave; do not ask it again in the chat.
   **Never pre-answered**, whatever the user would say: money, accounts, contracts, secrets, the data of real users, a security warning. A change that needs one of them stays out of the wave with a `decision` Inbox row naming it; `blocked` changes stay out with their reason (`/design <id>` for a board).
6. **Write the answers** (main thread only; `doc-sync` › Writing; tabs and columns by key):
   - briefs: the fixed lines; `**Size:**`; `**Verification:** … after archive` where agreed; `**Pre-answered:** G<n>: <answer>; …` (Claude Doc: the connector's find/insert shapes, `references/docs-ops.md`; Markdown doc: an edit of the Briefs file);
   - decisions: as `/decide` step 4 writes them (AD `accepted` with **Why:**, the row `done`);
   - the Tracker cost columns: when they are missing, `python3 -I "<plugin root>/scripts/doc-ops.py" column tracker change_id model forecast actual` (Markdown doc: writes the file; Claude Doc: send its two steps as it says), then each change's forecast after the briefs are written (`forecast.py estimate <ids> --json`, then `doc-ops.py cell tracker <id> forecast="<size> · <model> · $<usd>"`);
   - Markdown doc: one commit of the doc files on `ship.base`, `doc: readiness <ids>`; never push. `decisions.py done <run>` for the page. Then `doc-snapshot.py stamp` (Claude Doc: with `--rev` of the acks) and `mirror.py`.
7. **Record the wave's answers:** `python3 -I "<plugin root>/scripts/readiness.py" record --wave <id,id,…> [--focus now|later|skip] [--budget <cap>]` for the changes that are now ready. `/ship-wave` reads it (`readiness.py check`) and asks those questions again only when the briefs or Tracker rows of those changes changed since, or after 7 days.
8. **Rerun the audit** (`readiness.py --json`) to confirm what is ready now; a change still not ready is named with its one reason.

## Report

In the project's language, at most 15 lines:

```
## Readiness: <n> ready for a wave
**Wave:** <ids, the parallel set first> · --parallel <N> · <rounds> rounds · about <h> h
**Forecast:** $<usd> ($<low>–<high>) · <tokens>M tok · <windows> window(s) at $<5-hour cap> per 5 h
**Answered now:** <n> decisions · <n> pre-answered gates · <n> verifications after archive · focus <now|later|skip>
**Left out:** <id — reason (/design, a decision only the user can take outside this sitting)>, or "none"
**Risks:** <one line each, or "none">
**Next:** `/clear`, then `/groovio-delivery:ship-wave --parallel <N> --until-empty`
```
