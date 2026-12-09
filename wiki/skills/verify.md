# verify

> Goes through what waits for your own check: shipped changes you agreed to verify after archive, on a real device, by playing, on a host machine or over days of real data. It installs the build when the project can, asks you each item, and turns a failure into a fix or a change.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:verify [IN-NNN ...] [--list] [--install]`, or say "what should I verify?", "let's verify on the device", "install the build for me", "let's go through the verifications" |
| Starts on its own | Yes, from those phrases, and when the router shows "To verify" and you say to go ahead. |
| Reads | The product doc (through the snapshot), the router mirror's Inbox, each change's `design.md` (Verification section and Done when) |
| Writes | The state and result of each answered `verify` row in Map › Inbox; with a Markdown doc, one commit on the base. Never pushes. |
| Source | [`skills/verify/SKILL.md`](../../skills/verify/SKILL.md) |

## When to use it

- The router or SessionStart says verifications are waiting.
- You want the current build on your device to try it.
- You found something wrong in a shipped change and want it recorded against its row.

A change reaches this queue only when you agreed, before it was built, to verify it after archive ([`ship-change`](ship-change.md) asks this up front). Nothing here is decided for you, and a row is closed only on your word.

Not for decisions: use [`decide`](decide.md). Not for publishing a build: use [`release`](release.md).

## What happens

1. **Preflight.** [`preflight.py`](../scripts/preflight.md) checks the project; an outdated project stops first. The snapshot is refreshed and [`mirror.py`](../scripts/mirror.md) rebuilds the mirror.
2. **What waits.** The open `verify` rows of the Inbox, oldest first, grouped by where they are checked (the same device, the same build). Nothing waiting: it says so and stops.
3. **Put it in your hands.** With `ship.device` (a command that installs or opens the build where you verify: a phone, a simulator, a local URL), it runs once for the whole batch, on a clean `ship.base`, in a check slot when `ship.heavy` matches it ([`ship-lock.sh`](../scripts/ship-lock.md)). A failure shows its last 20 lines and stops. Without the key you get one line on how to run the project by hand.
4. **Ask**, up to four rows at a time, each with what to do and what you should see: **OK**, **Bug** (say what you saw; a screenshot is welcome), **Later**, or **No need to verify**. A row that needs days of real data, whose date has not come, is only listed with its date.
5. **Record** each answer with [`doc-ops.py`](../scripts/doc-ops.md):
   - OK or No need: the row is `done`, with the result appended;
   - Later: unchanged;
   - Bug: the row stays open with the finding appended. A small defect continues in [`fix`](fix.md) when you agree; a wrong behaviour or a missing state becomes a new `change` row naming the change it corrects. An archived change is never reopened.
6. **Report:** one line per answered row, what failed and where it went, what still waits, and the router's next line.

## Arguments

| Argument | Meaning |
|---|---|
| `IN-NNN ...` | Only these Inbox rows. None: every open `verify` row. |
| `--list` | Print the rows (`IN-NNN · <change-id> · <what to check>`) and stop. |
| `--install` | Only put the current build where you can try it (`ship.device`), then stop. |

## Known limitation

With a Markdown doc, `verify` commits its doc edits on the base branch without first checking that the checkout is on the base and clean (README › Known limitations).

## Related

- [Gates and review](../gates-and-review.md): what the agent checks itself before archive, and what is left for you.
- [`ship-change`](ship-change.md): where verification is agreed, before any code.
- [`fix`](fix.md): where a small defect found here goes.
- [Configuration](../configuration.md): `ship.device`.
