# retro.py

> Measures how delivery went on one project, from its Claude Code sessions and its git history, and prints one JSON document for the `delivery-retro` lane. Writes nothing.

| | |
|---|---|
| Kind | Python, standard library |
| Called by | The [`delivery-retro`](../skills/delivery-retro.md) lane (step "Measure"), only when you ask for a retro |
| Reads | The project's main session transcripts `~/.claude/projects/<encoded project path>/*.jsonl` (or `--sessions`); `git log` of the project; `openspec/changes/archive/`; the size of `CLAUDE.md` |
| Writes | Nothing |
| Tests | [`tests/test_usage.py`](../../tests/test_usage.py) (class `Retro`) |
| Source | [`scripts/retro.py`](../../scripts/retro.py) |

## Usage

```sh
python3 -I scripts/retro.py [--repo DIR] [--since YYYY-MM-DD] [--sessions DIR] [--samples N]
```

| Option | Meaning |
|---|---|
| `--repo DIR` | The project. Default: `$CLAUDE_PROJECT_DIR`, else the current directory. |
| `--since YYYY-MM-DD` | Only session lines and commits from this day on. Default: everything. (The lane passes the date of its previous report.) |
| `--sessions DIR` | Read the transcripts from this folder instead of the project's folder under `~/.claude/projects`. |
| `--samples N` | How many prompts to quote per prompt pattern. Default 3. |

## What it reads, and what it does not

- Only the main sessions: the `*.jsonl` files directly in the project's transcript folder. Subagent lines (`isSidechain`) are skipped, and so are sessions started in worktrees (their transcripts live in other folders). [`usage.py`](usage.md) measures the workers and, with `--roles`, the whole price; the lane runs both.
- The transcript folder name is the project's path with every character other than a letter or digit replaced by `-`. The path as given and the resolved one (through a symlink) are both tried; the first folder that exists is read.

## How it counts

**Sessions** (`sessions` in the output):

- `sessions`, `prompts` (your own messages, not commands, tool results or continuations), `agentHours` (from turn durations), `compactions`, `interrupts`.
- `costUSD`: the sum of each session's `totalCostUSD` (the highest value it wrote), for every session with an assistant message in range. It is the API price Claude Code shows, not a bill, and a session that started before `--since` counts in full.
- `commands`: slash commands you typed, by name. `models`: the four most used models.
- `toolOutputShare`: the share of tool output (in characters) per tool, top 8. `docAndCanvasShareOfToolOutput`: the share from Claude Docs tools and the Artifact tool. `guideCalls`: calls of the Claude Docs `guide` tool.
- `refusals`: tool results marked as errors, as `<tool>:<reason>` (the `"reason"` of the result, `stale-artifact`, or `other`), top 15.
- `gates`: gates the agent opened, counted from `## Gate G<n>` (or the Slovak `## Brána G<n>`) headings in its messages.
- `streamFailures`: synthetic "No response requested" messages (a stream that broke), with the context size before each, the median of those, and the median context overall.
- `promptPatterns` and `promptSamples`: your prompts that match fixed patterns, in English and Slovak only (the languages with a plugin locale): `freeze_complaint`, `skip_tests`, `no_spec`, `deploy`, `variants`, `status_question`, `design_mismatch`. A sample is the first 160 characters.

**Git** (`git` in the output), each commit put in one kind by its subject:

| Kind | Commit |
|---|---|
| `quick-fix (Delivery: fix)` | a line `Delivery: fix` anywhere in the body |
| `doc-pull`, `doc-push` | `chore: doc-pull`, `chore: doc-push`, with or without change-ids after them |
| `chore` | any other `chore:` |
| `wip-gate` | `WIP …` (a change stopped at a gate) |
| `propose`, `archive` | `<id>: propose`, `<id>: archive` |
| `change task` | `<kebab-case id>: …` |
| `outside the pipeline` | everything else |

- `minutesProposeToArchive`: the median minutes from `<id>: propose` to `<id>: archive`, and how many changes had both.
- `minutesPullToPropose`: the median minutes from a pull to `<id>: propose`. A pull that names change-ids counts for each of them; a bare `chore: doc-pull` counts for the next propose of any change that has no pull of its own.
- `archivedChanges`: folders in `openspec/changes/archive/` (all time). `archivedInRange`: archive commits in range. `claudeMdBytes`: the size of `CLAUDE.md`.

## Output

Shortened, with made-up values:

```json
{
 "repo": "<project>",
 "since": "2026-11-01",
 "generatedAt": "2026-11-20T10:00:00",
 "git": {
  "commits": 48, "kinds": {"change task": 22, "propose": 6, "archive": 6, "doc-push": 6, "quick-fix (Delivery: fix)": 3},
  "archivedChanges": 14, "archivedInRange": 6,
  "minutesProposeToArchive": {"median": 95, "n": 6}, "minutesPullToPropose": {"median": 12},
  "claudeMdBytes": 9100
 },
 "sessions": {
  "sessions": 9, "prompts": 120, "costUSD": 64.2, "agentHours": 7.5, "compactions": 2, "interrupts": 4,
  "commands": {"/groovio-delivery:route": 5}, "models": {"claude-opus-5-6": 900},
  "docAndCanvasShareOfToolOutput": 0.08, "toolOutputShare": {"Bash": 0.52, "Read": 0.31},
  "guideCalls": 0, "refusals": {"Bash:other": 2}, "gates": {"G1": 1},
  "streamFailures": {"count": 0, "medianContext": null, "medianContextOverall": 84000, "list": []},
  "promptPatterns": {"status_question": 3}, "promptSamples": {"status_question": ["where are we?"]}
 }
}
```

## Related

- [`delivery-retro`](../skills/delivery-retro.md): how the lane turns this into a report.
- [`usage.py`](usage.md): worker cost per change.
- [What it costs](../cost.md).
