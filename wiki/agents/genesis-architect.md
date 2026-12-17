# genesis-architect

> Decides how a new product is built so that AI workers can build it change by change, each change checked by one command: two or three stacks with a recommendation, the first phase's architecture, candidate decisions, how the skeleton is made and the `ship:` checks it brings, and the risks that need a spike. Writes `architecture.md`.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 4, in one message with the three other researchers |
| Model | `sonnet` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `Bash`, `WebSearch`, `WebFetch`, `Write` |
| Gets | `intake` (`intake.md`: the idea, platforms, constraints, required or ruled-out technology, what exists), `out` (where to write `architecture.md`), `lang`, `repo` (may be empty; read only) |
| Writes | Only `architecture.md` at `out`, in the genesis run folder inside the git directory |
| Source | [`agents/genesis-architect.md`](../../agents/genesis-architect.md) |

## Why a separate agent

A stack chosen for taste can leave a project whose changes nobody can check without a person. This agent judges a stack by what a wave needs: a full check that is green on the bare skeleton, a fast check, screenshots without a person, and changes that can be built side by side without editing the same files. It works in parallel with the market, scope and design researchers, from the intake only.

## What it does

It reads only: it never installs, generates or builds anything. Library facts (versions, APIs, limits) come from the library's current documentation, a docs tool of the session or the web, never from memory, and are cited.

1. **Constraints first.** Platforms, required or excluded technology, offline or online, personal data, the user's existing stacks and templates. A skill the session lists for starting a new project of this kind counts as a template.
2. **Two or three stacks**, each with what it is, why it fits, what it costs to carry (dependencies, platform risk, build time), how testable it is headless (unit tests, UI tests, screenshots without a person), and what the user already knows of it. One recommendation, and what would change it.
3. **The first phase's architecture.** Layers or modules, the data model and where it lives, the main flows, integrations (each external service with what it needs: an account, a key, a sandbox), and how a change touches it so changes can be built side by side.
4. **Candidate decisions** as `AD? <title> — decision — why — the alternative not taken — blocks`, `accepted` when the intake settles it, else `proposed`. **Blocks** is what waits on it: `stack`, `skeleton`, `data` or `testing` for a structural decision (the lane closes these at its architecture gate, before the skeleton and the plan), the requirements it holds back, or the spike that will decide it. A structural decision always comes with a recommendation you can accept now. Prices, accounts and legal terms are never decided here: they are questions for the user.
5. **The skeleton.** Exactly how it is made (the template skill by name, or the generator command), whether it must create its own folder, and what it gives: the project layout, the full check (`ship.ci`: build and every test, green on the bare skeleton), a fast check (`ship.ci_task`), a screenshot or scenario run for visible changes (`ship.ui.run` and where its images go), the release command if there is one, and the heavy-command regex (`ship.heavy`: builds and full test runs, never lint or installs). Never a placeholder command: what the skeleton does not bring is named as a task for the first change.
6. **Risks that need a spike.** An API nobody has tried, a performance target, a file format or protocol. Each becomes a `spike-…` change of its own, which the model router puts on `ship.models.heavy` ([Cost](../cost.md)).

## Boundaries

- Read only, except `out`. No install, no generator run, no build: the lane makes the skeleton after the user picks the stack at the checkpoint (genesis step 8).
- No uncited library fact.

## Output

`architecture.md`, in the project's language with English technical terms:

```
# Architecture — <idea> <date>
## TL;DR — the stack, the skeleton, the check command, the top risk
## Constraints
## Stacks — the options, the recommendation and what would change it
## Phase 1 architecture — modules, data, flows, integrations, how changes stay apart
## Decisions — AD candidates, each with what it blocks
## Skeleton and checks — how it is made; ship: keys (ci, ci_task, ui.run, ui.screenshots, heavy, release) with the exact commands
## Spikes and risks
## Sources
```

Its final message is three lines: the stack, how the skeleton is made and its check command, and the top risk.

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it and writes the `ship:` keys at step 8.
- [`genesis-planner`](genesis-planner.md): reads `architecture.md` to order spikes before what depends on them.
- [`genesis-critic`](genesis-critic.md): checks that every change can be checked by one command on the bare skeleton.
- [Configuration](../configuration.md): the `ship:` keys it proposes.
