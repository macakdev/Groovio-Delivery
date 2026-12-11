---
name: genesis
description: Define a whole new product from an idea in one run, up to a first phase ready to build — intake of the business side, four researchers in parallel (market and demand, requirements and minimal scope, architecture and stack, design), a synthesis, a fresh critic, one checkpoint with the user, the project skeleton and its check command, a planner that slices the first phase into changes with briefs, sizes and dependencies, a forecast of what building it will cost in dollars and tokens, and a readiness audit so the first wave runs without stops.
when_to_use: The user starts a new app or product and wants it defined before building — "new app", "let's start a new product", "define the product from scratch", "onboard a new app", "set up everything for a new project: requirements, architecture, design", "plan the whole first version"; in Slovak „nová appka“, „začnime nový produkt“, „zadefinujme produkt od nuly“, „onboarding novej appky“, „priprav celý produkt na prvú fázu“. Not for an existing product (business-analyst analyses one, doc-sync captures one feature), not for only setting up the plugin in a repo (init), not for building (ship-change, ship-wave).
argument-hint: "[--from <file …>] [--no-market] [--lang <code>] [--doc <folder>|claude-doc] [--resume <run>] [--dry-run]"
---

# Genesis

Arguments: `$ARGUMENTS`. One run from an idea to a Tracker that `/ship-wave` can deliver: the product doc filled (Product, Requirements, Architecture and Decisions, Design › Principles and Screens, Roadmap, Delivery › Tracker and Briefs), the repo with its skeleton and its full check, and a forecast of what the first phase costs. The user asking for it authorizes: the project setup (`init`), creating the skeleton with the generator or template the user picks at the checkpoint, the doc writes, and local commits on the base branch. It never pushes and never installs anything system-wide without asking.

```
idea → intake → 4 researchers (parallel) → synthesis → critic → checkpoint with the user
     → skeleton + ship.ci → planner → plan check → forecast → doc → readiness → /ship-wave
```

**Language and labels.** Everything the user reads and the doc are in the project's language (asked at intake, `ship.lang` after setup); the plugin's scripts answer in English. Labels below are the English ones; write the project's (`language.py labels`, `preflight.py` → `vocab` once set up).

**Who writes what.** Researchers, the critic and the planner write only into the run folder `<run>` = `"$(git rev-parse --git-common-dir)/groovio/genesis/<YYYY-MM-DD>/"` (inside the git directory: never committed). Only this main thread writes the doc and commits.

## Steps

