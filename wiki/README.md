# Groovio Delivery wiki

> The user documentation of the groovio-delivery plugin: what every lane, agent, script, hook and setting does, and how they fit together.

The [README](../README.md) is the short tour. This wiki is the reference behind it. Every skill, agent and script of the plugin has its own page, and a test ([`tests/test_wiki.py`](../tests/test_wiki.py)) fails when one is missing.

## Start here

| Page | Read it when |
|---|---|
| [Getting started](getting-started.md) | You install the plugin and ship your first change, or define a new product from an idea |
| [How it works](how-it-works.md) | You want the whole picture: doc, router, lanes, workers, integrator |
| [Product doc](product-doc.md) | You write requirements, briefs and decisions, or wonder what a Tracker state means |
| [Glossary](glossary.md) | A word in a report means nothing to you |
| [Troubleshooting](troubleshooting.md) | Something stopped and you don't know why |

## Concepts

| Page | What it covers |
|---|---|
| [How it works](how-it-works.md) | The delivery line from a sentence to a merged change, lanes and routing, waves, one writer |
| [Product doc](product-doc.md) | The nine tabs, both backends (Markdown folder, Claude Doc), IDs, the Inbox, the Tracker, briefs |
| [Gates, evidence and review](gates-and-review.md) | When a run stops and asks you, what must hold before archive, verification levels V1–V4 |
| [A shared machine](shared-machine.md) | Check slots, the heavy-command gate, the worktree gate, the reaper |
| [Languages](languages.md) | Working in English, Slovak or any other language; keys and labels |
| [Cost](cost.md) | What a change costs, the forecast before it is built and the actual cost after, calibration, `ship.budget`, the model router |

## Reference

| Page | What it covers |
|---|---|
| [Skills](skills/README.md) | Every lane and reference skill, one page each |
| [Agents](agents/README.md) | `ship-worker`, `ship-reviewer`, `ba-critic`, `readiness-auditor`, and the six `genesis-*` agents |
| [Scripts](scripts/README.md) | Every script in `scripts/`, its options and output |
| [Hooks](hooks.md) | The automatic mode: what runs at session start, around tool calls and at stop |
| [Configuration](configuration.md) | Every `ship:` key, the `CLAUDE.md` lines, `.gitignore` |
| [Files the plugin keeps](files.md) | Everything the plugin writes in your project and in the git directory |
| [Evals and tests](evals-and-tests.md) | How the plugin itself is tested |

## Conventions in this wiki

- Lanes are written as you type them: `/groovio-delivery:ship-change`. Most also start from a plain sentence such as "what's next?".
- `ship.<key>` is a key of the `ship:` block in your project's `openspec/config.yaml`.
- Tab, column and value names are the English labels. A project in another language sees its own words for the same things ([Languages](languages.md)).
- `<git common dir>` is the directory `git rev-parse --git-common-dir` prints: the `.git` folder of the main checkout, shared by every worktree.
