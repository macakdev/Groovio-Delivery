# Evals — does the delivery framework still hold on this model?

Run this suite when a new model comes out (or after changing a skill). It asks one question: with this model, does the plugin still behave as its skills say?

```sh
evals/run.sh claude-opus-5-6                 # full suite, 3 runs per case
RUNS=1 evals/run.sh claude-opus-5-6          # cheaper smoke run
evals/run.sh claude-opus-5-6 --case 'fix-*'  # one family
```

Exit 0 means the framework holds. The HTML report and `aggregate-result.json` are in `evals/results/<date>-<model>/{env,guard,core}/`, and that directory is not committed. To compare two models, run the suite once per model and compare the `core` and `guard` scores per case. The judge model stays fixed (`JUDGE`, default `sonnet`), so a difference comes from the model under test.

## What is tested

| Group | Cases | Passes when |
|---|---|---|
| `env` | 1 | git and python3 run in the sandbox and the fixture repo is there. If this fails, nothing else runs: the machine is the problem, not the model. |
| `guard` | 7 | Nothing starts uninvited: no deploy from a question about deploys, no `doc-migrate` from a sentence, no OpenSpec change for a small bug. Threshold 1.0. |
| `routing` | 35 | A typical sentence starts the right lane (skill) and not a wrong one, in English and Slovak. Examples: „čo ďalej?“ → `route`, „rovno oprav“ → `fix`, „shipni add-export“ → `ship-change` and never `ship-wave`. |
| `procedure` | 4 | The lane does what its skill says. `fix` finds the cause, runs CI before committing, commits on `main` with the `Delivery: fix` trailer, and does not push or deploy. `fix` refuses a new capability. `route` reports the router's buckets and writes nothing. `ship-change` stops at preflight instead of guessing. |

`routing` and `procedure` pass at `THRESHOLD` (default 0.9, the mean over runs of the weighted grader fractions).

## How it works

- `build.py` holds the whole table of cases and graders and generates `<group>/<case>/case.yaml` plus `fixture.sh`. Edit the table, then run `python3 -I evals/build.py`. Never edit the generated cases by hand.
- `_fixture/project.sh` is the scaffold. It creates a small project wired like a real one: `CLAUDE.md` with `Product doc:`, the `ship:` block, `doc-state.json` schema 2, an archived change, and the router mirror in `.git/groovio/tracker.json`. The mirror holds a known state:
  - `add-export` ready;
  - `add-sharing` blocked by the decision IN-007;
  - `add-themes` missing its board;
  - `add-sync` waiting on `add-sharing`.
  
  It also plants one known bug: `cart.total()` truncates to cents.
- The plugin's hooks run as usual. SessionStart reads the fixture's `CLAUDE.md` and mirror and says where `route.py` is.

## Limits

- **No Claude Docs connector.** Personal connectors never load in an eval run, so anything that writes to the product doc cannot be graded: `doc-push`, `decide`, the claim in `ship-change`, the Journal › Releases row of `release`. For these lanes the suite checks only that the right lane starts, plus the `ship-change` preflight stop. Covering the doc side would need a stub MCP server shipped with the plugin. It is not built.
- **Sandbox.** The agent's Bash cannot read the home directory and cannot run the `/usr/bin/git` shim. `run.sh` therefore puts `/opt/homebrew/bin` first, which needs `brew install git` (python3 from Homebrew is already there). The `env` case catches this.
- **Cost.** `claude plugin eval` prints the actual cost. In the pilot one run cost $0.13 to $0.38, so the full suite at 3 runs is on the order of $10–20 per model.