1. **Look.** `python3 -I "<plugin root>/scripts/init.py" detect`. Not a git repository → offer `git init` and stop until the user agrees (the run folder lives in the git directory). A `Product doc:` line whose doc already holds requirements or Tracker rows → this is an existing product: offer `/business-analyst` or capturing features (`doc-sync`) and stop. A set-up project with an empty skeleton (from `/init`) is fine: genesis fills it. `--resume <run>` → read `<run>/state.json` and continue at the step it names.
2. **Intake** (one `AskUserQuestion`, up to four questions, plus the user's own words and every `--from` file, copied to `<run>/input/` untouched): what it is and the problem it solves; who uses it and who pays (and how: one-time, subscription, free, internal tool); platforms and hard constraints (a deadline, a budget, a technology that is required or ruled out, a store); what exists already (code, a template, designs, a similar product of the user's). The language, where the doc lives and a Design canvas are asked as `/init` step 2 asks them, in the same call when not set up yet. Write `<run>/intake.md` (one page, the user's words kept, assumptions marked) and `<run>/state.json` (`{"step": 3, …}`).
3. **No setup yet.** The language, the doc backend and the canvas are recorded in `intake.md`; the project is set up in step 8, after the skeleton exists, because the skeleton decides the check command and a template may have to create its own folder (with its own `CLAUDE.md` and `openspec/`). A project already set up by `/init` keeps its setup.
4. **Discovery, four researchers in parallel** (one message, `Agent` tool, each with only `intake: <run>/intake.md` / `out: <run>/<file>` / `lang: <code>` / `repo: <absolute path>`; never the doc, never your reasoning):
   - `groovio-delivery:genesis-market` → `market.md` (skip with `--no-market`; the lane then says that demand is unverified): competitors and their pricing, table stakes, what the platform and general AI assistants already give away, a demand map of outcomes with graded evidence (the `business-analyst` step 5 method), the paying segment's job.
   - `groovio-delivery:genesis-scope` → `scope.md`: segments and jobs, first value and core value as concrete events, candidate requirements with 2–5 criteria each, and the **smallest first phase** that delivers the core value (P0), what waits (P1, P2), explicit non-goals; what already exists (intake, repo, the user's other work), what to improve, what is new.
   - `groovio-delivery:genesis-architect` → `architecture.md`: two or three stacks with trade-offs and a recommendation that fits the constraints and the user's existing work; the architecture of the first phase (layers, data, flows, integrations); candidate decisions (AD) with why; **how the skeleton is made** (a template skill this session lists, or the stack's own generator) and the check command it brings (`ship.ci`, `ci_task`, a screenshot run for `ui.run`, the `heavy` regex); risks that need a spike.
   - `groovio-delivery:genesis-design` → `design.md`: the screens of the first phase as `Screen.State` boards mapped to requirements, the main flows, Design › Principles (the platform's conventions the product keeps, what it never does), which boards must be drawn before building and which can be `no board`.
   Wait for all four (they notify on completion); read their files, not their transcripts.
5. **Synthesis** → `<run>/draft.md`, in the project's language: Product (summary, problem, segments, goals, non-goals, success metrics, risks), Requirements (R-NNN with priority and criteria), Architecture (current state of phase 1) and Decisions (AD-NN, `accepted` only where the intake settles it, else `proposed`), Design (Principles, Screens), Roadmap (phase 1 = P0, later phases), and a section **Conflicts** where the researchers disagreed and what you chose. Every claim about the market keeps its evidence tag from `market.md`.
6. **Critic (mandatory):** spawn `groovio-delivery:genesis-critic` with only `draft: <run>/draft.md` / `evidence: <run>/market.md <run>/scope.md <run>/architecture.md <run>/design.md` / `out: <run>/critique.md` / `lang: <code>`. Apply what holds; a `blocker` is fixed, cut, or kept with its reason in the checkpoint message. A verdict `does not hold` that the draft cannot fix → tell the user before step 7 and ask whether to go on.
7. **Checkpoint with the user** (the one long stop of the run): the product in two lines, phase 1 (its requirements in one line each), the stack and the skeleton, the top risks and the critic's verdict, in at most 25 lines; then `AskUserQuestion` (up to four per call): the stack and how the skeleton is made (recommended first), the cut of phase 1 (as drafted / smaller / larger), and the open decisions that change what gets built (the rest become Inbox `decision` rows). Write the answers into the draft. `state.json` → step 8.
8. **Skeleton, setup and the check.**
   - **Skeleton** the chosen way (a template skill: follow it; a generator: run it in this repository). A template or generator that must create its own folder: run it as it requires, copy `<run>` into the new repository's `"$(git -C <new folder> rev-parse --git-common-dir)/groovio/genesis/"`, set `state.json` to step 8 with the skeleton marked done, tell the user to open a session in the new folder and say `/groovio-delivery:genesis --resume <run>`, and stop. The resumed run continues here, with the setup.
   - **Setup** (skipped when `/init` already set the project up): `/init` steps 3–4 with the intake's answers (a locale for another language; a Claude Doc is created first as `/init` step 4 says), with the keys the skeleton brings: `python3 -I "<plugin root>/scripts/init.py" apply --lang <code> --doc <folder or url> [--canvas <url>] --set ci='<command>' [--set ci_task=… --set ui.run=… --set ui.screenshots=… --set heavy=…]`, only commands that really exist (`init.py detect` shows what it finds). It merges into a `CLAUDE.md` and an `openspec/config.yaml` the template brought (it adds the `Product doc:` line and the `ship:` block and keeps the rest). A project that already has a `ship:` block (set up by `/init` without `ci`): add the missing keys to that block with `Edit`, changing no other key.
   - **Check:** the heavy gate as `/init` step 5 does it, then `ship.ci` once in a slot (`ship-check.sh`, `run_in_background` and `Monitor`): it must be green on the bare skeleton. A skeleton that cannot get a green check is the stuck gate: ask the user.
   - Commit `chore: groovio-delivery <version> (genesis skeleton and setup)` on the base, then `doc-snapshot.py stamp --pushed HEAD` and commit the state file alone (`chore: doc-push`).
9. **Plan the first phase:** spawn `groovio-delivery:genesis-planner` with `draft: <run>/draft.md` / `architecture: <run>/architecture.md` / `design: <run>/design.md` / `repo: <absolute path>` / `out: <run>/plan.json` / `lang: <code>` / `plugin: <plugin root>`. Then `python3 -I "<plugin root>/scripts/genesis.py" check-plan <run>/plan.json`: `verdict: fail` → send the `error:` lines back to the same planner (`SendMessage`), at most three rounds; still failing → fix the plan yourself where it is mechanical, else the stuck gate. `warning:` lines go into the report.
10. **Forecast:** `python3 -I "<plugin root>/scripts/forecast.py" estimate --plan <run>/plan.json --json > <run>/forecast.json`, and the text form for the user: per change size, model, dollars and tokens; the total with its range, the critical path, the rounds at `ship.parallel`, the 5-hour windows at `ship.budget`. The priors come from measured changes until this and the user's other projects have archived their own (`forecast.py calibrate --all` says how many).
11. **Write the doc** (Markdown doc: the files; Claude Doc: the connector, `doc-sync` › Writing and `references/docs-ops.md`):
    - from the plan, with `python3 -I "<plugin root>/scripts/genesis.py" render <run>/plan.json --tab <tab> [--forecast <run>/forecast.json]` for `requirements`, `decisions`, `screens`, `tracker`, `briefs` (Markdown doc: add `--write`; Claude Doc: send the printed Markdown into that tab, replacing its `Nothing yet.` line);
    - by hand from the draft: Product, Architecture, Design › Principles, Roadmap, each tab's header (`Authority`, `Valid as of`, `For the agent`), Delivery › Protocol (the gates G1…Gn with the meanings in `project-docs` › Protocol, the checks the skeleton's commands make possible, the verifications only the user can do);
    - Product › `Discovery` (sub-tab, `working`): the demand map, the competitors, the sources and the critic's objections not accepted;
    - Map: one Inbox `change` row per change (`doc-ops.py row map id …`), one `decision` row per open question from step 7, the tab registry;
    - Journal: `Genesis <date>`: what was decided, where the run folder is, what was assumed;
    - `doc-snapshot.py stamp`, `mirror.py`; Markdown doc: one commit `doc: genesis <YYYY-MM-DD>` on the base; then stamp `--pushed HEAD` and commit the state file alone (`chore: doc-push`), so the checkout ends clean. Never push.
12. **Readiness:** run the `readiness` lane on the new Tracker in this session (its questions are the last of the run: pre-answered gates, verifications after archive, focus steps, the budget cap). Boards that must be drawn first → `/design ahead` is named in the report; those changes wait, the others go.
13. **Report**, in the project's language, at most 15 lines:

```
## Genesis: <product>
**Product:** <one sentence> · **Paying segment:** <who, how>
**Phase 1:** <n> requirements · <n> changes · critical path <n> steps: <ids>
**Stack:** <stack> · skeleton <how> · check `<ship.ci>` green
**Forecast:** $<usd> ($<low>–<high>) · <tokens>M tok · <rounds> rounds at --parallel <N> · <windows> window(s) of $<budget>
**Decided now:** <n> AD accepted · **Open:** <n> decision rows (/decide)
**Before the first wave:** <boards to draw (/design ahead) | nothing>
**Next:** `/clear`, then `/groovio-delivery:ship-wave --parallel <N> --until-empty` (the first change goes alone)
```

## Rules

- **Minimal first phase.** Phase 1 is the smallest product that delivers the core value to the paying segment. Everything else is P1/P2 or Roadmap; a feature without a requirement is not planned.
- **Evidence and assumptions are visible.** A market claim carries its tag; an assumption is written as one, in the draft and in Journal. Personas are hypotheses, never evidence.
- **Briefs are complete or the change is not planned:** Scope, Out of scope, Done when, Verification, AD, Boards, Size. A worker never writes its own brief.
- **Sizes are honest and tags are rare:** only `spike`, `protocol`, `format`, `journal` and `performance` put a change on the heavy model.
- `--dry-run`: steps 1–2 and 4–7 and 9–10, everything in `<run>`; no setup, no skeleton, no doc write, no commit. The report shows what would be written.
- `--no-market`: no market researcher; the report says that demand was not researched, and the critic is told so.
