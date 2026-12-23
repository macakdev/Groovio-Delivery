# session-start.sh

> Tells a new session where the project stands: the product doc and its backend, the language, unsynced commits, decisions and verifications waiting on you, the router's first lines, an outdated project, a `CLAUDE.md` near its budget, and wave workers left running.

| | |
|---|---|
| Kind | Hook: SessionStart. bash 3.2, needs `jq` |
| Called by | Claude Code through [`hooks/hooks.json`](../../hooks/hooks.json) at session start (also after a compaction) |
| Reads | The hook input on stdin (`cwd`); `Product doc:` and the size of the project's `CLAUDE.md`; `pushedCommit` in `.claude/doc-state.json` and the git log since it; `heavy:` and `claude_md_budget:` in `openspec/config.yaml`; the router mirror `<git common dir>/groovio/tracker.json`; `.claude/ship/*/report.json`. Runs [`language.py`](language.md) `lang`, [`route.py`](route.md) and [`project-check.py`](project-check.md) |
| Writes | Nothing |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (sections `session-start.sh`) |
| Source | [`scripts/session-start.sh`](../../scripts/session-start.sh) |

## Usage

```sh
printf '%s' '{"cwd":"<project>"}' | CLAUDE_PLUGIN_ROOT=<plugin> scripts/session-start.sh
```

It has no options. The project is `$CLAUDE_PROJECT_DIR`, else the input's `cwd`, else the current directory. What it prints on stdout is added to the session's context. It is written to the model in English; the model speaks to you in the project's language. It always exits 0.

## How it decides

It prints nothing at all when the project's `CLAUDE.md` has no `Product doc:` line. Otherwise, in this order:

1. **The doc:** its link or folder and the backend (`claude-docs` for an `http(s)://` link, else `markdown`).
2. With `$CLAUDE_PLUGIN_ROOT` set, what [`project-check.py`](project-check.md) prints. Only `notice:` lines: the lines, and that no lane stops on them. An `outdated:` or `blocking:` line: **THE PROJECT IS OUTDATED**, its lines, and the instruction to say so in the first answer. An `outdated:` line adds the offer of `/groovio-delivery:upgrade`; a `blocking:` line adds that only you migrate an old doc (`/groovio-delivery:doc-migrate`).
3. **Unsynced product commits:** commits since `pushedCommit` (no merges) that change something besides the state file (`ship.doc_state`, default `.claude/doc-state.json`) and, for a Markdown doc, the doc folder. Those are `/doc-pull` and `/doc-push` themselves. Without a valid `pushedCommit` the count is `unknown`.
4. With `$CLAUDE_PLUGIN_ROOT` set: **the project's language** (`language.py lang`), **where the plugin's scripts are**, and how the doc is read (through a snapshot for a Claude Doc, as files for a Markdown doc).
5. When [`heavy-gate.py --pattern`](heavy-gate.md) finds a `ship.heavy`: that heavy commands run only in a check slot, and the wrapped form.
6. With a router mirror: the count of `decision` rows still `new` (`/decide`), of `verify` rows not `done` or `rejected` (`/verify`), and, with `$CLAUDE_PLUGIN_ROOT` set, the first 8 lines of [`route.py`](route.md). A mirror from before 1.0 (Slovak values) is read too.
7. With `ship.claude_md_budget`: a warning when `CLAUDE.md` is over it, or has less than 1.5 kB left.
8. **Wave workers left running:** each `.claude/ship/*/report.json` with status `running` or `gate` (resume it unless its agent is alive), or `proposed` (start a fresh apply worker, do not wait).

## Output

A Markdown doc, plugin root set:

```
The project has a product doc: product/ (markdown). The doc-sync skill applies, automatic mode.
Unsynced product commits: 2.
Project language: en. Speak to the user in it and write the doc and the OpenSpec artifacts in it; the doc's labels are in preflight.py (key vocab).
Plugin scripts: <plugin>/scripts (preflight.py, doc-snapshot.py, mirror.py, route.py, …).
The doc is the Markdown folder product/ in the repo, one file per tab; scripts read it directly and doc-ops.py writes it; the main thread commits it on the base branch (doc-sync › Markdown doc).
Decisions waiting on the user: 1 (/decide).
State from the mirror (may be older than the doc):
<the first 8 lines of the router's report>
Wave worker in progress: add-export (running, tasks 3/9, since 2026-11-20T09:00:00Z). If its agent is not alive (ListAgents; after a restart it never is), /ship-wave takes it over with resume, otherwise wait for it.
```

## Related

- [`mark-archive.sh`](mark-archive.md) and [`stop-doc-push.sh`](stop-doc-push.md): the other automatic-mode hooks.
- [`project-check.py`](project-check.md) and the [`upgrade`](../skills/upgrade.md) lane.
- [Hooks](../hooks.md), [Product doc](../product-doc.md), [Files the plugin keeps](../files.md).
