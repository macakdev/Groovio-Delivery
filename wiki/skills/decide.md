# decide

> Puts everything that waits on your decision on one page in your browser, the ones blocking the most changes first, each with options and a recommendation. You click and press OK; it writes your answers where they belong and says what got unblocked.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:decide [IN-NNN | AD-NN | <change-id> ...] [--list]`, or ask "what's waiting on me?", "let's decide", "go through the decisions", "let's clear the open questions" |
| Starts on its own | Yes, from those phrases, or when the router shows "Waiting on you" and you say to go ahead. |
| Reads | The product doc (through the snapshot): Map, Decisions, Tracker, Requirements, Briefs; the router mirror; whatever a row cites |
| Writes | The doc only: decisions, criteria, Monetization, Roadmap, briefs, new `change` rows and the Status of each answered Inbox row. Never the code. |
| Source | [`skills/decide/SKILL.md`](../../skills/decide/SKILL.md) |

## When to use it

- The router or the session start says decisions wait on you.
- You want to clear open questions before a wave, so more changes become ready.
- You want to see them only: `/groovio-delivery:decide --list` prints one line per item and stops.

Not for checks on a device or with real data (that is [`verify`](verify.md)), and not for building (that is [`ship-change`](ship-change.md)).

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. An outdated project stops the lane first, with the offer of [`/groovio-delivery:upgrade`](upgrade.md). A Claude Doc whose Inbox has no Kind column stops with "run /groovio-delivery:doc-migrate".
2. The doc snapshot is refreshed and [`mirror.py`](../scripts/mirror.md) rebuilds the mirror. With a Markdown doc the files are the snapshot. [`decisions.py collect`](../scripts/decisions.md) then finds what waits: Inbox rows of Kind `decision`, ADs still `proposed`, `review` rows, and workers of a wave stopped at a gate. What holds the router's critical path comes first, then what blocks the most changes.
3. For each one it reads what it cites (the AD reasoning, the requirement, the Roadmap or Monetization section, the board) and prepares one question with 2 to 4 options, their consequences and a recommendation with its reason. [The page](../scripts/decisions.md#the-page) opens in your browser with all of them. You click A, B or C, write your own answer or leave "Not yet", and press OK once. A single simple question is asked in the chat instead, and so is everything in a remote or headless session.
4. The moment you press OK it writes each answer where it belongs, without asking again:
   - a decision → a new AD `accepted`, or an existing `proposed` AD set to `accepted`, with its **Why:** from your answer; a replaced AD becomes `superseded → AD-NN`;
   - a criterion, a price, a date or a scope → Requirements, Monetization or Roadmap, and the brief it changes;
   - something to build → a new `change` row;
   - a `proposed` AD → `accepted`, or `rejected` with your reason; a `review` row → `done`, reworded when you asked for it;
   - a gate → the worker's `report.json`; the session that runs the wave goes on with it;
   - the Inbox row → `done`, its text ending with ` → <what was decided>`. "Cancel" → `rejected`. "Not yet" and a card you did not touch leave it as it is.
5. It reports one line per answered row, then the changes now unblocked (it reruns the router), and the next command.

Status cells go through [`doc-ops.py`](../scripts/doc-ops.md). With a Claude Doc the lane sends the connector call it prints, and reads [`doc-sync`](doc-sync.md)'s connector sheet before the first write. With a Markdown doc the script writes the file, prose is an edit of the tab's file, and all answers go into one commit on `ship.base` (`doc: decisions IN-NNN, …`). When the checkout is not on the base, or the doc folder already held other uncommitted changes, it leaves its edits uncommitted and says so. It never pushes.

## Arguments

| Argument | Meaning |
|---|---|
| `IN-NNN`, `AD-NN`, `<change-id>` | Only these rows and decisions, or whatever blocks these changes. None means everything that waits. |
| `--list` | Print one line per item (`<id> · blocks <ids> · <question>`) and stop. |

## Business-analysis rows

Rows whose text starts with `BA-NN:` come from [`business-analyst`](business-analyst.md). The lane first reads that proposal's handoff block in Product › Business analysis, then offers "Accept", "Accept with changes" and "Reject" ("Not yet" defers it). An accepted proposal is captured as a feature, as [`doc-sync`](doc-sync.md) › Capturing features describes: a requirement, a brief (its Size line from the proposal's `size`), a Tracker row `proposed` and an Inbox `change` row. A rejected one gets your reason in its row. Nothing is built from a BA row in this lane.

## What it never does

It never decides for you, and never closes a `decision` row you have not answered.

## Related

- [`decisions.py`](../scripts/decisions.md): the page itself, its keys and its files.
- [`route`](route.md): the "Waiting on you" bucket and the critical path.
- [`doc-sync`](doc-sync.md): the Inbox kinds and how a decision row blocks a change.
- [Product doc](../product-doc.md): the Inbox and the Decisions register.
