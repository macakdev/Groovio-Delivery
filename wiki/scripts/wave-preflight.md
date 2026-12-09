# wave-preflight.sh

> Checks, before a wave claims anything, what it would trip over: `.gitignore`, a clean checkout on the base branch, and an allow rule for every integration command. Also lists left-over workers and processes.

| | |
|---|---|
| Kind | bash 3.2, needs `jq` |
| Called by | The [`ship`](../skills/ship.md) integrator and [`ship-wave`](../skills/ship-wave.md) before a wave; the [`upgrade`](../skills/upgrade.md) lane (step "Waves") |
| Reads | `git check-ignore`, `git status`, the current branch; `permissions.allow` in `.claude/settings.json`, `.claude/settings.local.json` and `~/.claude/settings.json`; `.claude/ship/*/report.json`; runs [`ship-reap.sh`](ship-reap.md) on `.claude/worktrees` |
| Writes | Nothing. It prints the JSON to add; the lane asks you before writing it |
| Tests | [`tests/test-hooks.sh`](../../tests/test-hooks.sh) (section `wave-preflight.sh`) |
| Source | [`scripts/wave-preflight.sh`](../../scripts/wave-preflight.sh) |

## Usage

```sh
scripts/wave-preflight.sh BASE_BRANCH
```

`BASE_BRANCH` is `ship.base`. Run it in the main checkout: it moves to the top of the checkout it is started in, so started inside a worktree it would check the worktree.

## How it decides

Problems (each makes the exit code 1):

1. **`.gitignore`:** `.claude/worktrees/` and `.claude/ship/` must be ignored, or the main checkout is never clean.
2. **Checkout:** the main checkout must be on `BASE_BRANCH` and have no uncommitted changes.
3. **Allow rules** for the commands the integrator and the workers run without asking:
   `Bash(git -C * rebase *)`, `Bash(git -C * add *)`, `Bash(git -C * commit *)`, `Bash(git merge --ff-only *)`, `Bash(git worktree *)`, `Bash(git branch -d *)`, `Bash(openspec archive *)`.
   A rule counts as present when it is there exactly, when a broad rule covers it (`Bash`, `Bash(*)`, and for the git rules `Bash(git *)` or `Bash(git:*)`), or in the older form `Bash(<prefix>:*)`. Missing rules are printed with the JSON to add to `.claude/settings.local.json`, and a note when that file is not git-ignored.

Information (never a problem):

4. **Workers left from an earlier run:** every `.claude/ship/*/report.json` whose status is `running`, `proposed` or `gate`.
5. **Processes still running in worktrees:** the [`ship-reap.sh`](ship-reap.md) list for `.claude/worktrees`, without `--kill`.

A rule must match before Claude Code's auto-mode classifier runs, so a rebase at night does not wait on a refusal. Git always runs as `git -C <worktree> …`: a `cd` into another folder followed by git asks for permission even with a rule.

## Output

```
gitignore: add .claude/ship/ to .gitignore
permissions: these integration commands have no allow rule:
  Bash(git -C * rebase *)
  Bash(openspec archive *)
  add to .claude/settings.local.json:
  {
    "permissions": {
      "allow": [
        "Bash(git -C * rebase *)",
        "Bash(openspec archive *)"
      ]
    }
  }
worker: add-export running, tasks 3/9, agent a1b2c3, since 2026-11-20T09:00:00Z
process: 51234 node <project>/.claude/worktrees/add-export/node_modules/.bin/vite preview --port 4401
```

Other problem lines: `branch: the main checkout is on <branch>, not <base>` and `clean: the main checkout has uncommitted changes (git status)`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Nothing missing. `worker:` and `process:` lines may still be printed. |
| 1 | Something is missing. |
| 2 | Not in a git repository. |
| 64 | Usage: no base branch given. |

## Related

- [`ship`](../skills/ship.md): what the integrator does with each line (write the rules after asking, resume or reap left-over workers).
- [`ship-reap.sh`](ship-reap.md).
- [Getting started](../getting-started.md) and [Troubleshooting](../troubleshooting.md).
