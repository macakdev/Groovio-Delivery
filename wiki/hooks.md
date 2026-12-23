# Hooks

> The automatic mode. Six hooks, wired in [`hooks/hooks.json`](../hooks/hooks.json), tell a new session where things stand, keep heavy commands and workers in their lanes, store Claude Doc exports as Markdown, and write the delivery state back to the doc after an archive.

The doc hooks (SessionStart, the archive marker and the quiet push, the snapshot) act only in a project whose `CLAUDE.md` has a `Product doc:` line; the snapshot hook only on exports of that project's doc. The two gates do not need the line: the heavy-command gate acts wherever `ship.heavy` is set, and the worktree gate on any `ship-worker`. So the gates also work in a project that uses nothing else of the plugin. Hooks load when a session starts: after a plugin update, restart running sessions.

| Event | Matcher | Script | What it does |
|---|---|---|---|
| SessionStart | – | [`session-start.sh`](scripts/session-start.md) | Adds context: whether the project is behind the plugin (first), its language and doc backend, unsynced commits, decisions and verifications waiting on you, the router's first lines, where the plugin's scripts are, workers left running, a `CLAUDE.md` over its budget |
| PreToolUse | Bash | [`heavy-gate.py`](scripts/heavy-gate.md) | Refuses a `ship.heavy` command outside a check slot and names the wrapped form |
| PreToolUse | Edit, Write, MultiEdit, NotebookEdit, Bash | [`worktree-gate.py`](scripts/worktree-gate.md) | Inside a `ship-worker` only: refuses writes, `cd` and `git` outside its own worktree and pack, and the integrator's steps (`git push`, `merge`, `rebase`, `openspec archive`) |
| PostToolUse | Bash | [`mark-archive.sh`](scripts/mark-archive.md) | After a command that archived a change of the project, leaves `.claude/.doc-push-pending` |
| PostToolUse | the Claude Docs `export` tool | [`doc-snapshot.py`](scripts/doc-snapshot.md) `hook` | Claude Doc only: stores an exported tab as Markdown in the git common dir and returns one line instead of the tab |
| Stop | – | [`stop-doc-push.sh`](scripts/stop-doc-push.md) | While a push is pending, keeps Claude going once to run a silent `/doc-push` |

## The quiet push

The last two hooks work together with [`doc-push`](skills/doc-push.md):

1. A lane archives a change with `openspec archive`.
2. `mark-archive.sh` leaves the marker `.claude/.doc-push-pending`.
3. When Claude is about to stop, `stop-doc-push.sh` sees the marker and keeps it going once.
4. Claude runs `/doc-push` silently: Tracker, requirements, Inbox, the `review` and `verify` rows. The push removes the marker.

In a wave the integrator pushes after each integrated change, so the doc follows the wave. A failed write leaves the marker in place and the next push retries.

## The snapshot hook

A Claude Doc tab exported as Markdown can be large. The PostToolUse hook stores it in `<git common dir>/groovio/doc/` and replaces the tool result with one line (`Tab "Tracker" rev 61 … is saved in …`), so a whole tab costs the context about 300 characters. The scripts then read the stored files.

If an export ever comes back as base64 instead of that line, the hook is not running: a session older than the plugin update, or hooks switched off. Restart the session. The lanes say so and fall back to small reads through the connector.

## Turning hooks off

Hooks are part of the plugin. Without a `Product doc:` line they stay silent; without `ship.heavy` the heavy-command gate lets everything through. Claude Code's own settings can disable plugin hooks altogether, but then the doc is not written back after an archive and workers are not held in their worktrees.
