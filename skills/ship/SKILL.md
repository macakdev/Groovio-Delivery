---
name: "ship"
description: "Integrator, worker and reviewer protocol for shipping OpenSpec changes in fresh contexts and side by side: context packs, git worktrees, check slots and the exclusive lock, evidence and an independent review before archive, one doc writer, gates relayed to the user. Used by /ship-wave and /ship-change all; load it before running either."
user-invocable: false
---

# Ship — integrator and workers

`/ship-change <id>` ships one change inline, in the current context; that path is unchanged and stays the default. This skill is for everything else: `/ship-change all` and `/ship-wave`. It splits the work so that what may run side by side does, and what must not, never does.

**Language.** Tab, column, value and brief-line names below are the English labels; the project's doc uses those of its language (`ship.lang`; `preflight.py` lists them under `vocab`), and the integrator reads and writes those. It speaks to the user in that language, and the workers write the OpenSpec artifacts and the `design.md` sections in it (a section title the scripts look for in the project's label; `## Measured values` and `## Gate` stay English). Script output is English; quote its markers as they are.

**Doc backend** (`preflight.py` → `backend`): `claude-docs` (a claude.ai doc: tabs exported to a snapshot, writes through the connector) or `markdown` (a folder in the repo, one file per tab: the files are the snapshot, `doc-ops.py` writes the file itself). With a Markdown doc every doc write of the integrator is a git change in the main checkout, committed on `ship.base` right away (below).

