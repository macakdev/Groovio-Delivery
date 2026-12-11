# Skills

> Every skill of the plugin. A **lane** is a fixed procedure for one kind of work that you start; a **reference skill** holds rules the lanes load.

Type a lane as `/groovio-delivery:<name>`, or just say what you want: "what's next?" starts `route`, "just fix the typo" starts `fix`. Lanes that do something hard to undo (`release`, `ship-wave`, `doc-migrate`) and the measuring lane `delivery-retro` start only when you ask for them by name or in plain words. How a sentence picks a lane: [How it works › Lanes](../how-it-works.md#lanes-and-routing).

## Lanes

### Set up and keep in step

| Skill | What it does |
|---|---|
| [`init`](init.md) | Sets a project up in one conversation: language, doc backend, stack detection, the `ship:` block, the doc skeleton, the heavy-command gate |
| [`genesis`](genesis.md) | A new product from an idea to a first phase ready to build: four researchers, a critic, the skeleton, a planned Tracker with briefs and a forecast |
| [`upgrade`](upgrade.md) | Brings a project up to date with a newer plugin version |
| [`doc-migrate`](doc-migrate.md) | One-time migration of an old Claude Doc to doc-sync schema 2. Only you start it. |

### Plan and decide

| Skill | What it does |
|---|---|
| [`route`](route.md) | Read-only: what is ready, what waits on you, a brief, a design or a dependency; the critical path; a parallel wave |
| [`readiness`](readiness.md) | Before a wave: every gap a worker would stop on, settled with you in one sitting, and what the wave will cost |
| [`decide`](decide.md) | The decisions waiting on you, most blocking first, with options and a recommendation |
| [`design`](design.md) | Design variants on the Design canvas, your pick, the winner promoted |
| [`business-analyst`](business-analyst.md) | What in a product is worth selling, keeping or cutting, checked by a fresh critic; proposals go to `decide` |

### Build

| Skill | What it does |
|---|---|
| [`ship-change`](ship-change.md) | One change from brief to merged, in this session: propose, self-check, apply, evidence, review, archive, local merge |
| [`ship-wave`](ship-wave.md) | Ready changes side by side, a fresh worker per change in its own worktree, integrated one at a time |
| [`fix`](fix.md) | A quick fix on the base branch with checks, no OpenSpec, recorded through commit trailers |

### After the build

| Skill | What it does |
|---|---|
| [`verify`](verify.md) | The checks only you can do (a device, playing it, real data), asked after archive |
| [`release`](release.md) | Release notes since the last build, your release command, one Journal › Releases row |
| [`doc-pull`](doc-pull.md) | What changed in the product doc since the last sync |
| [`doc-push`](doc-push.md) | Writes the delivery state back to the doc; runs on its own after an archive |
| [`delivery-retro`](delivery-retro.md) | Measures how delivery went on this project and writes a retro report |

## Reference skills

| Skill | What it governs |
|---|---|
| [`ship`](ship.md) | The integrator, worker and reviewer protocol behind `ship-wave` and `ship-change all`: packs, worktrees, slots, evidence, integration |
| [`doc-sync`](doc-sync.md) | How the doc and the repo stay in sync: snapshot, mirror, writes, capturing features, the Inbox, verification levels, quick fixes |
| [`project-docs`](project-docs.md) | The structure every product doc shares: tabs, IDs, headers, tables, briefs, the Design canvas |
