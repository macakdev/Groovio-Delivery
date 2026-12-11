# readiness-auditor

> Reads the context packs of up to five planned changes and the code they will touch, as the worker who builds each one would, and finds what would stop it or make it cost more: likely gates with a proposed pre-answer, a Done when that cannot be checked, missing infrastructure, files two changes would both change. Writes one JSON file. Builds nothing.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`readiness`](../skills/readiness.md), step 3: one agent per batch of at most 5 changes that are not `blocked`, all in one message. Skipped for 3 or fewer changes whose briefs are complete: the lane reads their packs itself. |
| Model | `sonnet` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `Bash`, `Write` |
| Gets | `changes` (at most five ids), `repo` (the main checkout, on the base branch), `packs` (`<packs>/<id>/brief.md`, built by [`pack.py`](../scripts/pack.md) for the run), `out` (where to write the JSON), `plugin`, `lang` |
| Writes | Only the JSON file at `out` (`audit-<n>.json` in the readiness run folder inside the git directory) |
| Source | [`agents/readiness-auditor.md`](../../agents/readiness-auditor.md) |

## Why a separate agent

[`readiness.py`](../scripts/readiness.md) finds what is missing in the doc: no brief, no Size, an open decision, an undrawn board. What a worker would trip over in the code (a library the project does not have, an account, a check that cannot show the change) needs someone to read the code the way the worker will. Batches of five run side by side, each in a small fresh context, and the main session keeps only their JSON.

## What it does

For each change:

1. Reads `<packs>/<id>/brief.md` once.
2. Finds the code it will touch: the modules its Scope names, the files its criteria imply. Notes the 3–8 files a builder would change.
3. **Likely gates**, as the worker would meet them: a package or library the project does not have (it looks at the manifest: `package.json`, `go.mod`, `Package.swift`, `Cargo.toml`, …), real data or an account (an API key, a store, a sandbox), anything outside the repo (a server, a device, a certificate), privacy (personal data, tracking, permissions), a board missing or contradicting the brief. For each it proposes the answer you would most likely give, in one line, with how sure it is. Money, accounts, contracts, secrets, the data of real users and security never get a proposed answer: they are marked `never`, so the change stays a stop.
4. **The brief against the code.** Can "Done when" be proven here by a test or a screenshot? Does each criterion map to one scenario? Does Out of scope leave out what a builder would drift into? Is the Size honest (S ≤ 2 days, M ≤ 1 week, L more, of AI-first work), and does it need a tag (`spike`, `protocol`, `format`, `journal`, `performance`; "big" is not a tag)?
5. **Infrastructure.** What the builder needs that does not exist yet (a test target, a fixture, a screenshot run for a visible change, a mock of a service), and whether `ship.ci` and `ship.ui.run` from the pack can show this change working.

Then across its changes: files that two of them would both change (they cannot safely run side by side), and an order when one should go first.

A finding it cannot tie to a line of the pack or a file it opened is not a finding.

## Boundaries

- Read only. Shell commands start with `cd <repo> && ` and only read (`grep -rn`, `git log --oneline -n 20`, `ls`, `sed -n 'a,bp'`). Never build, test, install, write, switch branches or run a heavy command.
- The pack is the brief: never the product doc (a Markdown doc's folder in the repo included) or the canvas.
- Reads narrowly: find first (`grep -rln`), then about 80 lines at a time.

## Output

The JSON at `out`. Texts in the project's language; keys, gate ids and file paths as they are:

```json
{
  "changes": [
    {"id": "add-x",
     "touches": ["Sources/Export/Exporter.swift"],
     "gates": [{"gate": "G2", "situation": "needs a PDF library; the project has none", "preAnswer": "use the system print API, no package", "confidence": "high"},
               {"gate": "G4", "situation": "needs a store sandbox account", "preAnswer": "never", "confidence": "high"}],
     "brief": [{"line": "Done when", "problem": "\"looks good\" cannot be checked", "fix": "the PDF has one page per note and the file name is the note's title"}],
     "size": {"now": "M", "suggest": "M", "tag": "", "why": "two files and a test"},
     "infrastructure": ["no UI test target for the export dialog: the evidence step would stop"],
     "notes": ""}
  ],
  "overlaps": [{"changes": ["add-x", "add-y"], "files": ["Sources/Store.swift"], "advice": "add-y after add-x"}]
}
```

Its final message is one line per change: its id, the number of gates and brief problems, and the one thing you must decide.

What the lane does with it: drafts the brief fixes, asks you each likely gate with its proposed answer in one sitting (accept, another answer, or keep it as a stop), and writes what you accept as the brief's `**Pre-answered:**` line. See [Gates and review](../gates-and-review.md#pre-answered-gates).

## Related

- [`readiness`](../skills/readiness.md): the lane that spawns it.
- [`readiness.py`](../scripts/readiness.md): the deterministic half of the audit.
- [`ship-worker`](ship-worker.md): the builder whose stops it tries to foresee, and who applies the pre-answers.
- [`pack.py`](../scripts/pack.md): the packs it reads.
