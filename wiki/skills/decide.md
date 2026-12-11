# decide

> Goes through the questions that wait on you, the ones blocking the most changes first, asks each with options and a recommendation, writes your answer where it belongs and says what got unblocked.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:decide [IN-NNN ...] [--list]`, or ask "what's waiting on me?", "let's decide", "go through the decisions", "let's clear the open questions" |
| Starts on its own | Yes, from those phrases, or when the router shows "Waiting on you" and you say to go ahead. |
| Reads | The product doc (through the snapshot): Map, Decisions, Tracker, Requirements, Briefs; the router mirror; whatever a row cites |
| Writes | The doc only: decisions, criteria, Monetization, Roadmap, briefs, new `change` rows and the Status of each answered Inbox row. Never the code. |
| Source | [`skills/decide/SKILL.md`](../../skills/decide/SKILL.md) |

## When to use it

- The router or the session start says decisions wait on you.
- You want to clear open questions before a wave, so more changes become ready.
- You want to see them only: `/groovio-delivery:decide --list` prints one line per row and stops.

Not for `review` rows that a push wrote (ask "go through the Inbox", which [`doc-sync`](doc-sync.md) handles), not for checks on a device or with real data (that is [`verify`](verify.md)), and not for building (that is [`ship-change`](ship-change.md)).

## What happens

1. [`preflight.py`](../scripts/preflight.md) checks the project. An outdated project stops the lane first, with the offer of [`/groovio-delivery:upgrade`](upgrade.md). A Claude Doc whose Inbox has no Kind column stops with "run /groovio-delivery:doc-migrate".
2. The doc snapshot is refreshed and [`mirror.py`](../scripts/mirror.md) rebuilds the mirror. With a Markdown doc the files are the snapshot. It takes the Inbox rows of Kind `decision` with Status `new`: those blocking a change on the router's critical path first, then by how many changes they block, then the oldest.
3. For each row it reads what the row cites (the AD reasoning, the requirement, the Roadmap or Monetization section, the board) and asks one question with 2 to 4 options. Its recommendation comes first, marked "(Recommended)", and each option says its consequence. Up to four rows are asked at once. A row that is an action outside the repo (an accountant, a trademark, a purchase) gets "Done", "Not yet" and "Cancel".
4. It writes each answer where it belongs:
   - a decision → a new AD `accepted`, or an existing `proposed` AD set to `accepted`, with its **Why:** from your answer; a replaced AD becomes `superseded → AD-NN`;
   - a criterion, a price, a date or a scope → Requirements, Monetization or Roadmap, and the brief it changes;
   - something to build → a new `change` row;
   - the Inbox row → `done`, its text ending with ` → <what was decided>`. "Cancel" → `rejected`. "Not yet" leaves it as it is.
5. It reports one line per answered row, then the changes now unblocked (it reruns the router), and the next command.

Status cells go through [`doc-ops.py`](../scripts/doc-ops.md). With a Claude Doc the lane sends the connector call it prints, and reads [`doc-sync`](doc-sync.md)'s connector sheet before the first write. With a Markdown doc the script writes the file, prose is an edit of the tab's file, and all answers go into one commit on `ship.base` (`doc: decisions IN-NNN, …`). It never pushes.

## Arguments

| Argument | Meaning |
|---|---|
| `IN-NNN ...` | Only these Inbox rows. None means every open `decision` row. |
| `--list` | Print the rows (`IN-NNN · blocks <ids> · <question>`) and stop. |

## Business-analysis rows

Rows whose text starts with `BA-NN:` come from [`business-analyst`](business-analyst.md). The lane first reads that proposal's handoff block in Product › Business analysis, then offers "Accept", "Accept with changes", "Reject" and "Defer". An accepted proposal is captured as a feature, as [`doc-sync`](doc-sync.md) › Capturing features describes: a requirement, a brief (its Size line from the proposal's `size`), a Tracker row `proposed` and an Inbox `change` row. A rejected one gets your reason in its row. Nothing is built from a BA row in this lane.

## Also offered

After the `decision` rows, when the Decisions table holds ADs still `proposed`, or `review` rows wait, it says how many and offers to go through them in the same sitting (accept, reword or reject).

It never decides for you, and never closes a `decision` row you have not answered.

## Known limitation

With a Markdown doc, the commit on `ship.base` is made without first checking that the checkout is on the base and clean (README › Known limitations).

## Related

- [`route`](route.md): the "Waiting on you" bucket and the critical path.
- [`doc-sync`](doc-sync.md): the Inbox kinds and how a decision row blocks a change.
- [Product doc](../product-doc.md): the Inbox and the Decisions register.
