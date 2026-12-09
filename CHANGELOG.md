# Changelog

All notable changes to groovio-delivery. Versions follow [semantic versioning](https://semver.org); a minor version may ask `/upgrade` in a project (`ship.plugin`), a patch never does.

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
