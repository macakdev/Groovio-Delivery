# heavy-gate.py

> The heavy-command gate: refuses a Bash command that matches `ship.heavy` and does not run inside a check slot, and names the wrapped form that works.

| | |
|---|---|
| Kind | Hook: PreToolUse (Bash). Python, standard library |
| Called by | Claude Code through [`hooks/hooks.json`](../../hooks/hooks.json) before every Bash call; the [`init`](../skills/init.md) lane (`--test`, to check a new `ship.heavy`); the [`upgrade`](../skills/upgrade.md) lane (hook input on stdin, to check an added `ship.heavy`); [`worktree-gate.py`](worktree-gate.md) loads its shell parser |
| Reads | The hook input on stdin; `heavy:` in the project's `openspec/config.yaml`; `$CLAUDE_PROJECT_DIR` (else the input's `cwd`), `$CLAUDE_PLUGIN_ROOT` (for the path in the message) |
| Writes | Nothing. Prints a deny decision on stdout when it refuses |
| Tests | [`tests/test_heavy_gate.py`](../../tests/test_heavy_gate.py) |
| Source | [`scripts/heavy-gate.py`](../../scripts/heavy-gate.py) |

## Usage

As a hook, Claude Code runs it with the tool call on stdin:

```sh
printf '%s' '{"tool_input":{"command":"make ci"}}' | CLAUDE_PROJECT_DIR=<project> python3 -I scripts/heavy-gate.py
python3 -I scripts/heavy-gate.py --test CMD [CMD ...]
python3 -I scripts/heavy-gate.py --pattern
python3 -I scripts/heavy-gate.py --archives < command.txt
```

| Form | Meaning |
|---|---|
| hook input on stdin | Reads `tool_input.command`. Prints nothing (the call goes ahead) or a `PreToolUse` decision `deny` with a reason. |
| `--test CMD …` | For `/init` and `/upgrade`: prints `refused` or `allowed` and the command, one line per command, using the `heavy` of `$CLAUDE_PROJECT_DIR` (else the current directory). |
| `--pattern` | Prints the project's `heavy` regex; exit 1 when there is none. [`session-start.sh`](session-start.md) uses it to say whether the gate is on. |
| `--archives` | Reads a shell line on stdin and prints the changes it archives with `openspec archive`, one per line (`?` when the change cannot be told). For [`mark-archive.sh`](mark-archive.md), which shares the parser. |

What it returns to Claude Code:

- **Allow** (prints nothing, exit 0): no `heavy:` key, an invalid regex, an empty command, a command it cannot parse, or no simple command matches.
- **Refuse** (exit 0 with JSON on stdout): `hookSpecificOutput.permissionDecision` is `deny`, and `permissionDecisionReason` names the command and the form to run instead.

## How it decides

- `ship.heavy` is read with the plugin's shared `ship:` parser ([`groovio_lib.py`](groovio_lib.md)), without a git call: only the block's own `heavy` key, never `ship.models.heavy`; quotes are removed and a trailing `# comment` is dropped as YAML does. Without the key, or with an invalid regex, the hook does nothing.
- The command is split into simple commands at `;`, `|`, `&`, `(`, `)` and newlines (so `&&` and `||` split too). A here-document (`<<`) ends the parsing: its body is data. A quoting error makes the command unparsable, and it is let through.
- Each simple command loses its leading `VAR=value` words, `env`, `time`, `nohup`, `command`, `exec`, `nice`, and `timeout N`.
- A simple command whose first word is `ship-lock.sh` or `ship-check.sh` (any path) is skipped: it already runs in a slot.
- `bash -c`, `sh -c` and `zsh -c` are looked into, up to three levels deep.
- The rest is joined with spaces and matched with the regex **at its start** (Python `re.match`): `grep "npm run smoke" package.json` is not refused, `cd app && npm run smoke` is.
- The project is `$CLAUDE_PROJECT_DIR`, else the input's `cwd`. The gate does not look for a `Product doc:` line: it works in any project that sets `ship.heavy`.

## Output

The refusal, as Claude Code receives it (`ship.heavy` is `make (ci|ui-smoke)|xcodebuild test`):

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
 "permissionDecisionReason": "A heavy command (make ci) runs only in a check slot (ship.slots, shared by every worktree and session of the repo). Run it as: \"<plugin>/scripts/ship-lock.sh\" run --shared -- bash -c 'make ci | tail -5' — or the full check through ship-check.sh. Waiting for a slot is normal; for a wait over 10 min use run_in_background and Monitor."}}
```

`--test`:

```
refused	make ci 2>&1 | tail -20
allowed	make lint
refused	cd app && xcodebuild test -scheme App
```

## Exit codes

The hook always exits 0; the decision is in the JSON. `--test` exits 1 and prints `no ship.heavy in openspec/config.yaml` when the key is missing.

## Related

- [`ship-lock.sh`](ship-lock.md) and [`ship-check.sh`](ship-check.md): the two ways a heavy command runs.
- [Built for a shared machine](../shared-machine.md) and [Hooks](../hooks.md).
- [Configuration](../configuration.md): `ship.heavy` and `ship.slots`.
