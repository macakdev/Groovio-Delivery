# decisions.py

> Everything that waits on your decision, on one page in your browser: click A, B or C, or write your own answer, press OK once, and the session goes on with it.

| | |
|---|---|
| Kind | Python, standard library; the page is `scripts/decisions.html`, one file without external resources |
| Called by | [`decide`](../skills/decide.md), [`design`](../skills/design.md), [`readiness`](../skills/readiness.md), [`genesis`](../skills/genesis.md), and [`ship`](../skills/ship.md) when several changes wait at gates |
| Reads | The doc snapshot (Tracker, Inbox, Decisions, Requirements, Briefs; for the details also Business analysis, Protocol and the archives) through [`mirror.py`](mirror.md) and [`route.py`](route.md); `.claude/ship/*/report.json` of workers stopped at a gate |
| Writes | The run folder `<git common dir>/groovio/decide/<date-time>/`; a gate's answer also into that worker's `report.json` (`gate.answer`). Never the doc: the lane writes the answers there. |
| Tests | [`tests/test_doc_scripts.py`](../../tests/test_doc_scripts.py) (`Decisions`) |
| Source | [`scripts/decisions.py`](../../scripts/decisions.py) |

## Usage

```sh
python3 -I scripts/decisions.py collect [<IN-NNN | AD-NN | change-id> …] [--empty] [--repo DIR]
python3 -I scripts/decisions.py serve <run> [--no-open] [--timeout MINUTES] [--repo DIR]
python3 -I scripts/decisions.py done <run>
```

## The page

- One card per decision, all on one page. What holds up the most comes first, and each card names the changes it blocks.
- Each option is a tile with a letter. It can carry a sentence, points for and against, figures, a small flow of boxes for an architecture, and a picture (a design variant), which a click enlarges.
- The recommended option is marked, with the reason under the tiles. **Fill in the recommendations** answers every untouched card that has one, and you change only what you disagree with.
- What blocks nothing (a proposed AD, a review row) is folded away at the end: open it when you have time, answer one by one, or accept all of them with one click. Leaving it alone is fine.
- Under every card: a field for your own answer or a note ("B, but without the header") and **Not yet**.
- "Accept with changes", "Reject" and "Reword it" need your words before they count, unless they are the recommendation and it says why.
- Keys: `A`–`F` picks and moves to the next open card, `↑` `↓` move, `⌘↵` (or `Ctrl` + `Enter`) sends.
- You may send only some of the answers: a card you did not touch stays open, and nothing is written for it.
- Every ID the doc defines (`AD-03`, `R-012`, `IN-004`, `BA-02`, `G2`, a change-id) is a link: a click shows what it is, its row and the text under its heading, and where it stands in the doc. With a Claude Doc there is a link that opens the doc and names the tab. IDs inside a detail open the same way.
- It is in the project's language, and light. **Dark mode** at the top switches it, and the browser remembers it for the next page.

## collect

Finds what waits and creates the run folder with `collected.json`:

| Kind | What |
|---|---|
| `gate` | A worker of a wave stopped at a gate and its question has no answer yet |
| `decision` | An Inbox row of Kind `decision`, Status `new`. The proposed AD it cites is part of it, not a second question. |
| `ad` | An AD still `proposed` that no such row asks about |
| `review` | An Inbox row of Kind `review` |

Gates come first and review rows last. In between: what holds the router's critical path, then by the number of changes that wait for it, directly or through other changes. A proposed AD or a review row that no open change waits for goes to the backlog at the end; the output names only its ids (`backlog`), its cards are complete without the model. Rows of Kind `verify` are checks, not decisions; they stay with [`verify`](../skills/verify.md).

With ids it takes only those rows and ADs, or whatever blocks those changes. `--empty` makes a run without items, for a lane that brings its own. `unprocessed` in the output lists runs whose answers were sent but never written into the doc, because the session ended.

The model then writes `items.json` next to it: the question in plain words, the options and the recommendation. The format is in `decisions.py --help`.

## serve

Checks the items, opens the page and waits. Every click is saved in `draft.json`, so a closed tab, a reload or a timeout loses nothing: `serve` with the same run shows the page as you left it. When you press OK, the answers are written to `answers.json` and printed, and the command ends. The lane runs it in the background, so its end is what wakes the session.

`--no-open` only prints the address. `--timeout` is in minutes, 480 by default.

The page never leaves your machine. The server listens on `127.0.0.1` only, on a random port, under a random secret path; it refuses any other host name, serves only the pictures named in the items, and stops when you send.

## done

Marks a run's answers as written into the doc.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Fine; for `serve`: the answers are printed |
| 1 | The items have errors, one per line |
| 2 | Nothing to read: no snapshot, no such run, no answers yet |
| 3 | The timeout passed without an answer |
| 4 | No page can be shown here: a remote or headless session, or no local port. The lane asks in the chat instead. |

## Related

- [`decide`](../skills/decide.md): the lane built around it.
- [Gates and review](../gates-and-review.md): what stops a worker.
