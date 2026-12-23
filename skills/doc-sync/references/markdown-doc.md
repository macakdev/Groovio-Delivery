# Markdown doc: what differs, step by step

For a project whose `Product doc:` line names a folder (`preflight.py` → `backend: markdown`). The lanes are written for both backends; where a step names the connector, an export or a revision, this file says what happens instead. Read it once, before the first step of the lane.

`Product doc: product/` (any folder): one file per tab, named by its label with an ordering prefix (`00-Map.md`, `05.2-Tracker.md`; `project-docs` › Languages and backends). There is no connector, no hook, no revision guard and no comment threads.

## Always

- **Reading:** the files ARE the snapshot. Every step that says "export the tabs" means nothing here: `doc-snapshot.py want` says "nothing to export (Markdown doc)", and `mirror.py`, `pack.py`, `doc-snapshot.py diff` and `doc-ops.py` read the files as they stand in the checkout. Read or grep a tab with `doc-snapshot.py path <Tab>` or by its file name; never parse a doc table by hand. Read the files in the main checkout on `ship.base`; a worktree holds the doc as of its branch point.
- **Writing:** `doc-ops.py cell|row` writes the cell or the row straight into the file and prints `applied: true` (`applied: false`, exit 3: the cell already holds that value). Prose, lists and new sections (a criterion's words, a ticked criterion `- [x]`, a new AD with its reasoning, a brief, a Knowledge line) are ordinary edits of the file. No `ifRev`, no re-export before a write: the script reads the file at the moment it writes. Exit 2 means the tab, row or column is not where the script looks (a renamed file, a broken table): say so in one line and fix the table only when it is plainly a typo.
- **State file:** `doc-snapshot.py stamp` without `--rev` (it takes the files' times), then the commit.
- **Committing:** doc changes are ordinary git changes, committed only by the main thread (the integrator in a wave) on `ship.base`: a lane's writes and the state file in one commit (`chore: doc-pull`, `chore: doc-push <change-ids>`, or together with the archive commit of the change they describe). Workers and reviewers never edit the doc folder. A file of the doc that held uncommitted edits of the user before a lane wrote it is committed with them; the lane says so in its report.
- **Commits that only change the doc folder** (and the state file) are the doc's own edits, never product work without a change-id.
- **Boards:** with a `Design canvas:` line everything about the canvas holds as written. Without one, a board is an image file referenced from Design › Screens (`File` column): copy the files the pack's Screens rows name into the pack's `boards/` (no `canvas.json`). `/design` needs a canvas and says so.

## Pull

What changed since the last pull is `doc-snapshot.py diff` (the files against the copies `mark` kept) and, for who and when, `git log --format='%h %ad %s' --date=short <pushedCommit>..HEAD -- <folder>` and `git status --short -- <folder>` (edits not yet committed). Then `mirror.py`.

## `/ship-change`

- **Preflight:** no connector is needed. An uncommitted file of the doc folder is the user's work in progress, like any other dirty file: stop and say so.
- **A brief you wrote** (a change without one): the files are written when the user confirms, and committed with the claim.
- **Claim:** the changed doc files, and a brief you wrote, go into the claim's commit `chore: doc-pull <change-id>`, together with the state file.
- **Gate:** the `waiting at gate` cell is a file change; it goes into the `WIP <change-id>: gate G<n>` commit, on the change branch.
- **Apply:** the doc is not code. Its folder is not edited during apply: doc changes are the claim, a gate and `/doc-push`, nothing else.

## A wave (`ship`)

Every doc write of the integrator is a git change in the main checkout, committed on `ship.base` before anything else happens there; never in a worktree, never on a change branch. That keeps integration free of conflicts: a worker's branch never touches the doc folder, so its rebase never conflicts there. The worker's worktree holds a copy of the folder; it neither reads nor edits it.

- **Claim (step 2):** the doc files `doc-ops.py` wrote go into the claim's commit, before any worktree is created, so every worker starts from the claimed doc.
- **A gate (step 5):** commit the `waiting at gate` cell on the base at once, `doc: <id> waiting at gate G<n>`, so the main checkout stays clean for the next integration; after the answer, `doc: <id> in progress`.
- **Guard (6.1):** a doc file changed in the main checkout that the integrator did not commit is the same bug as any other file a worker wrote there: stop, show `git status`, never commit it. The worker's branch must change nothing in the doc folder: `git -C <worktree> diff --stat <ship.base>...HEAD -- <doc folder>` is empty; otherwise send it back to the worker.
- **Rebase (6.2):** the base moves with every doc commit, so expect to rebase each time; those commits never conflict.
- **Doc (6.8):** commit what the quiet `/doc-push` wrote on the base before the next integration.

## `/doc-push`

The same steps as for a Claude Doc, with `doc-ops.py` writing the files and edits of the files for prose; at the end one commit of the doc folder and the state file.

- **What is new (step 1):** skip commits that touch only the doc folder and the state file.
- **A fix's `Doc:` line (step 2):** edit that criterion's line in the Requirements file.
- **Ticking criteria (step 5):** `- [ ]` → `- [x]` on the lines that end with the change-id.
- **Archive moves (step 13)** and the reconcile: cut the rows from `00-Map.md` / `05.2-Tracker.md` and paste them into `00.1-Inbox archive.md` / `05.4-Tracker archive.md` (created with their heading, header and the table's header row when missing), in the same commit.
- **State (step 15):** `doc-snapshot.py stamp --pushed HEAD` without `--rev`, `mirror.py`, then the state file and every doc file this push wrote, one commit, `chore: doc-push <change-ids>`.
- **Report (step 16):** also name the doc files that went into the commit with uncommitted edits of the user.
