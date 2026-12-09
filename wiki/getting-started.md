# Getting started

> Install the plugin, set up a project with `/groovio-delivery:init`, capture a feature, and ship it: one change first, then a wave.

## Requirements

- Claude Code
- `git`, `python3` (standard library only), `bash`, `jq`
- The [OpenSpec CLI](https://github.com/Fission-AI/OpenSpec) 2.0 or newer (`npm install -g @fission-ai/openspec`)
- For a Claude Doc: the Claude Docs connector. A Markdown doc needs nothing more.

Tested on macOS. Linux is untested.

## 1. Install

Inside Claude Code:

```text
/plugin marketplace add macakdev/Groovio-Delivery
/plugin install groovio-delivery@groovio
```

For one project only, from a shell: `claude plugin marketplace add macakdev/Groovio-Delivery`, then `claude plugin install groovio-delivery@groovio --scope project`.

Restart the session so the hooks load. Third-party marketplaces do not update on their own by default: run `/plugin marketplace update groovio` for a new version, or turn auto-update on in `/plugin`.

## 2. Set up the project

```text
/groovio-delivery:init
```

[`init`](skills/init.md) looks at the repo, then asks in one message:

- the **language** everything works in ([Languages](languages.md));
- where the **product doc** lives: a Markdown folder in the repo (default `product/`) or a Claude Doc ([Product doc](product-doc.md));
- whether you want a **Design canvas** now, later or never;
- your **check command**, only when it cannot tell.

It detects the stack (Make, npm/pnpm/yarn/bun, Go, Cargo, pytest, Xcode, Godot), writes the `ship:` block, the `CLAUDE.md` lines, the `.gitignore` lines and the doc skeleton, checks the heavy-command gate against your real commands, and makes one local commit. It never overwrites an existing setup; a project already set up gets [`upgrade`](skills/upgrade.md) instead.

Have a look at `openspec/config.yaml` afterwards. Every key is explained in [Configuration](configuration.md).

## 3. Capture a feature

Say what you want, in chat:

```text
> Add export to PDF, with the file named after the document.
```

The doc gets a requirement with acceptance criteria, a brief, a Tracker row in state `proposed` and an Inbox row. No code yet. Read the brief: it is what the builder will build, and the place to correct scope before anything is written.

## 4. See what is ready

```text
> what's next?
```

[`route`](skills/route.md) prints what is ready, what waits on you, and what waits on a brief, a design or another change. Something waiting on you → [`/groovio-delivery:decide`](skills/decide.md).

## 5. Ship one change

```text
> /groovio-delivery:ship-change next
```

[`ship-change`](skills/ship-change.md) takes the first ready change and runs it end to end in this session: the OpenSpec proposal from the brief, a self-check, the tasks, the checks, evidence and a review when you can see the result, archive, and a fast-forward into your base branch. It stops only at a gate your Protocol defines ([Gates, evidence and review](gates-and-review.md)). It never pushes.

Add `--dry-run` to see what would run without running it.

## 6. Ship a wave

Once single changes go through cleanly:

```text
> /groovio-delivery:ship-wave --parallel 3
```

[`ship-wave`](skills/ship-wave.md) builds every ready change, N at a time, each by fresh workers in its own git worktree, and integrates them one at a time. Heavy checks queue for check slots so the machine stays usable ([A shared machine](shared-machine.md)). Set `ship.slots` and `ship.heavy` first; `init` proposes both.

## 7. After the build

- [`/groovio-delivery:verify`](skills/verify.md): the checks only you can do, on a device or with real data.
- [`/groovio-delivery:release`](skills/release.md): release notes, your release command, one Journal row.
- [`/groovio-delivery:delivery-retro`](skills/delivery-retro.md): how delivery went, with numbers. Every two weeks is a good rhythm.
- `python3 -I scripts/usage.py` (in the plugin) after your first wave, then set `ship.budget` ([Cost](cost.md)).

## Updating the plugin

After an update, [`project-check.py`](scripts/project-check.md) tells each session whether the project is behind. A minor version may ask you to run `/groovio-delivery:upgrade` in each project; a patch never does. Restart running sessions after an update: skills and hooks load at session start.
