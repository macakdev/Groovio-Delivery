# fix

> A quick fix or a small polish straight on the base branch: no OpenSpec, no change, no ticket. The checks still run, and the commit carries trailers so the doc and the next release record it.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:fix <what to fix> [--no-tests]`, or say "just fix it", "no spec needed", "small tweak", "… doesn't work", or send a crash report or a screenshot of a glitch |
| Starts on its own | Yes, from those phrases and reports. |
| Reads | The code, the `ship:` block, the product doc's labels |
| Writes | One commit per fix on the base branch, with trailers. Nothing in the product doc. Never pushes. |
| Source | [`skills/fix/SKILL.md`](../../skills/fix/SKILL.md) |

## When to use it

- A bug you want fixed now, without a spec.
- A small visual or wording tweak.
- Several small things in one message: each becomes its own fix and its own commit.

Changing an acceptance criterion or deviating from a board is fine in a fix: the trailers record it.

## When it is not a fix

The lane stops in one line and names the alternative when the request:

- adds a capability no requirement describes, or needs more than about one screen or one module: use [`ship-change`](ship-change.md);
- contradicts an architecture decision: it needs a new decision, asked in one line, or a change;
- needs a new board or several variants to choose from: use [`design`](design.md) first.

## What happens

1. **Preflight.** [`preflight.py`](../scripts/preflight.md) checks the project. An outdated project stops first, with the offer of [`upgrade`](upgrade.md).
2. **Git.** The main checkout must be on `ship.base`, with nothing else staged. Untracked files you are working on are left alone.
3. **Find the cause** before changing code: read the code, reproduce it with a test, or with a `ship.ui.run` screenshot when it is visual. You get the cause in one line.
4. **Fix it**, with a regression test when the bug is in logic.
5. **Check.** `ship.ci` runs inside a check slot through [`ship-check.sh`](../scripts/ship-check.md). A visible fix also runs `ship.ui.run`, and the agent reads the screenshot of the fixed screen itself, in light and dark when the product has both. Reproducing with one test file runs under [`ship-lock.sh`](../scripts/ship-lock.md).
6. **Commit** on the base branch, in English, with the trailers below.
7. **Report** in two lines: the cause and the fix, the commit, and for a visible fix the screenshot that was looked at.

## Arguments

| Argument | Meaning |
|---|---|
| `<what to fix>` | Your description. Screenshots welcome. |
| `--no-tests` | Skips only the slow steps (`ship.hooks` entries and UI flows) and says so in the commit body. `ship.ci` still runs. Saying "don't run the tests" has the same effect. |

## The commit

```
fix: <what changed for you, one line>

<optional body: the cause in one or two sentences>

Delivery: fix
Doc: R-NNN "<old criterion words>" → "<new criterion words>"
Board: <Screen.State>
```

- `Delivery: fix` is always there.
- `Doc:` only when a written acceptance criterion changed.
- `Board:` only when the UI now differs from that board. You are offered `/groovio-delivery:design <Screen.State>` in half a line if you want the canvas to follow.

The next [`doc-push`](doc-push.md) applies the `Doc:` and `Board:` trailers to the product doc without asking, and [`release`](release.md) lists the fix in Journal › Releases. `ship.docs` pages are updated in the same commit when a documented feature changed visibly.

## Related

- [`ship-change`](ship-change.md): for anything bigger than a fix.
- [`release`](release.md): collects fixes by their `Delivery: fix` trailer. The fix lane never offers a deploy on its own.
- [Shared machine](../shared-machine.md): why checks wait for a slot.
- [Product doc](../product-doc.md): where the trailers end up.
