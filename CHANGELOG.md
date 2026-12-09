# Changelog

All notable changes to groovio-delivery. Versions follow [semantic versioning](https://semver.org); a minor version may ask `/upgrade` in a project (`ship.plugin`), a patch never does.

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
