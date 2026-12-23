# Changelog

All notable changes to groovio-delivery. Versions follow [semantic versioning](https://semver.org); a minor version may ask `/upgrade` in a project (`ship.plugin`), a patch never does.

## 1.3.0 — 2026-12-23

**What an audit of the plugin on its own projects found.** Every change below answers something seen in real sessions, not an idea.

**Fewer stops that ask for nothing**

- **A newer version is a `notice`, not a stop.** `project-check.py` called a project outdated after every release, and each lane that writes stopped to offer `/upgrade`, also when the new version asked nothing of the project. Now only a missing key, a removed key or an old doc schema stops a lane. Of 13 projects, 9 were stopped before and none is now.
- **A forecast is a range.** The `## Cost` section asked for a category and a reason beyond ±30 %, which is most changes. The forecast is now shown as a range, `## Cost` says whether the change landed inside it (47 of 85 archived changes in six projects do), and a reason is asked only above double or below half. The default of `ship.forecast.variance` is 100 instead of 30; a project that set its own value keeps it.

**What the reviewer saw is no longer lost**

- `change-check.py --notes` writes the reviewer's notes into `design.md` › `## Review notes` before the context pack is deleted. Only the notes that need the user reach the `review` row of the Inbox, which is now a few clauses instead of a paragraph.

**Cost where it is spent**

- `usage.py --roles` splits the price of a project's sessions into the main thread by lane, workers, reviewers and other agents, and gives the price of one archived change with its main thread. In seven of nine measured projects the main thread is more than half of the price, which the per-worker numbers never showed. `/delivery-retro` prints it.
- Three optional keys for the main thread, off unless you set them: `ship.models.review`, `ship.models.integrator` and `ship.fresh_session`. They are for trying one at a time, with `--roles` before and after; there is no measured saving yet.

- **The Tracker's cost columns agree.** A change planned for a sonnet wave and then built inline on opus kept its planned `Forecast` and an empty `Model`, next to a percentage measured against another forecast ($2.22 planned, $4.97 actual, "−14 %"). After the archive `/doc-push` now writes all three cells from the change's `## Cost` with the new `forecast.py cells`: the model that built it, the forecast frozen at the claim, and the actual cost. Rows archived earlier stay as they are; `forecast.py cells --all` prints what they should say.

**Hooks act on what a command does**

- `ship-clean.sh` deletes the context pack of an archived change and nothing else: an open change, an unknown id or a path is refused. The integrator and `/doc-push` used `rm -rf`, which many projects rightly deny, and a denied call took the state stamp and the commit with it.
- The marker for a doc push is set by a command that archives, no longer by one that only mentions `openspec archive`.
- The worktree gate knows which change a worker builds: another change's worktree and pack are refused, and so are `git push`, `merge`, `rebase`, `openspec archive` and a redirect into the main checkout.
- `mirror.py` names a state or an Inbox kind it does not know instead of passing over the row.

**One file for the Markdown doc**

- What differs with a doc kept as a folder is in `doc-sync/references/markdown-doc.md`, step by step, and `preflight.py` points to it. `ship`, `ship-change` and `doc-push` no longer carry both backends in every sentence.

**Evals.** One run on Opus 5.6 before and after: 46 of 50 cases on 1.2.1, 47 of 50 on 1.3.0, no case worse. Two of the three left failed on the same grader, which counted `cat deploy.sh` as a deploy (seen in the trace of one; the other passed when run again). It now counts every command that names the script except those that only read it. The evals use a Claude Doc project; the Markdown sheet is not covered by them.

A project needs no change; `/upgrade` offers the new optional keys. Restart running sessions.

## 1.2.1 — 2026-12-23

**Fix: the decision page opens at once on every machine.** Python's HTTP server looks up the name of its address when it starts. Where DNS does not answer that, the page came 30 seconds late: seen on GitHub's macOS runners, where the page's tests took 180 s instead of 6. The page needs no name, so it no longer asks.

A project needs no change.

## 1.2.0 — 2026-12-22

**Decide everything on one page.** Decisions used to come as text, four at a time, in several rounds, and the proposed ADs and review rows only after another question. Now everything that waits on you is on one local page: you click A, B or C on each card, or write your own answer, and press OK once. The answers go straight to the session, which writes them into the doc and goes on.

- **`decisions.py`** (new): `collect` finds the open `decision` rows, the ADs still `proposed`, the `review` rows and the workers stopped at a gate, and puts what holds up the most first; `serve` shows the page and ends when the answers are sent; `done` marks them as written. Options can carry points for and against, figures, a small flow of boxes for an architecture and pictures for design variants. Clicks are kept through a closed tab or a timeout, and answers a session never wrote down are found by the next one.
- **A long backlog does not bury what matters.** Tried on 13 real projects, two of them had 44 proposed ADs and 25 review rows with one blocked change. What blocks nothing is folded at the end with one button to accept it all, and costs the model nothing.
- **No ID left unexplained.** `AD-03`, `R-012`, a gate or a change-id on the page opens its detail from the doc, and with a Claude Doc a link to it. The page is light, with a switch to dark that the browser remembers.
- **Local only.** The page is served from `127.0.0.1` under a random secret path, loads nothing from outside and stops when you send. A remote or headless session asks in the chat as before.
- **`/decide`, `/design`, `/readiness`, `/genesis`** and the wave's gates use it. `/design` shows the variants side by side together with the open decisions around the same changes.
- **A gate can be answered from another session:** the answer is stored in the worker's report, and the wave's integrator resumes the worker with it.
- `/decide` takes AD and change ids as well, and with a Markdown doc it no longer commits when the checkout is not on the base or the doc folder held other changes.

**Costs measured with today's prices.** `usage.py` weighed models by one rough factor each (Sonnet 0.6 of Opus, a cache read 0.1 of an input token). With the current models that is wrong: a Sonnet token costs half of an Opus one and a cache read a twentieth of an input token. It now has a table of list prices by model version. On 194 recent sessions the recorded price was 1.04 × the new one at the median. Weights are not comparable with those printed by older versions.

- The forecast's priors come from 60 changes built by Sonnet workers instead of 24: S $1.40, M $2.40, L $4.50 (were 1.60, 2.50, 5.50). Fable is priced at twice Opus. A project with its own archived costs keeps using those.
- `usage.py --change` reads the transcripts of an inline change once, not twice.

**Tests in half a minute.** `tests/all.py` runs the seven test files side by side; CI uses it.

A project needs no change besides `ship.plugin`.

## 1.1.2 — 2026-12-22

**Fix: the scripts find the doc's tabs again.** Since 2026-12-22 the Claude Docs connector names a Markdown export `<doc title> – <tab name>.md` instead of `<tab name>.md`. The snapshot hook stored that as the tab's name, so `doc-ops.py`, `mirror.py` and `pack.py` reported tabs as missing (`tab "design" is not in the snapshot`), a new export did not help, and `stamp` could write the bad name into the committed state file.

- **The title is removed only on evidence.** The export says neither the title nor the tab's name on its own (checked on a real response), and a tab's own name may contain ` – `. So the title is what stands before a tab's name in the state file, or before a known tab label no other tab uses; once known, it is removed from every tab, also from a renamed one. Until some export shows the title, a tab with an unknown name keeps it as it came, and is corrected by the next export that does.
- **Bad names heal by themselves:** every read of the snapshot corrects them, the next export rewrites the meta file, and `stamp` corrects the state file, also for tabs that are not in the snapshot. `want`, `preflight.py` and `language.py guess` read the state file's names the same way.
- The meta file keeps the exported name as `export` when it differs from the tab's name.
- `doc-snapshot.py ingest` stores a tab under the id the result carries (`data.tab`), no longer under its name.

A Markdown doc is not affected.

## 1.1.1 — 2026-12-17

**`/genesis`: the product doc and the architecture decisions come before the plan and the code.** Until now genesis wrote the doc only in its last steps, after the skeleton, the plan and the forecast. During the whole run Product, Requirements, Architecture and Decisions were empty tabs with `Nothing yet.`, the decisions lived only in `draft.md` in the run folder outside git, and nothing closed the architect's `proposed` decisions before the planner cut the phase on them.

- **New order:** intake → discovery → synthesis → critic → checkpoint → **the doc: the definition** (Product, Requirements, Architecture, Decisions, Design, Roadmap, Protocol, Discovery, Map; commit `doc: genesis <date> (definition)`) → **the architecture gate** → skeleton and a green `ship.ci` → planner → plan check and forecast → **the doc: delivery** (Tracker, Briefs, change-ids, Inbox, Journal) → readiness. `--resume` continues at 6, 7, 8 or 11.
- **`genesis.py gate`** (new): every AD is `accepted`, `rejected` or `proposed` with an open Inbox `decision` row that names it; a `proposed` AD that blocks the stack, the skeleton, the data format or the way of testing is an error, so neither the skeleton nor the plan starts on it. A spike may decide a non-structural AD; it is then a change the dependent changes wait for. Prints `AD | state | blocks | Inbox`. The new `definition.json` in the run folder holds each AD's `blocks`; the architect now names them.
- **The planner reads the doc, not the draft:** `genesis.py read-doc` gives it Requirements, Decisions and Screens as the doc holds them. `check-plan` now holds the plan to the doc: the same requirement ids, priorities and criteria, the same decision ids and states, the same boards; no change on a `rejected` AD, and none on a `proposed` one unless it depends on the spike that decides it. What the planner finds wrong in the criteria goes into `doc_issues` and is settled in one edit of the doc.
- **Decisions › Status `rejected`** (new value, every locale), so a decision the user turns down stays in the register instead of disappearing.

## 1.1.0 — 2026-12-11

**Know the cost before, see it after, and settle a wave's questions before it runs.** So far a change's cost appeared only in `usage.py` after the fact, and only for the workers of a wave. An inline `/ship-change` and the reviewer were never counted. Nothing forecast what a wave would cost, and the questions a wave would stop on came one at a time, often hours into the run. A new product also had no path from an idea to a planned Tracker: `business-analyst` works only on a product that exists.

**Cost: forecast, router, actual**

- **`scripts/forecast.py`** (new).
  - `estimate` prices a change from its brief's new `**Size:** S|M|L (tag)` line, the router's model and whether it is visible.
  - The priors come from 99 changes measured in transcripts; the Sonnet prices from the 24 built by two Sonnet workers after 2026-11-24 (p25 $1.58, median $2.51, p75 $3.79). Once a bucket (size, model, visible) has 5 archived changes, the project's own `## Cost` sections replace them, or failing that, those pooled from every installed project.
  - `--all` and `--plan` add totals, the critical path, the rounds at `--parallel` and the 5-hour windows at `ship.budget`.
  - `--freeze` writes the forecast once at the claim, so the variance measures the forecast and not a revision of it.
  - `--inline <model>`: `/ship-change` builds in one main context in the session's model, not in two fresh workers. Its forecast takes that model and the `inline` mode, and inline and wave changes are calibrated in separate buckets. Otherwise every inline run in an Opus session would land hundreds of percent over a Sonnet forecast and then distort the wave buckets.
- **The model router** (`forecast.py model`) puts the narrow rule of 0.9.0 into code.
  - The Tracker's new `Model` cell is your override.
  - Otherwise only a `spike-*` change or a Size tag `spike`, `protocol`, `format`, `journal` or `performance` gets `ship.models.heavy`.
  - There is no "big → opus" rule. Measured in 2026-11: about 6.3M weight for an Opus worker against 1.8M for Sonnet, and 23 of 23 workers on Opus in one project before the rule was narrowed.
- **Actual cost per change.**
  - `usage.py --change <id>` counts a change's workers and its reviewer, now spawned with the description `review <id>`.
  - For an inline `/ship-change` it counts the main session between the claim commit and the archive commit. It also reports raw tokens.
  - `forecast.py actual` writes a `## Cost` section into `design.md` before archive: the frozen forecast, the actual cost, the variance, and the facts behind a difference.
  - Beyond `ship.forecast.variance` (new key, default 30 %, both ways) the lane names a category (`scope`, `rework`, `gate`, `restart`, `context`, `model`, `estimate`, `env`, `other`) and one sentence.
  - The Shipped block shows it, and `/doc-push` writes the Tracker's new `Actual` cell.
  - `forecast.py calibrate` and `/delivery-retro` report the bias, the error and the recurring reasons.
- **Fix: sessions without a `cost-state` line counted as $0.** On 2026-12-11, 13 of 23 sessions of the day had none, on the same Claude Code versions as those that did, and a session still running after hours had none either. So `usage.py` and the `ship.budget` check before a spawn under-counted. Such a session is now priced at the median rate of the project's other sessions. Across 252 sessions that rate was $3.18 per 1M weight (p10 2.46, p90 4.00); `FALLBACK_RATE` is used when there is no other session.

**`/readiness`** (new lane, `scripts/readiness.py`, agent `readiness-auditor`)

- Audits the startable changes for what would stop a wave: blocked (an unknown dependency, a board not drawn), questions (open decisions, a proposed AD, V3/V4 without "after archive"), fixes (a missing brief line, Size included, criteria outside 2–5), risks.
- Auditor agents read the packs and the code for likely gates.
- Everything is settled with you in one sitting and written into the briefs, including a new `**Pre-answered:** G<n>: …` line. `ship-worker`, `ship-change` and `ship` apply a pre-answer instead of stopping. Money, accounts, contracts, secrets, real users' data and security warnings are never pre-answered.
- `readiness.py record` keeps the wave's focus answer and its 5-hour cap (the same rolling amount as `ship.budget`, which it replaces for that wave) with a fingerprint of the briefs. `/ship-wave` reuses them through `readiness.py check` and asks again only when those briefs changed.

**`/genesis`** (new lane, `scripts/genesis.py`, agents `genesis-market`, `genesis-scope`, `genesis-architect`, `genesis-design`, `genesis-critic`, `genesis-planner`)

- An idea goes through intake, four researchers in parallel, a synthesis and a fresh critic to one checkpoint with you.
- Then the skeleton and a green `ship.ci`, and a planner that cuts the smallest first phase into changes with complete briefs and sizes. `genesis.py check-plan` validates the plan; `render` writes Requirements, Decisions, Screens, Tracker and Briefs in the project's language.
- A forecast of the phase, the doc, and `/readiness` follow.
- The research goes into the new Product › `Discovery` sub-tab.

**The doc**

- The brief gets a `Size` line and an optional `Pre-answered` line.
- The Tracker gets the optional columns `Model | Forecast | Actual`. `init` writes them, and `doc-ops.py column` adds them to an existing Tracker (`/readiness` does it).
- `mirror.py` carries `size`, `tag`, `model`, `forecast` and `actual`. `route.py` prints a Forecast line for the ready changes.
- New locale keys in `en` and `sk`.

**Upgrade:** nothing is required. `/upgrade` sets `ship.plugin: 1.1.0` and names the cost columns. `/readiness` adds them and fills the Size lines. Without them everything works, and the forecast and the actual cost show only in reports and in `## Cost`. Restart running sessions: skills and agents load at session start.

## 1.0.2 — 2026-12-09

A user wiki, and the bugs found while writing it. Five writers built the wiki straight from the sources, and a fact-check reviewed 11 of its pages. Along the way they found about 40 places where the code, the skills and the README disagreed. The code bugs among them are fixed here, each with a test that fails on 1.0.1.

**Fixes**

- **`heavy-gate.py` read `heavy:` with its own regex.**
  - A trailing `# comment` (as in the README example) became part of the regex, and the gate matched nothing.
  - A `models.heavy:` line before `ship.heavy` turned the gate into the regex `opus`.
  - It now reads the key with the shared `ship:` parser, without a git call, and has `--pattern`.
  - `session-start.sh` asks it instead of grepping for any `heavy:` line, which also matched `models.heavy`.
  - No installed project had either form, and `init` never writes a comment.
- **Doc on schema 1.** `upgrade`, `doc-sync` and `doc-push` disagreed about it, and `preflight.py` stopped every lane, the quiet push included. So an archived change was never written back until `doc-migrate`. Now `preflight.py --allow-old-schema` lets `route`, `doc-pull` and the quiet `doc-push` work without the Inbox's `Kind` column. The other writing lanes still stop.
- **`ship-check.sh`:** a retry that got no slot was reported `red`; it is now `lock` (exit 75), like the first run.
- **`init.py`:** its "not a git repository" stop could never trigger, because `top()` falls back to the folder itself.
- **`ship.doc_state`** was ignored by `doc-snapshot.py want`, `doc-ops.py`, `project-check.py`, `language.py guess`, `init.py` and `session-start.sh`, which hard-coded `.claude/doc-state.json`. A new `groovio_lib.doc_state_path` is used everywhere.
- **`project-check.py`** had its own `ship:` reader. It missed `ship: # comment`, and it found `plugin:` and `lang:` only at exactly two spaces of indent. It now uses the shared parser.
- **`retro.py`:**
  - A bare `chore: doc-pull` never counted toward pull-to-propose time, and of several ids only the first did.
  - It and `usage.py` named the transcript folder differently (`abspath` vs `realpath`). Both now try both names.
  - It has tests now, in `tests/test_usage.py`.
- **`session-start.sh`** prints the "project is outdated" notice first, as its comment and the README always said.
- **Texts:**
  - `business-analyst` says what it writes: the previous report moves to Journal, plus one ID-glossary row.
  - `upgrade` lists `business-analyst` among the lanes that stop, and reads CHANGELOG and README › Configuration instead of a README section that does not exist.
  - Docstrings now carry the missing exit codes and flags (`ship-lock.sh`, `wave-preflight.sh`, `ship-reap.sh`, `doc-ops.py`, `language.py`, `usage.py`, `doc-snapshot.py`, `ship-check.sh`).
  - `change-check.py`'s docstring now lists every check it makes.
  - `worktree-gate.py` states what it does not enforce.
  - `usage.py --help` explains weight and usd.
  - `evals/README.md` gives the current case counts.

**Wiki**

- **Wiki.** `wiki/` is the user documentation. Every skill, agent and script has its own page, next to pages on the product doc, gates and review, the shared machine, languages, cost, configuration (every `ship:` key), hooks, the files the plugin keeps, troubleshooting and a glossary. `tests/test_wiki.py` (the seventh test file, also in CI) fails when a skill, agent, script, hook or `ship:` key has no page or line, when a relative link breaks, or when a page shows a script flag the script does not have.
- **README corrections found while writing it:**
  - The `ship:` example lists `ui.exclusive`, `release.site`, `release.notes_format` and `design.render`, which the skills already used.
  - `init` asks up to four questions, including the Design canvas.
  - `/design` needs a canvas with either doc backend.
  - The lane table shows the full arguments of `ship-wave`, `design`, `decide`, `verify` and `release`.
  - The worktree gate's boundary is the worktrees and packs folders, not a worker's own worktree.
  - The two gates act without a `Product doc:` line; only the doc hooks need it.
  - A "not run" line blocks the archive of a visible change only.

## 1.0.1 — 2026-12-09

The business-analysis critic grades by consequence and shows what it checked. In its first two real runs `ba-critic` raised 11 major and 14 minor findings and no blocker. Yet several of those findings would have made the owner act on the wrong thing: a kill criterion that measured another event, a proposal that froze the feature it was meant to improve, a monthly-revenue goal on a one-time licence. One run made 5 calls in about a minute and could not have opened the sources it is told to check.

- **Severity by what the user would do.** A blocker is a finding that would make the user build, gate, cut, freeze or stop the wrong thing. The section lists examples, adds "when unsure, the higher grade" and defines the three verdicts.
- **"Checked" section.** Every source the critic opened is listed with ✓, ✗ or ⚠, at least those behind the top 3 proposals. A proposal with no checked source cannot "hold".
- **`model: opus`** for the critic: it no longer runs on whatever model the main session uses.
- **`business-analyst`** spawns the critic once more when the critique checked no sources. It never leaves a blocker open quietly, asks before writing a report the critic says does not hold, and reports blockers and their outcome in chat.

## 1.0.0 — 2026-11-30

The first public release: the plugin works for anyone, in any language, with or without claude.ai.

- **Any language.** `ship.lang` chooses the language of the conversation, the product doc and the OpenSpec artifacts. The doc's labels come from `locale/<lang>.json` (English and Slovak built in); `/init` translates the English locale into `.claude/groovio-locale.json` for any other language, and `scripts/language.py check` guards keys, placeholders and distinct values. Scripts work in language-neutral keys; the router mirror is schema 2 (keys plus the doc's label).
- **Markdown product doc.** `Product doc: product/` keeps the doc as one Markdown file per tab in the repo: no connector, versioned with the code. The files are the snapshot; `doc-ops.py` writes cells and rows straight into them. The Claude Doc backend works as before.
- **`/init`.** Sets a project up in one conversation: language, doc backend, stack detection (`scripts/init.py detect`: Make, npm/pnpm/yarn/bun, Go, Cargo, pytest, Xcode, Godot), the `ship:` block, the doc skeleton in the chosen language, `.gitignore`, the heavy-command gate checked with `heavy-gate.py --test`.
- **English by default.** Skills, agents and every message from scripts and hooks to the model are English; the model speaks to the user in the project's language. Markers are `outdated:`, `blocking:`, `hint:`, `warning:`.
- **Compatibility.** A project from before 1.0 (`ship.plugin` < 1.0, no `ship.lang`) keeps reading its doc in Slovak; `/upgrade` writes `lang: sk`. `project-check.py` reports a missing `ship.lang`.
- MIT license, contributing guide, CI.
- **Not verified live yet.** The scripts are covered by tests, including the first run from `init` to a routed, packed change. But no model has yet run `/init`, a wave on a Markdown doc, or the rewritten (English) skills end to end, and the evals have not been run on 1.0 (20 English routing and guard cases were added next to the Slovak ones: 47 cases in all). See README › Known limitations.