| Role | Runs where | Does | Never |
|---|---|---|---|
| **Integrator** (the main thread) | main checkout, on `ship.base` | route, claim in the doc, context packs, worktrees, spawn workers, relay gates, integrate one change at a time (rebase, full checks, exclusive steps, archive, merge, doc-push), clean up | write code for a change |
| **Worker** (subagent `groovio-delivery:ship-worker`, fresh context) | its own worktree, on `change/<id>` | propose, self-check, apply, verify, evidence, all from the context pack | touch the doc (a Markdown doc's folder included, though its worktree holds a copy), the canvas, `CLAUDE.md`, `.claude/doc-state.json`, the main checkout, other worktrees; `git switch`, merge, push, `openspec archive` |
| **Reviewer** (subagent `groovio-delivery:ship-reviewer`, fresh context) | reads the worktree | for a visible or safety-sensitive change: the brief, the diff and the evidence against each other, a verdict in `review.json` | edit anything but `review.json`; read the builder's reasoning before its own look |

Why: the doc, the canvas, `doc-state.json`, `CLAUDE.md` and focus-taking UI tests each allow one writer at a time. A fresh context per change keeps every context small, which is where stream failures happened. With a Markdown doc the same rule keeps integration free of conflicts: only the integrator changes the doc folder, on the base, so a worker's branch never touches it and its rebase never conflicts there.

**The machine is shared too.** Workers write code side by side; heavy commands (full suites, builds, browsers) never do. Every one of them, by the integrator or a worker, ad hoc or not, runs inside a check slot: through `scripts/ship-check.sh`, or as `"<plugin>/scripts/ship-lock.sh" run --shared -- bash -c '<command>'`. `ship.slots` (default 1) is how many run at once across every worktree and session of the repo; an exclusive step (`!`) waits until it has the machine alone. With `ship.heavy` set, the plugin's PreToolUse hook refuses a matching command outside a slot (a real wave without slots: 8 workers, load 185 on 14 cores, a 5-minute smoke suite took 35).

## Files

| Path (main checkout) | Git | Holds |
|---|---|---|
| `.claude/worktrees/<change-id>/` | ignored | the worker's worktree |
| `.claude/ship/<change-id>/brief.md` | ignored | the context pack (below) |
| `.claude/ship/<change-id>/boards/` | ignored | the board files: `canvas.json` and the canvas files, imports included; without a canvas, the board images |
| `.claude/ship/<change-id>/report.json` | ignored | the worker's state and result; it outlives the session |
| `.claude/ship/<change-id>/review.json` | ignored | the reviewer's verdict and findings |
| `.claude/ship/<change-id>/logs/` | ignored | check logs of the worker and of the integration |

The project's `.gitignore` must list `.claude/worktrees/` and `.claude/ship/`; the integrator stops and names the missing line otherwise. The mirror lives in the git directory and needs no line.

## Integrator

### 1. Choose

- The `/ship-change` preflight steps 1–3: `preflight.py` (`outdated:`, stops, `openspec.problem`, a dirty checkout; with `--dry-run` only printed), the connector (a Claude Doc only), the snapshot of the seven tabs in one message (a Markdown doc: nothing to export) and `mirror.py`. The integrator never reads or parses a doc table by hand, as XML or as a Markdown file: the scripts do.
- **Wave preflight:** `"<plugin>/scripts/wave-preflight.sh" <ship.base>`, before anything is claimed. It names a missing `.gitignore` line, an unclean or wrong-branch checkout, and every integration command without an allow rule, with the JSON to add. Missing rules → show them and ask once (`AskUserQuestion`) whether to add them to `.claude/settings.local.json`; the wave runs the integration commands exactly in the forms the script checks. The other problems stop the wave.
- **Left-over workers** (the preflight's `worker:` lines, from a session that ended): a worker whose `agentId` is not among the live agents (`ListAgents`) is dead. Stop what it left running first: `"<plugin>/scripts/ship-reap.sh" --kill .claude/worktrees/<id>` (its test runners, browsers and servers survive it and hold ports and CPU). Then resume it, in one of the N places of this wave: same worktree, a fresh worker with `resume: continue` (`resume: <answer>` when it stopped at a gate the user has since answered: `gate.answer` in its report). A report that says `proposed` is never waited on, whatever `ListAgents` shows: its propose worker ended on purpose; spawn the apply worker (`resume: apply`). Never reclaim it in the doc; it is still `in progress`.
- **Left-over processes** (the preflight's `process:` lines) in a worktree with no live worker of any session: stop them with `ship-reap.sh --kill <that worktree>` and say so in one line. With a live worker there, leave them.
- **Wave size:** N = `--parallel N`, else `ship.parallel` (default 2), and never more than `ship.parallel`: it is a ceiling the user sets in the config, not a default the words override. "All", "everything", "all in parallel" (sk: „všetky“, „všetko“, „paralelne všetky“) mean every ready change, N at a time (`--until-empty`), never N = the number of changes. A larger `--parallel` is clamped, with one line in the user's language: "N workers at once is the `ship.parallel` ceiling; the rest start when a place frees up."
- Run the router (`scripts/route.py --parallel N`). The wave is its "Parallel" list (`--parallel 1`: its first ready row). Nothing ready → print the router's blocked lines and stop. Rows the router lists as paused or under "No brief" are never started, even when the user says "everything": a worker never writes its own brief. (The router prints its report in the project's language; these are its English bucket names.)
- **The first change goes alone.** In a project's first wave, and whenever the last shipped change is more than a week old (`git log -1 --format=%cr -- openspec/changes/archive`), ship one change through integration and show the user its Shipped block with the evidence before spawning the rest. Ten changes built on a wrong start cost ten fixes.
- **A ceiling on what nobody has looked at.** Count the open `review` and `verify` rows in the mirror's `inbox`. At `ship.review_limit` (default 8) or more, do not start a new change: say how many wait and offer `/decide` and `/verify`; workers already running finish and are integrated.
- **Packs before claims.** Build the pack of every change of the wave now (`pack.py`, step 3) and act on its `warning:` lines, so nothing is claimed that cannot be built.
- **Verification the user owns, agreed once for the wave.** For every change whose brief needs the user to verify (a device, playing it, a host, days of real data), ask in ONE `AskUserQuestion` before any worker starts: archive and verify later (per change or for all) / verify before archive / not needed. A brief that already says it ("Verification: V3 after archive", as `/readiness` writes it) is the answer. Write the answer into each worker's prompt (`verify:`) and keep it for the wave. Without the agreement a change is never archived ahead of the user's verification.
- **Answers given up front.** `python3 -I "<plugin>/scripts/readiness.py" check <the wave's ids>`: exit 0 prints the answers `/readiness` recorded with the user for these changes (`focus`: now / later / skip; `budget`: the cap in USD agreed for this wave) while their briefs and Tracker rows are unchanged; use them instead of asking again (the focus question in step 6.3, the budget question in step 4). `stale: …` (exit 3) → ask as below, and mention `/readiness` once in the report.

### 2. Claim, once for the whole wave

One pass over the doc, exactly as `/ship-change` preflight step 8 does for one change, for every change of the wave: Tracker → `in progress`, its R → `in progress`, its `change` Inbox rows → `taken`. Then the state file, the mirror, and one commit on the base: `chore: doc-pull <id> <id> …`; with a Markdown doc the doc files `doc-ops.py` wrote go into that same commit, before any worktree is created, so every worker starts from the claimed doc. Then freeze each change's forecast: `python3 -I "<plugin>/scripts/forecast.py" estimate <id> <id> … --freeze` (`.claude/ship/<id>/forecast.json`, written once and never revised; step 6.6 measures against it).

### 3. Context pack, per change

Built in step 1, before the claim: `python3 -I "<plugin>/scripts/pack.py" <id>` writes `.claude/ship/<id>/brief.md` from the snapshot (a Markdown doc: from its files), so the worker and the reviewer need no connector, no Artifact tool and no doc file: the Tracker row, the brief from Briefs, every criterion of the R the row names and every criterion that ends with this change-id, each cited AD with its reasoning, the Screens rows of its boards and where the design rules are, the gates, and the `ship:` block. Its `warning:` lines are acted on before the claim: a missing brief → the change leaves the wave ("No brief"); a board that is not drawn or a cited AD that is only `proposed` → the change leaves the wave and the user is told (`/design`, `/decide`).

Boards: with a design canvas, download `project/canvas.json` and each board file of the row's Boards from the canvas page Current into `boards/` (Artifact `read` with `path` and `out_dir`), then every file those boards import (`<dc-import name="X">` → `project/X.dc.html`), recursively. A Markdown doc without a `Design canvas:` line: the boards are the image files the pack's Screens rows name in File; copy each into `boards/` (no `canvas.json`).

### 4. Worktree and worker, per change

```bash
git worktree add -b "change/<id>" "$PWD/.claude/worktrees/<id>" "<ship.base>"   # an existing branch: git worktree add <path> change/<id>
```

Spawn the workers of a wave **in one message** (they run in the background and notify on completion), each with the `Agent` tool, `subagent_type: "groovio-delivery:ship-worker"`, a `description` of `ship <id>`, and this prompt:

```
change: <id>
worktree: <absolute path of .claude/worktrees/<id>>
pack: <absolute path of .claude/ship/<id>>
plugin: <plugin root>
lang: <ship.lang>
resume: <no | apply | continue | the gate answer, when continuing>
verify: <nothing | after archive: what the user agreed to verify later | before archive>
```

Workers: the model is the router's, `python3 -I "<plugin>/scripts/forecast.py" model <id>` (it prints `<model> (<reason>)`). It keeps this rule: the Tracker's `Model` cell when the user filled it (`user`); `ship.models.heavy` (default opus) only for a `spike-*` change or a brief whose Size line carries the tag `protocol`, `format`, `journal` or `performance` (or `spike`); everything else, a new package or dependency included, gets `ship.models.default` (default sonnet). An opus worker costs several times a sonnet one and a wave runs them side by side, so "it feels big" is not a reason: never override the router on your own. Never more workers at once than N (step 1, wave size): a worker that waits on a gate still counts.

**Budget** (only with `ship.budget`, USD at API price per 5 hours, the whole account): before each spawn, propose or apply, run `python3 -I "<plugin>/scripts/usage.py" --window --budget <ship.budget>`; it prints one line. Exit 0 → spawn. Exit 1 → spawn nothing more: running workers finish and are integrated, then show the user the line once and ask (`AskUserQuestion`): wait and continue in an hour (the window rolls on) / continue over the budget for this wave / stop the wave here (claimed changes stay `in progress`, their reports resume next time). With a 5-hour cap recorded by `/readiness` for this wave (step 1, answers given up front) the check uses `--budget <that cap>` instead of `ship.budget`, also when the key is not set; the cap is the same rolling 5-hour amount, never a total for the wave. Without either there is no check.

**Two workers per change.** The first (`resume: no`) proposes, passes the self-check, commits `<id>: propose`, sets `"status": "proposed"` and ends. Then spawn a fresh one for the same change with `resume: apply` (same model rule, same worktree and pack, its own `description` of `ship <id> apply`): it starts from the brief and the change's artifacts instead of the first worker's whole context, which is where most of a worker's cost went (context read on every call, about 200k after the proposal). Write the new `agentId` into `report.json`. A `proposed` change keeps its place in the wave.

Right after the spawn, write `.claude/ship/<id>/report.json` as `{"change": "<id>", "status": "running", "branch": "change/<id>", "agentId": "<id the spawn returned>", "startedAt": "<ISO time>", "model": "<sonnet | opus>", "modelReason": "<default | user | spike | protocol | format | journal | performance>"}` (keep the other fields when the file exists). This is the only record of a worker that survives the session: the SessionStart hook and the wave preflight read it.

While workers run, the integrator does nothing else in the repo and keeps its own context small: it reads `report.json` and verdict lines, not the worker's transcript or full logs.

**A notification with a security warning** about a worker: before integrating, show the user that worker's commits that change tests, check scripts or safety properties (`git -C <worktree> log -p <ship.base>..HEAD -- <those paths>`, the relevant hunks only) and integrate only after they confirm. Never dismiss the warning on a guess about its cause.

### 5. A worker stopped at a gate

`report.json` has `"status": "gate"`. The integrator sets that Tracker row to `waiting at gate G<n>` (the only doc write while workers run; a Markdown doc: commit it on the base at once, `doc: <id> waiting at gate G<n>`, so the main checkout stays clean for the next integration) and shows the user the gate in the `/ship-change` gate shape. Several gates waiting at once → the decision page (`references/decision-page.md` of the `decide` skill, `decisions.py collect <the change-ids>`), served in the background; no page here → one message, one block per change, the question per change numbered. Other workers keep running.

On the answer (from the chat, or `gate.answer` in the report, which the decision page writes, also from another session's `/decide`): send it to that worker with `SendMessage` (load it with `ToolSearch` `select:SendMessage` first) addressed by the agent id the spawn returned. If the worker is gone, spawn a fresh one with `resume: <answer>`; it continues from `## Gate` in `design.md`. Set the row back to `in progress` (a Markdown doc: commit it on the base, `doc: <id> in progress`).

### 6. Integrate, one change at a time

When a worker reports `"status": "ready"`, integrate it before looking at the next one (the order they finish in, a gate never holds up the others):

1. **Guard:** main checkout still clean and on `ship.base` (a worker that wrote into it is a bug: stop, show `git status`, never commit it; a Markdown doc's file changed there that the integrator did not commit is the same bug). The worktree has no uncommitted changes, and its branch changes nothing in the doc folder (`git -C <worktree> diff --stat <ship.base>...HEAD -- <doc folder>` is empty; otherwise send it back to the worker).
2. **Rebase** when the base moved (with a Markdown doc it moves with every doc commit; those never conflict, the worker does not touch the doc folder), yourself, in exactly these forms (the ones the preflight's allow rules cover; git in a worktree always as `git -C <worktree>`, never after a `cd`): `git -C <worktree> rebase <ship.base>`; after a conflict, resolve it in the worktree, then `git -C <worktree> add -A && git -C <worktree> -c core.editor=true rebase --continue`. **The integrator always resolves the conflict;** never hand a rebase or a conflict to a worker (its definition forbids rebasing). A conflict you cannot resolve mechanically is the "stuck" gate for this change only (step 5): `git rebase --abort` and ask.
3. **Full checks in the worktree** with one call of the check script; every step holds a check slot (exclusive steps the whole machine), a red step runs once more and it prints one verdict line per step. Run it with `run_in_background: true` and wait with `Monitor` on its output (`until grep -q '^verdict:' <file>; do sleep 5; done`): the wait for a slot counts toward the 10-minute foreground limit.

   ```bash
   cd <worktree> && "<plugin>/scripts/ship-check.sh" --logs ".claude/ship/<id>/logs" [--env-error "<ship.env_error>"] \
     [--retry "ui=<ship.ui.retry>"] \
     "ci<!>=<ship.ci>" "ui<!>=<ship.ui.run>" ["bench!=<ship.bench>"] "<hook name>!=<hook run>" … "docs=<ship.docs.check>"
   ```

   - `!` on `ci` when `ship.ci_exclusive`, on `ui` when `ship.ui.exclusive`, on every hook with `exclusive: true` or `focus: true`, and always on `bench` (a measurement needs the machine alone). Hooks are those whose `when` applies to this change. `bench` only for a change with a performance target.
   - `ui` is the full `ship.ui.run` here, once per change: workers ran only the part their change touched. `--retry "ui=<ship.ui.retry>"` when the project has it (e.g. only the tests that failed), so a flaky test does not cost a second full suite.
   - "waited … for a slot" on a verdict line is the queue, not the change: never a reason to look into the change.
   - **A hook with `scope`** (a glob of test files) runs only for what the change touched: `"<plugin>/scripts/ship-check.sh" scope <ship.base> '<scope>'` in the worktree gives the names; empty → skip the hook and say so in the report; otherwise prefix its command with `<scope_env>=<names> `. The full suite runs only when the user asks for it.
   - **A hook with `focus: true`** takes the keyboard, mouse or screen. Before the first one of the wave, ask once, unless `/readiness` recorded the answer (step 1) (`AskUserQuestion`): run now / later, when I say so (the change waits checked but unarchived; other workers and integrations go on; then run every waiting focus step in one go) / skip for this wave (archive without it, say so in the report and in the change's `review` row). Keep the answer for the whole wave unless the user changes it.
   - Look at the `ship.ui.run` screenshots against the boards in the pack: Read them yourself. A change the user can see is integrated only with evidence somebody looked at.
   - **A red test is investigated with that test only,** under a slot (`ship-lock.sh run --shared -- bash -c '<the runner with a filter>'`), never with repeated full suites.
   - Verdicts: `pass` and `flaky` go on (name every flaky step in the Shipped block). `env` is the machine, not the change: show the user the matched line and what to do, once; do not retry until they answer. `red`: when it is mechanical (a rebase fallout) fix it in the worktree yourself; when the failing test has nothing to do with the change's `touches`, run the same step once on `ship.base` in the main checkout: red there too → the base is broken: tell the user and ask (fix the base first / integrate anyway); never fix the base inside a wave on your own. Otherwise send it back to the worker (`SendMessage`) and integrate another change meanwhile.
4. **Evidence and review.** `cd <worktree> && python3 -I "<plugin>/scripts/change-check.py" <id> --final` (it finds the pack in the main checkout). `red:` lines other than the review go back to the worker (`SendMessage`). `review: required` → spawn one `groovio-delivery:ship-reviewer` (model `ship.models.review` when set, `description` `review <id>`, so its cost counts for the change) with `change: <id>` / `checkout: <worktree>` / `pack: <absolute pack path>` / `base: <ship.base>` / `plugin: <plugin root>` / `lang: <ship.lang>`, and integrate another change meanwhile. Its verdict is in `review.json`: `fix` → the blockers go to the worker, its fix back to the reviewer, until `pass`; `ask` → a gate for this change only (step 5), with the reviewer's question; after `pass`, `cd <worktree> && python3 -I "<plugin>/scripts/change-check.py" <id> --notes` writes its notes into `design.md` › `## Review notes`, and those marked `user` also go into the Shipped block and the change's `review` row. Never archive on `review: required`; never overrule a blocker yourself. With `verify: before archive`, the change now waits for the user's result as a gate, built and checked.
5. **CLAUDE.md:** take the worker's `## For CLAUDE.md` section from `design.md` (in the project's language; a change from before 1.0 may have `## Pre CLAUDE.md`), fold it into `CLAUDE.md` within `ship.claude_md_budget` (`doc-sync`, CLAUDE.md budget), on the change branch. When it does not fit, do not trim other text change by change: fold it shortened to what fits and tell the user in the report that `CLAUDE.md` needs one compaction (per-change knowledge into the specs).
6. **Cost, then archive** in the worktree. `cd <worktree> && python3 -I "<plugin>/scripts/forecast.py" actual <id>` prints the `## Cost` block: the frozen forecast, what the change's workers and reviewer cost (API price and tokens; the integrator's own work is not in it), the variance, and the facts behind a difference (workers beyond two, gates, review findings, tasks and files planned against done, `report.json` notes). Between half and double of the forecast (`ship.forecast.variance`, default 100 %) add `--write`. Outside it, when the script says `needs:`, pick the category (`scope`, `rework`, `gate`, `restart`, `context`, `model`, `estimate`, `env`, `other`) and write one sentence in the project's language from those facts and what you saw while integrating (`--category <key> --reason "<sentence>" --write`); the workers' reasoning is not needed and not read. Then `cd <worktree> && openspec validate "<id>" --strict && openspec archive "<id>" --yes`, check the specs, then `git -C <worktree> add -A && git -C <worktree> commit -m "<id>: archive"`.
7. **Merge** from the main checkout: `git merge --ff-only change/<id>`.
8. **Doc:** run the quiet `/doc-push <id>` now (not left to the Stop hook), which also rebuilds the mirror and writes the change's `verify` row from the `## Verification` section of `design.md`; delete `.claude/.doc-push-pending`. With a Markdown doc its writes are files in the main checkout: commit them on the base before the next integration (doc-push says how).
9. **Clean up:** `"<plugin>/scripts/ship-reap.sh" --kill .claude/worktrees/<id>` (servers and browsers the worker left), then `git worktree remove .claude/worktrees/<id>`, `git branch -d change/<id>`. Last, as a command of its own: `"<plugin>/scripts/ship-clean.sh" <id>` (the pack of an archived change, nothing else). `kept:` or a refused call → one line in the report, never another way to delete.
10. **Report** the change in the `/ship-change` Shipped block, with its evidence, the review, its cost against the forecast (the `## Cost` lines) and what waits on the user.

### 7. Next

With `ship.fresh_session: true` the run ends here once the claimed wave is integrated (`/ship-wave` › The integrator's session). Otherwise, `/ship-change all` and `/ship-wave --until-empty`: a place in the wave is free as soon as its worker reports `ready` or `failed` (a gate keeps it). Then rerun the router and fill the free places with newly ready changes (claim them first, step 2); do not wait for a long integration to end. Changes that depend on an unmerged one stay in the router's "Waiting on a dependency", because their dependency is still `in progress`. Otherwise stop when the wave is integrated. A Stop-hook doc-push request that arrives with nothing pending is answered with one line.

### Rules for the whole run

- **One doc writer:** only the integrator writes to the doc or the canvas, and only in steps 2, 5 and 6.8. With a Markdown doc each of those writes is committed on the base in the main checkout before anything else happens there; never in a worktree, never on a change branch.
- **Integration only.** Work the wave did not ask for (drawing a board, fixing the base branch, cleaning up `CLAUDE.md`) is not done in the integrator's context: ask the user, then do it in a subagent or after the wave.
- **Heavy commands only in a slot** (above). The integrator never stops a process of a worker that is alive; it reaps only worktrees whose worker is dead or integrated. After a frozen or restarted session, reap before spawning anyone.
- **No orchestrator beyond this.** Waves are started by the user (`/ship-wave`); there is no unattended loop across days.
- **Cost:** each worker is a full agent, and the whole context is read again on every call, so a long worker costs more per step as it goes. That is why a change gets two workers and opus only by the rule above. With `--parallel N` a wave spends what the same changes cost one after another, but within fewer hours: N workers drain the user's usage window N times as fast. Say so if the user asks, and before raising `--parallel` above `ship.parallel`.

## Worker protocol

The worker's own definition (`agents/ship-worker.md`) holds the full procedure. In short: one worker proposes and stops at `proposed`, a fresh one applies; everything happens in the worktree; every shell command starts with `cd <worktree> &&`; every `Read`, `Edit`, `Write` path is absolute under the worktree; the context pack replaces the doc (a Markdown doc's folder in the worktree is neither read nor edited); a visible change gets evidence the worker looked at; it stops before archive and writes `report.json`:

```json
{
  "change": "add-pr-list",
  "status": "running | proposed | ready | gate | failed",
  "branch": "change/add-pr-list",
  "agentId": "written by the integrator at spawn (the apply worker's after the second spawn)",
  "model": "sonnet",
  "modelReason": "default",
  "startedAt": "2026-11-05T09:18:00+01:00",
  "heartbeat": "the worker's last task-group commit",
  "tasks": { "done": 9, "total": 9 },
  "flaky": ["ci: <test> (red, then green on retry)"],
  "gate": { "id": "G<n>", "question": "…", "options": ["…", "…"], "recommendation": "…", "what": "…" },
  "touches": ["Packages/AppCore/Sources/…", "…"],
  "evidence": [{"file": "out/ui/pr-list.png", "shows": "PR list with three rows, matches board PR.List"}],
  "review": "required — visible: the Tracker row names boards",
  "decisions": ["one line per entry of ## Agent decisions"],
  "measured": ["one line per entry of ## Measured values"],
  "checks": "ship.ci green at <sha>; ui.run looked at N screenshots",
  "notes": "anything the integrator must know, or empty"
}
```
