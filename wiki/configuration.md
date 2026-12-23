# Configuration

> A project is configured in three places: the `ship:` block in `openspec/config.yaml`, two lines in `CLAUDE.md`, and a few `.gitignore` lines. [`init`](skills/init.md) writes all of them; [`upgrade`](skills/upgrade.md) adds what a newer plugin version needs.

Gates are never configuration: they live in the doc's Delivery › Protocol ([Gates, evidence and review](gates-and-review.md)).

## `CLAUDE.md`

| Line | Meaning |
|---|---|
| `Product doc: product/` | The product doc is a Markdown folder in the repo |
| `Product doc: https://claude.ai/…` | The product doc is a Claude Doc |
| `Design canvas: https://claude.ai/…` | Optional: the Design canvas for boards and [`design`](skills/design.md) |

Without a `Product doc:` line every lane stops and the doc hooks do nothing; the two gates still act ([Hooks](hooks.md)). See [Product doc](product-doc.md).

## `.gitignore`

```
.claude/.doc-push-pending
.claude/worktrees/
.claude/ship/
```

[`wave-preflight.sh`](scripts/wave-preflight.md) stops a wave when `.claude/worktrees/` or `.claude/ship/` is missing; [`project-check.py`](scripts/project-check.md) reports any missing line as outdated, and `upgrade` adds it. The router's mirror and the doc snapshot live inside the git directory and need no line. See [Files the plugin keeps](files.md).

## The `ship:` block

```yaml
ship:
  base: main
  branch: change/<change-id>
  doc_state: .claude/doc-state.json
  ci: make ci
  lang: en
```

The four keys `base`, `branch`, `doc_state` and `ci` are required: [`preflight.py`](scripts/preflight.md) stops every lane without them. Everything else is optional.

### Required

| Key | Meaning |
|---|---|
| `base` | The branch changes merge into, by fast-forward |
| `branch` | The change branch; `<change-id>` is substituted |
| `doc_state` | The sync state file, committed (usually `.claude/doc-state.json`) |
| `ci` | The full check, run before archive |

### Language and version

| Key | Meaning |
|---|---|
| `lang` | The project's language (`en`, `sk`, or a code with a `.claude/groovio-locale.json`). Default `en`; a project from before 1.0 without it is read as `sk`. See [Languages](languages.md). |
| `plugin` | The plugin version the config was last set up or upgraded to. Written by `init` and `upgrade`; [`project-check.py`](scripts/project-check.md) compares it with the running plugin. |

### Checks

| Key | Meaning |
|---|---|
| `ci_task` | A fast, parallel-safe check run before a task is ticked. Without it, workers run the tests of what they touched. |
| `ci_exclusive` | `true` when `ci` has timing suites: never two at once |
| `env_error` | A regex of output that means the machine is not ready (a permission dialog, a locked screen). Such a step is `env`, never retried; you have to act. |
| `bench` | The benchmark command for performance targets. Always runs alone. |
| `ui` | UI checks whose screenshots the agent looks at (below) |
| `hooks` | Commands tied to a kind of task (below) |
| `docs` | Product documentation kept with the code (below) |

`ui`:

| Key | Meaning |
|---|---|
| `ui.run` | The UI check command |
| `ui.screenshots` | Where it leaves its screenshots |
| `ui.paths` | Source files that are UI: touching them makes a change visible |
| `ui.scope` | A glob of UI test files: workers run only the ones their change touched … |
| `ui.scope_env` | … passed to the command in this variable. The integrator runs them all. |
| `ui.retry` | The command for the second run of a red UI step, e.g. only the failed tests |
| `ui.exclusive` | `true` when the UI step needs the machine alone |

`hooks` is a list. Each entry:

| Key | Meaning |
|---|---|
| `when` | When it runs, in words, e.g. "once per change, after the last task and before archive" |
| `run` | The command |
| `exclusive` | `true`: one at a time; in a wave the integrator runs it |
| `focus` | `true`: it takes the keyboard, mouse or screen; you are asked once (now, later or skip) |
| `scope`, `scope_env` | Like `ui.scope`: run only for the files the change touched |

`docs`:

| Key | Meaning |
|---|---|
| `docs.check` | The command that checks the documentation |
| `docs.dir` | Where it lives; a change with visible behaviour updates its page there |

### The shared machine

| Key | Meaning |
|---|---|
| `parallel` | Workers at once in [`ship-wave`](skills/ship-wave.md). Default 2. A ceiling: a larger `--parallel` is clamped to it. |
| `slots` | Heavy checks at once across every worktree and session. Default 1. |
| `heavy` | A regex of heavy commands; such a command outside a slot is refused by [`heavy-gate.py`](scripts/heavy-gate.md). Without it the gate does nothing. |