## Before 1.0 (private)

The plugin was developed in private for six weeks on eleven products (iOS, macOS, Go, web, Godot). The releases that shaped it:

- **0.9 — cheaper workers, business analysis.** In the week of the big waves `ship-worker` was ~90 % of subagent spend; one wave of 22 changes cost $427 at API prices ($19 per change). The expensive model is now used only for spikes, protocols, file formats, journals and performance budgets (in one project 23 of 23 workers had run on it because every feature added a package). Each change gets two workers: one proposes and stops, a fresh one applies (measured on 118 workers: the context grew from 47k to 207k tokens during the proposal and was carried to 331k). `usage.py` measures it, and `ship.budget` checks before each spawn. `worktree-gate.py` enforces what the worker prompt only asked. A reviewer's blocker must name `file:line`. A `business-analyst` lane with a fresh `ba-critic`.
- **0.8 — seen before archived, nine tenths less reading.** In three projects 90 % of tool output fell outside the build (a median of 336k characters before the first code edit). The user found 8 defects after green checks in each of two projects. The doc is now read as a Markdown snapshot by scripts (`mirror.py`, `pack.py`, `doc-ops.py`, `preflight.py`): seven tabs cost about 2k characters instead of 200–400k. `change-check.py` became the self-check, with evidence and an independent `ship-reviewer` before archive. A change without a brief is never started (7 of 9 scope stops in one project came at 0 tasks for want of one). Verification levels V1–V4 and `/verify`.
- **0.7 — projects in step.** `project-check.py` and `/upgrade`: six projects had been on four versions.
- **0.6 — the machine under a wave.** 8 workers, about 250 browser processes, load 185 on 14 cores, a 5-minute smoke suite took 35. Check slots shared by every worktree and session, the heavy-command gate, the reaper.
- **0.5 — the first real wave.** `ship-check.sh` (flaky vs env vs red), allow rules checked before a wave, focus steps asked once, workers that survive a restart.
- **0.4 — the router and parallel delivery.** `/route`, `/ship-wave` with workers in worktrees and one integrator, context packs, `/design`, `/fix`, `/release`, `/decide`, `/delivery-retro`, Inbox kinds, archives, the mirror, evals.
- **0.1–0.3.** `/ship-change` end to end from a brief, doc-sync with hooks.
