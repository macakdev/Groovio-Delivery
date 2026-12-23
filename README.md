<div align="center">

<img src="assets/hero.svg" width="100%" alt="Groovio Delivery, the delivery line for Claude Code: the product doc feeds the router, three workers build in parallel worktrees, the integrator checks, reviews and merges each change into main.">

# Groovio Delivery

**From spec to merged code, in parallel, on your own machine.**

A [Claude Code](https://claude.com/claude-code) plugin that turns a living product doc into shipped, reviewed and merged changes.<br>
It builds one change at a time or a whole wave of them in parallel git worktrees, and your laptop stays usable while it does.

[![Version](https://img.shields.io/badge/version-1.3.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](https://code.claude.com/docs)
[![Built on OpenSpec](https://img.shields.io/badge/built%20on-OpenSpec-6b5bd2)](https://github.com/Fission-AI/OpenSpec)
[![Any language](https://img.shields.io/badge/works%20in-any%20language-orange)](#works-in-your-language)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Lanes](#lanes) · [Configuration](#configuration) · [FAQ](#faq) · [Wiki](wiki/README.md) · [Contributing](CONTRIBUTING.md)

</div>

---

> **OpenSpec tells your agent *what* to build. groovio-delivery *builds it*.**
> It picks the changes that are actually ready and builds several of them side by side in isolated worktrees. It runs the heavy checks through a shared queue so the machine never drowns, and it makes visible changes prove themselves with screenshots. A fresh reviewer looks at each change, and then the changes are merged one at a time. Afterwards your product doc says what happened.

<!-- DEMO: a 30-second recording of /ship-wave --parallel 3 (three worktrees, the integrator merging one by one) goes here. -->

## Why

Coding agents write code well. Delivery is where they get stuck:

| Without | With groovio-delivery |
|---|---|
| "What should I work on next?" is guesswork. | `/route` reads the Tracker, the dependencies, open decisions and missing designs, and tells you what is **ready** and what the critical path is. |
| The agent starts a change nobody specified, then stops halfway to ask what you meant. | A change without a brief is **never started**. Questions come at the gates your project defines, and nowhere else. |
| Parallel agents run eight test suites at once, and the machine crawls. | **Check slots** shared by every worktree and session. A hook refuses heavy commands that skip the queue. |
| "Tests are green" while the screen is broken. | A visible change needs **screenshots the agent actually looked at**. A fresh reviewer reads the brief, the diff and the evidence, never the builder's reasoning. |
| The agent's work ends at a PR, and a human integrates it. | The **integrator** rebases, runs the full checks, archives the spec and fast-forwards your base branch, one change at a time. |
| You learn what it cost from the bill. | Every change has a **forecast before it is built** and its **actual cost after**, with the reason when the two differ. A budget check runs before every worker is spawned. |
| A wave stops at 2 a.m. on a question you could have answered at 6 p.m. | `/readiness` finds what would stop it and settles it with you **before** the wave, writing the answers into the briefs. |
| Spec, tickets and code drift apart. | The product doc is the source of intent, and every merge writes the state back to it. |

<p align="center"><img src="assets/specification.svg" width="100%" alt="Specification: one product doc in your language, read by scripts; only truly ready changes start; worktrees and check slots keep the machine usable; seen before archived; about 2k characters of context instead of 200k and more; dollars per change, measured."></p>

## Numbers from real runs

groovio-delivery grew out of six weeks of daily use on eleven products: iOS and macOS apps, Go and Wails desktop tools, web sites and Godot games. Every rule in it comes from a measured failure:

- **8 parallel workers without coordination** pushed the load to **185 on a 14-core machine**, and a 5-minute smoke suite took **35 minutes**. That is why heavy commands go through check slots.
- Reading the product doc used to cost **200–400k characters of context per run**, and 90 % of tool output fell outside the build. A Markdown snapshot read by scripts brought it down to **about 2k characters**.
- **7 of 9 "scope" stops** came before a single task was done, because the change had no brief. A change without a brief is now never started.
- In two projects the user found **8 defects after green checks**, and in a third no worker had looked at a single screenshot. That is why a visible change has to show evidence and pass an independent review before it is archived.
- One wave of **22 changes cost $427 at API prices ($19 per change)**. Measuring that led to cheaper workers: one worker proposes and a fresh one applies, and the expensive model is kept for spikes, protocols and performance work.

## Quick start

**1. Install** (inside Claude Code):

```text
/plugin marketplace add macakdev/Groovio-Delivery
/plugin install groovio-delivery@groovio
```

Or from a shell, for one project only: `claude plugin marketplace add macakdev/Groovio-Delivery`, then `claude plugin install groovio-delivery@groovio --scope project`.

Restart the session so the hooks load. Third-party marketplaces do not auto-update by default: run `/plugin marketplace update groovio` to get a new version, or turn auto-update on for it in `/plugin`.

**2. Set up your repo:**

```text
/groovio-delivery:init
```

Init asks up to four things:

- **the language** everything works in (English, Slovak, or any other),
- **where your product doc lives**: a Markdown folder in the repo, or a Claude Doc,
- whether you want a **Design canvas** now, later or not at all,
- your **check command**, if it can't detect it.

It then detects your stack (Make, npm/pnpm/yarn/bun, Go, Cargo, pytest, Xcode, Godot), writes the config and a doc skeleton, verifies the heavy-command gate, and commits.

**3. Ship:**

```text
> Add export to PDF, with the file named after the document.
> what's next?                                ← /route
> /groovio-delivery:ship-change next          ← one change, end to end
> /groovio-delivery:readiness                 ← settle every question of a wave now, see its cost
> /groovio-delivery:ship-wave --parallel 3    ← every ready change, three at a time
```

**Starting a new product?** `/groovio-delivery:genesis` takes it from an idea to a planned first phase: it researches, writes the doc and closes the architecture decisions before anything is planned or built, then makes the skeleton, plans the phase from the doc and forecasts the cost of building it.

**Requirements:** Claude Code, `git`, `python3` (standard library only), `bash`, `jq` and the [OpenSpec CLI](https://github.com/Fission-AI/OpenSpec) 2.0 or newer. Tested on macOS; Linux is untested and contributions are welcome. For a Claude Doc you also need the Claude Docs connector.

## How it works

```mermaid
flowchart LR
    Doc["Product doc<br/>(Markdown folder or Claude Doc)<br/>Requirements · Decisions · Tracker · Briefs · Inbox"]
    Route["/route<br/>ready · blocked · critical path"]
    Doc -- mirror --> Route
    Route --> Wave
    subgraph Wave["/ship-wave --parallel N"]
        direction TB
        W1["worker: change A<br/>own worktree + context pack"]
        W2["worker: change B"]
        W3["worker: change C"]
    end
    Wave --> Int["Integrator (one change at a time)<br/>rebase → full checks in a slot →<br/>evidence + fresh reviewer → archive → merge"]
    Int -- doc-push --> Doc
```

- **The doc holds the intent, the repo does the work.** Requirements with acceptance criteria, decisions (ADRs), the Tracker of changes and one brief per change live in the product doc. A change is an [OpenSpec](https://github.com/Fission-AI/OpenSpec) change in the repo: proposal, design, tasks and spec deltas.
- **Scripts parse, the model decides.** Deterministic work is done by stdlib-only Python and bash scripts in `scripts/`, never by the model reading tables. That includes parsing the doc, routing, building context packs, writing doc cells, the self-check and locks.
- **Fresh contexts.** Each change is built by `ship-worker` subagents in their own worktree from a 5–9 kB context pack. Waves never grow one giant context.
- **One writer.** Only the integrator touches the doc, the base branch and `CLAUDE.md`. Workers never rebase, merge, archive or touch the doc, and a hook keeps their writes inside their worktree.
- **Gates, not chatter.** The run stops only at the gates your project's Protocol defines: scope can't be met, a new dependency, real data or accounts, something outside the repo, privacy, stuck after three attempts, a missing design. Everything else goes on, and the agent's own decisions are written down for you to review.

## Lanes

Every lane is a skill. Type its name, or just say what you want: "what's next?" starts `route`, "ship add-export" starts `ship-change`, "just fix the typo" starts `fix`. Lanes that change something irreversible (`release`, `ship-wave`, `doc-migrate`) run only when you ask for them explicitly.

| Lane | What it does |
|---|---|
| `/groovio-delivery:init` | Sets up a project: language, doc backend, stack detection, `ship:` block, doc skeleton, heavy-command gate. |
| `/groovio-delivery:genesis [--no-market] [--from <file>]` | A new product from an idea to a first phase ready to build: four researchers in parallel (market, scope, architecture, design), a fresh critic, one checkpoint with you, the doc and its decisions committed, an architecture gate, the skeleton and its check, a planner that cuts the phase from the doc into changes with briefs, a forecast, then `readiness`. |
| `/groovio-delivery:route [--parallel N] [<id>]` | Read-only: what is ready, what waits on a decision, a brief, a design or a dependency; the critical path; a parallel wave; Inbox drift. |
| `/groovio-delivery:readiness [<id> …]` | Before a wave: every gap a worker would stop on (briefs, sizes, decisions, boards, likely gates), settled with you in one sitting and written into the briefs as pre-answers, plus what the wave will cost. |
| `/groovio-delivery:ship-change <id \| R-NNN \| IN-NNN \| next \| all \| text>` | One change from nothing to merged, inline: preflight, propose from the brief, self-check, apply, verify, evidence and review, archive, local fast-forward. Never pushes. |
| `/groovio-delivery:ship-wave [--parallel N] [--until-empty] [--dry-run] [<id> …]` | Ready changes side by side: a fresh worker per change in its own worktree, integrated one at a time on the base branch. |
| `/groovio-delivery:fix <what>` | A quick fix on the base branch with checks, no OpenSpec; recorded through commit trailers. |
| `/groovio-delivery:design <board \| IN-NNN \| change \| text> [--variants N] \| ahead` | Design variants on a Design canvas, your pick, the winner promoted (needs a canvas, with either doc backend). |
| `/groovio-delivery:decide [IN-NNN …] [--list]` | Everything that waits on your decision, on one page in your browser, most blocking first: click A, B or C or write your own answer, press OK, and the answers are written and the unblocked work named. |
| `/groovio-delivery:verify [IN-NNN …] [--list] [--install]` | The checks only you can do (a device, playing it, real data), agreed before the build and asked after archive. |
| `/groovio-delivery:release [--site-only] [--notes-only] [<note>]` | Release notes from the changes and fixes since the last build, your release command, one Releases row. |
| `/groovio-delivery:doc-pull` / `doc-push` | Sync: what changed in the doc since last time / write the delivery state back (silent, automatic after archive). |
| `/groovio-delivery:upgrade` | Brings a project in step with a newer plugin version. |
| `/groovio-delivery:business-analyst` | A business analyst for an existing product: feature inventory, a demand map from public evidence, verdicts per feature, pricing. A fresh critic reviews it, and its proposals reach code only through `/decide`. |
| `/groovio-delivery:delivery-retro` | Measures your sessions and git (cost, failures, gates, cycle times) and writes a retro report. |
| `/groovio-delivery:doc-migrate` | One-time migration of an old Claude Doc schema. Only you start it. |

## Works in your language

`init` asks which language the project works in. That one choice drives everything:

- the conversation with you,
- the product doc's tabs, columns and values (`Tracker` / `Stav` / `archivované` in Slovak, `Tracker` / `Status` / `archived` in English),
- the OpenSpec artifacts,
- the router's report.

English and Slovak are built in (`locale/en.json`, `locale/sk.json`). For any other language, `init` translates the English locale into `.claude/groovio-locale.json` in your project, and `scripts/language.py check` makes sure the translation keeps every key, every placeholder and distinct values. The scripts themselves work with language-neutral keys, so a doc in German routes exactly like a doc in English.

## Your doc, your way

| | Markdown folder (default) | Claude Doc |
|---|---|---|
| `CLAUDE.md` | `Product doc: product/` | `Product doc: https://claude.ai/…` |
| Where | One file per tab in the repo (`00-Map.md`, `05.2-Tracker.md`, …), versioned with the code | A shared doc on claude.ai with tabs, comments and a Design canvas |
| Reading | Scripts read the files directly | Tabs are exported as Markdown. A hook stores them and returns one line to the context |
| Writing | `doc-ops.py` writes cells and rows into the files, and the integrator commits them | `doc-ops.py` prints the exact connector call |
| Needs | Nothing | The Claude Docs connector |

Both use the same structure, described by the [`project-docs`](skills/project-docs/SKILL.md) skill:

- **Map**: the Inbox of incoming changes and decisions.
- **Product**
- **Requirements**: `R-NNN` with acceptance criteria.
- **Architecture › Decisions**: `AD-NN`.
- **Design**
- **Delivery**: Protocol with the gates, Tracker, Briefs.
- **Roadmap**, **Knowledge** and **Journal** (with Releases).

## Built for a shared machine

Parallel agents are only useful while your computer keeps up:

- **Check slots** (`scripts/ship-lock.sh`) live in the git common dir, so every worktree and every session of the repo shares them. `ship.slots` heavy commands run at once, and an exclusive step waits for the machine to itself. Each command gets `SHIP_SLOT` (for its port) and `SHIP_CPUS` (for its worker count).
- **The heavy-command gate** (`heavy-gate.py`, a PreToolUse hook) refuses any command that matches `ship.heavy` and is not run through a slot. It names the wrapped form instead, so ad-hoc runs queue too.
- **The reaper** (`ship-reap.sh`) finds servers and browsers a dead worker left behind, by working directory and command line (no process groups, which Claude Code's sandbox refuses).
- **The worktree gate** (`worktree-gate.py`) keeps a worker's writes, `cd` and `git` inside its own worktree and context pack, away from the main checkout and from the other changes, and refuses the integrator's steps (`push`, `merge`, `rebase`, `openspec archive`).
- **The clean-up** (`ship-clean.sh`) deletes the context pack of an archived change and nothing else: an open change, an unknown id or a path is refused.

## Seen before archived

`change-check.py --final` refuses to let a change be archived while:

- a task is unticked or a gate is still open,
- a line of a visible change says something was "not run",
- a **visible** change has no screenshots that exist, each with a description of what it shows,
- a change that needs a review has no `review.json` with `pass`.

A change is visible when it names boards, touches `ship.ui.paths`, or says it has no board. Changes that remove or shrink tests, touch check scripts or touch sensitive files (auth, secrets, payments, entitlements, `ship.review.paths`) need a review. The `ship-reviewer` agent runs in a fresh context. It reopens every candidate blocker and tries to disprove it before writing it down, because a false blocker costs a whole fix round.

## Know what it costs: before, during and after

- **Before** (`scripts/forecast.py estimate`): every planned change gets a forecast in dollars at API price and in tokens. It comes from the brief's Size line (S, M, L), the model and whether the change is visible. Until a project has its own history, the priors come from measured changes (60 built by Sonnet workers). After 5 archived changes per bucket (this project's, or pooled from your other projects), the project's own data replaces the priors. A wave's forecast adds the range, the critical path, the rounds and the 5-hour windows at your budget.
- **Which model** (`forecast.py model`): Sonnet by default. The heavy model goes only to spikes, protocols, file formats, journals and performance budgets, or to whatever you write into the Tracker's `Model` cell. "It's big" is never a reason: an Opus worker cost about 3.5 times a Sonnet one.
- **During:** with `ship.budget: 150` the integrator runs `usage.py --window --budget 150` before every spawn and starts nothing new at the budget. `/readiness` shows how many such windows the wave needs and agrees the 5-hour cap for that wave with you up front.
- **After** (`forecast.py actual`): before archive, every change gets a `## Cost` section in its `design.md`: the frozen forecast, what its workers and reviewer really cost (`usage.py --change`), and whether that fell inside the forecast's range. Above double or below half of the forecast the lane names a category (scope, rework, gate, restart, context, model, estimate, env) and the reason. The Shipped block and the Tracker's `Actual` column show it. `forecast.py calibrate` and `/delivery-retro` turn the reasons into lessons.

## Configuration

`init` writes a `ship:` block into `openspec/config.yaml`. The full set of keys:

```yaml
ship:
  base: main                       # required: the branch changes merge into
  branch: change/<change-id>       # required: the change branch, <change-id> substituted
  doc_state: .claude/doc-state.json   # required: the sync state file (committed)
  ci: make ci                      # required: the full check, before archive
  lang: en                         # the project's language (init writes it); a locale in locale/ or .claude/groovio-locale.json
  ci_task: make test-fast          # optional: fast, parallel-safe check run before a task is ticked
  ci_exclusive: true               # optional: ci has timing suites; never two at once
  env_error: "Timed out while enabling automation"   # optional: regex; output meaning the machine is not ready
  ui:                              # optional: UI checks whose screenshots the agent looks at
    run: make ui-smoke
    screenshots: out/ui-smoke
    paths: [Sources/UI/*, App/Views/*]   # source files that are UI: touching them makes a change visible
    scope: UITests/*SmokeTests.swift     # workers run only the matching files their change touched …
    scope_env: SMOKE                     # … passed in this variable; the integrator runs it all
    retry: make ui-smoke-failed          # the second run of a red ui step
    exclusive: true                      # the ui step needs the machine alone
  bench: make bench                # optional: for performance targets
  hooks:                           # optional: commands tied to a kind of task
    - when: once per change, after the last task and before archive
      run: make ui-flows
      exclusive: true              # one at a time, run by the integrator in a wave
      focus: true                  # takes keyboard/mouse/screen: you are asked once (now / later / skip)
  docs:                            # optional: product documentation kept with the code
    check: make docs
    dir: Website/docs
  release:                         # optional: /release
    run: make deploy
    site: make deploy-site         # publishes without a new build (--site-only)
    notes: release-notes.html
    notes_format: html             # html | markdown | text
    tag: build-*
  design:                          # optional: /design
    render: make render-board      # renders a variant so the agent can look at it
  parallel: 2                      # /ship-wave workers at once (default 2), a ceiling
  slots: 1                         # heavy checks at once across all worktrees and sessions (default 1)
  heavy: 'make (ci|ui-smoke|bench)|xcodebuild test'   # regex; such a command outside a slot is refused
  device: make install-device      # optional: installs the build where you try it (/verify)
  review:
    paths: [Sources/Auth/*, '*.entitlements']   # a change touching these always gets a reviewer
  review_limit: 8                  # open review + verify rows at which a wave stops starting changes
  budget: 150                      # USD at API price per 5 hours; no worker is spawned past it
  models:
    default: sonnet
    heavy: opus                    # only spikes, protocols, file formats, journals, perf budgets
    review: opus                   # the reviewer; default: the session's model
    integrator: sonnet             # optional: a wave stops before claiming when the session runs another model
  fresh_session: true              # optional: one wave per session, then /clear
  forecast:
    variance: 100                  # %: above double or below half a change's ## Cost names a category and a reason
  claude_md_budget: 12000          # bytes; CLAUDE.md never grows past it
  plugin: 1.3.0                    # written by init and /upgrade
```

`CLAUDE.md` holds the doc link (`Product doc:` with a folder or a URL, and optionally `Design canvas:`). `.gitignore` gets `.claude/.doc-push-pending`, `.claude/worktrees/` and `.claude/ship/`. The router's mirror lives inside the git directory and never needs ignoring.

## Automatic mode (hooks)

The doc hooks act only in a project whose `CLAUDE.md` has a `Product doc:` line. The heavy-command gate acts wherever `ship.heavy` is set, and the worktree gate inside any `ship-worker`.

| Hook | Script | What it does |
|---|---|---|
| SessionStart | `session-start.sh` | Tells the session the project's language and doc backend, the unsynced commits, the decisions and verifications waiting on you, the router's first lines, workers left running, a `CLAUDE.md` over budget, and first of all whether the project is behind the plugin. |
| PreToolUse (Bash) | `heavy-gate.py` | Refuses a `ship.heavy` command outside a check slot and names the wrapped form. |
| PreToolUse (writes, Bash) | `worktree-gate.py` | Inside a `ship-worker` only: refuses writes, `cd` and `git` outside its own worktree and pack, and `git push`, `merge`, `rebase` and `openspec archive`. |
| PostToolUse (Bash) | `mark-archive.sh` | After a command that archived a change, marks a doc push as pending. |
| PostToolUse (Docs export) | `doc-snapshot.py hook` | Claude Doc only: stores an exported tab as Markdown and returns one line instead of the whole tab. |
| Stop | `stop-doc-push.sh` | With a push pending, keeps Claude going once for a silent `/doc-push`. |

## Compared with

groovio-delivery is opinionated and local. Use it next to these tools, not instead of them:

| | Spec Kit / OpenSpec / BMAD | claude-squad, Conductor, … | Cloud agents (Codex, Copilot agent, …) | **groovio-delivery** |
|---|---|---|---|---|
| Spec and change format | ✅ their own | – | – | ✅ uses OpenSpec |
| Decides what is ready next | – | – | – | ✅ router with dependencies, decisions, designs |
| Parallel worktrees | – | ✅ UI over worktrees | ✅ cloud VMs | ✅ |
| Integrates (rebase, checks, merge) | – | – | – (stops at a PR) | ✅ one change at a time |
| Keeps a shared machine usable | – | – | n/a | ✅ slots, gate, reaper |
| Evidence and independent review before archive | – | – | partly | ✅ |
| Cost per change, budget before spawn | – | – | per account | ✅ |
| Living product doc, written back | – | – | – | ✅ Markdown or Claude Doc |

## Known limitations

- **macOS first.** Tested on macOS with `/bin/bash` 3.2 and BSD tools. Linux is untested.
- **1.0 is new in public.** The procedures have run for weeks in private, in Slovak, on Claude Docs. The English skills, `/init` and the Markdown doc are covered by script tests but have not yet run end to end with a model. Reports are very welcome.
- **Markdown doc, inline gate.** When `/ship-change` stops at a gate, the Tracker's `waiting at gate` state is committed on the change branch (with the work in progress), not on the base, so the base still shows `in progress` until the change is integrated.
- **Markdown doc, `/verify`** commits its doc edits on the base branch without first checking that the checkout is on the base and clean.
- **Claude Doc, newest-first rows.** `doc-ops.py row --top` works only for a Markdown doc. In a Claude Doc a newest-first row (Journal › Releases) is written as `doc-sync › references/docs-ops.md` shows.
- **`/design`** needs a Design canvas on claude.ai. Without one, boards are image files referenced from Design › Screens.

## FAQ

**Do I need a Claude Doc or claude.ai?**
No. The default is a Markdown folder in your repo. A Claude Doc adds comments and a Design canvas for `/design`.

**Does it push or open PRs?**
Never. It merges into your local base branch with a fast-forward. Pushing is yours.

**Does it work with my stack?**
Anything with a command line check works. `init` detects Make, npm/pnpm/yarn/bun, Go, Cargo, pytest, Xcode and Godot, and asks when it can't tell.

**How much does a wave cost?**
Ask before you run it: `/readiness` prints the forecast of the wave (dollars at API price, tokens, range, 5-hour windows). Measured on 60 changes built by Sonnet workers, a change cost $1.41 at p25, $2.38 at the median and $3.43 at p75. Workers default to Sonnet, and Opus is used only where the router's narrow rule says it pays. After the wave, `forecast.py calibrate` shows how far off the forecasts were, and your own numbers replace the priors.

**What if a worker dies or the session restarts?**
Every worker keeps a `report.json`. SessionStart lists the ones left running, and `/ship-wave` resumes them. A worker that had only proposed gets a fresh apply worker.

**Can I use only parts of it?**
Yes. `/route` and `/ship-change` work without ever running a wave, and the check slots and heavy-command gate work in any project that sets `ship.heavy`.

**Why "lanes"?**
Each one is a fixed procedure for one kind of work. You pick the lane, and the lane knows the steps.

## Development

```sh
python3 -I tests/all.py                 # all seven test files side by side, about half a minute
python3 -I tests/test_route.py          # router
python3 -I tests/test_heavy_gate.py     # heavy-command and worktree gates
python3 -I tests/test_project_check.py  # is a project up to date
python3 -I tests/test_doc_scripts.py    # snapshot, mirror, pack, doc-ops, preflight, change-check, init, languages, Markdown doc, decision page
python3 -I tests/test_usage.py          # cost per change
python3 -I tests/test_wiki.py           # the wiki covers every skill, agent, script, hook and key
tests/test-hooks.sh                     # hooks, check slots, reaper
claude plugin validate .
```

`evals/` holds model-level checks: routing phrases that must and must not start a lane, and lane procedures, built on `claude plugin eval`. They cost real money; see `evals/README.md`.

The [wiki](wiki/README.md) documents every lane, agent, script, hook and `ship:` key in depth. See [CONTRIBUTING.md](CONTRIBUTING.md) for how the repo is organised and what a change must keep consistent, and [CHANGELOG.md](CHANGELOG.md) for the history.

## License

[MIT](LICENSE). Built on [OpenSpec](https://github.com/Fission-AI/OpenSpec) and [Claude Code](https://claude.com/claude-code); not affiliated with Anthropic.