See [A shared machine](shared-machine.md).

### Review and verification

| Key | Meaning |
|---|---|
| `review` | Review settings (below) |
| `review.paths` | Globs of files that always get a reviewer when a change touches them |
| `review_limit` | Open `review` and `verify` Inbox rows at which a wave stops starting changes. Default 8. |
| `device` | A command that installs or opens the current build where you verify it (a phone, a simulator, a local URL); used by [`verify`](skills/verify.md) and by "verify before archive" |

### Models and cost

| Key | Meaning |
|---|---|
| `models` | Worker and reviewer models (below) |
| `models.default` | The worker model. Default `sonnet`. |
| `models.heavy` | The model for a `spike-*` change and for a brief whose Size line carries the tag `spike`, `protocol`, `format`, `journal` or `performance`. Default `opus`. |
| `models.review` | The reviewer's model. Default: the session's model; `opus` when `models.integrator` is set. |
| `models.integrator` | The model a wave's integrator (your session) should run on. When the session runs another one, `/ship-wave` says so and stops before it claims anything; you switch with `/model`. Optional, not set by default. |
| `fresh_session` | `true`: one wave per session, also with `--until-empty`. After the claimed wave is integrated the run ends with `/clear` and the command that continues. Optional, off by default. |
| `budget` | USD at API price per 5 hours, across the account. No worker is spawned past it. |
| `forecast` | Settings of the cost forecast (below) |
| `forecast.variance` | Percent. How far a change's actual cost may differ from its frozen forecast before the archive needs a category and one sentence of reason in its `## Cost` section. The same factor both ways: 100 means above double or below half. Default 100 (30 until 1.2). |

The model a worker gets is picked by the router, [`forecast.py`](scripts/forecast.md) `model`: the Tracker's `Model` cell when you filled it, else `models.heavy` for a `spike-*` change or a brief whose Size line carries one of the tags `spike`, `protocol`, `format`, `journal`, `performance`, else `models.default`. See [Cost](cost.md).

### Release

| Key | Meaning |
|---|---|
| `release` | Settings of [`release`](skills/release.md); without them the lane stops |
| `release.run` | Required. Builds and publishes; may tag the build itself. |
| `release.site` | Publishes without a new build (`--site-only`) |
| `release.notes` | The file the run reads the what's-new text from |
| `release.notes_format` | `html`, `markdown` or `text` (default `text`) |
| `release.tag` | Required. The tag pattern that marks previous releases, e.g. `build-*` |

### Design

| Key | Meaning |
|---|---|
| `design` | Settings of [`design`](skills/design.md) |
| `design.render` | A command that renders a variant so the agent can look at it before showing it to you |

### `CLAUDE.md` size

| Key | Meaning |
|---|---|
| `claude_md_budget` | Bytes. A change never grows `CLAUDE.md` past it: knowledge about one change moves into its spec. SessionStart warns when `CLAUDE.md` is over it or close. |

## A full example

```yaml
ship:
  base: main
  branch: change/<change-id>
  doc_state: .claude/doc-state.json
  ci: make ci
  lang: en
  ci_task: make test-fast
  ci_exclusive: true
  env_error: "Timed out while enabling automation"
  ui:
    run: make ui-smoke
    screenshots: out/ui-smoke
    paths: [Sources/UI/*, App/Views/*]
    scope: UITests/*SmokeTests.swift
    scope_env: SMOKE
    retry: make ui-smoke-failed
    exclusive: true
  bench: make bench
  hooks:
    - when: once per change, after the last task and before archive
      run: make ui-flows
      exclusive: true
      focus: true
  docs:
    check: make docs
    dir: Website/docs
  release:
    run: make deploy
    site: make deploy-site
    notes: release-notes.html
    notes_format: html
    tag: build-*
  design:
    render: make render-board
  parallel: 2
  slots: 1
  heavy: 'make (ci|ui-smoke|bench)|xcodebuild test'
  device: make install-device
  review:
    paths: [Sources/Auth/*, '*.entitlements']
  review_limit: 8
  budget: 150
  forecast:
    variance: 100
  models:
    default: sonnet
    heavy: opus
    review: opus
    integrator: sonnet           # optional
  fresh_session: true            # optional
  claude_md_budget: 12000
  plugin: <the plugin version>   # written by init and upgrade
```

Comments after a value are fine. A few bash hooks still read single keys (`doc_state`, `claude_md_budget`) with simple patterns, so keep one key per line as above. Check the heavy-command gate against your real commands with `python3 -I <plugin root>/scripts/heavy-gate.py --test '<command>'`.

## Keys that were removed

A version that removes or renames a key lists it in `DEPRECATED` in [`project-check.py`](scripts/project-check.md), and [`upgrade`](skills/upgrade.md) migrates it.
