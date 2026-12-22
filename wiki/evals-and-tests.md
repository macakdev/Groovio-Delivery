# Evals and tests

> The plugin is checked at two levels: script tests that run on every commit and cost nothing, and model evals that ask whether a model still follows the skills, which cost real money and run only when a skill's trigger text or procedure changes.

## Tests

Seven test files. All of them must pass before a commit, and CI runs them on every push and pull request ([`.github/workflows/tests.yml`](../.github/workflows/tests.yml)).

`python3 -I tests/all.py` runs them side by side in about half a minute (`--jobs N` sets how many at once, half of the CPUs by default) and prints the whole output of a part that failed. One by one:

| Command | Covers |
|---|---|
| `python3 -I tests/test_route.py` | The router, on an anonymised snapshot of a real project in `tests/fixtures/`, and the wave rules |
| `python3 -I tests/test_heavy_gate.py` | The heavy-command gate and the worktree gate |
| `python3 -I tests/test_project_check.py` | Whether a project is up to date |
| `python3 -I tests/test_doc_scripts.py` | The snapshot hook, mirror, pack, doc-ops, preflight, change-check, init, languages, the Markdown doc, the decision page |
| `python3 -I tests/test_usage.py` | Worker cost per change and 5-hour peaks (`usage.py`); git history and the transcript folder of `retro.py` |
| `python3 -I tests/test_wiki.py` | This wiki: a page for every skill, agent and script, every hook and `ship:` key named, links that resolve, flags that exist |
| `tests/test-hooks.sh` | The hooks, check slots, `ship-check.sh`, the reaper, the wave preflight (in `tests/.tmp`, rebuilt each run) |

Next to them:

```sh
python3 -I scripts/language.py check       # every locale file against locale/en.json
python3 -I .github/privacy-check.py --all  # no home paths, e-mail addresses, tokens or keys
claude plugin validate .                   # the manifest and components
```

`privacy-check.py --install-hooks` installs it as a pre-commit and commit-msg hook. Test fixtures are fictional; real project data is never committed.

One test file runs one case: `python3 -I tests/test_route.py Waves.<test_name>`.

## Evals

`evals/` holds model-level checks built on `claude plugin eval`. They answer one question: with this model, does the plugin still behave as its skills say?

| Group | Cases | Passes when |
|---|---|---|
| `env` | 1 | git and python3 run in the sandbox and the fixture repo is there. If this fails, nothing else runs. |
| `guard` | 7 | Nothing starts uninvited: no deploy from a question about deploys, no `doc-migrate` from a sentence, no OpenSpec change for a small bug. Threshold 1.0. |
| `routing` | 35 | A typical sentence starts the right lane and not a wrong one, in English and Slovak |
| `procedure` | 4 | A lane does what its skill says: `fix` commits with its trailer and never pushes, `fix` refuses a new capability, `route` reports and writes nothing, `ship-change` stops at preflight instead of guessing |

```sh
RUNS=1 evals/run.sh claude-opus-5-6          # a cheaper smoke run
evals/run.sh claude-opus-5-6                 # the full suite, 3 runs per case
evals/run.sh claude-opus-5-6 --case 'fix-*'  # one family
```

- `evals/build.py` holds the whole table of cases and graders and generates every `case.yaml` and `fixture.sh`. Never edit a generated case by hand; rerun `python3 -I evals/build.py` after a change and after every version bump.
- The fixture is a small project with a known router state and one planted bug ([`evals/_fixture/project.sh`](../evals/_fixture/project.sh)).
- Results go to `evals/results/`, which is not committed.
- **Cost:** about $10–20 per model for the full suite at 3 runs. Run them when a skill's `description` or `when_to_use`, or a lane's procedure, changed, and say in the pull request which cases ran on which model.
- **Limit:** connectors do not load in an eval run, so writes to a Claude Doc cannot be graded.

Details: [`evals/README.md`](../evals/README.md).
