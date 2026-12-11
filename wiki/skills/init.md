# init

> Sets a project up for groovio-delivery in one conversation: the language, where the product doc lives, the checks, the `ship:` block, the doc skeleton, and one local commit. The first thing a new user runs.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:init [--lang <code>] [--doc <folder>\|claude-doc] [--dry-run]`, or say "set up groovio", "init delivery", "use this plugin here", "start a product doc for this repo" |
| Starts on its own | Yes, from those phrases, and when another lane stopped because `CLAUDE.md` has no `Product doc:` line. |
| Reads | The repository: build files, scripts, existing `CLAUDE.md`, `.gitignore`, `openspec/config.yaml` |
| Writes | The `ship:` block in `openspec/config.yaml`, the `Product doc:` (and optional `Design canvas:`) line in `CLAUDE.md`, `.gitignore` lines, `.claude/doc-state.json`, the doc skeleton (a Markdown folder, or a new Claude Doc), `.claude/groovio-locale.json` for a language without a built-in locale, and two local commits. Never pushes. |
| Source | [`skills/init/SKILL.md`](../../skills/init/SKILL.md) |

## When to use it

- A repository that has never used the plugin: no `Product doc:` line, no `ship:` block.
- Another lane stopped with "CLAUDE.md has no line Product doc".

Not for a project that is already set up: `init` sees the `ship:` block or the `Product doc:` line, offers [`upgrade`](upgrade.md) and stops. It never overwrites either. Not for defining a whole new product from an idea: that is [`genesis`](genesis.md), which runs this setup itself. Not for changing the plugin itself.

## What happens

1. **Look.** [`init.py`](../scripts/init.md) `detect` reads the repository: the stack (Make, npm/pnpm/yarn/bun, Go, Cargo, pytest, Xcode, Godot), the check commands it found, the base branch, and what already exists. Not a git repository: it offers `git init` and waits. It also checks the OpenSpec CLI (2.0 or newer); when it is missing you are told how to install it, and setup goes on.
2. **Ask, in one message**, up to four questions, skipping what the arguments already answered:
   - the **language** of the conversation, the doc and the OpenSpec artifacts (English by default, Slovak, or any other);
   - **where the product doc lives**: a Markdown folder in the repo (default `product/`) or a Claude Doc;
   - a **Design canvas** for screen designs: yes, later, or no (yes is offered only when the Artifact tool is available);
   - the **full check command**, only when detection could not find it.
3. **A language without a locale.** The English locale is translated into `.claude/groovio-locale.json` and checked with [`language.py`](../scripts/language.md) until it says `ok`. You see the tab names and Tracker states in one line. See [Languages](../languages.md).
4. **Apply.** You see the `ship:` block, then [`init.py`](../scripts/init.md) `apply` writes it with the doc skeleton, the `CLAUDE.md` lines and the `.gitignore` lines. For a Claude Doc, the doc is created first through the connector. Keys the project has no real command for are left out, never guessed.
5. **The heavy-command gate.** When `ship.heavy` was written, [`heavy-gate.py`](../scripts/heavy-gate.md) `--test` runs against the project's real commands. Full test runs and builds must be refused; lint, read-only and install commands must pass. The regex is adjusted until they do. See [Shared machine](../shared-machine.md).
6. **What only you know.** One short paragraph for Product, the gates of Delivery › Protocol, and each tab's "For the agent" line. At most one question; a tab you have nothing for keeps its "Nothing yet." line.
7. **Commit** on the current branch: `chore: groovio-delivery <version> (init)`. Then the sync state is stamped and committed alone as `chore: doc-push`. The checkout ends clean.
8. **What is next**, in at most four lines: describe your first feature, or run `genesis` to define a whole new product at once, then `route`, `ship-change` or `ship-wave`.

The script calls, with paths relative to the plugin root (useful to see what `init` would propose before running it):

```sh
python3 -I scripts/init.py detect
python3 -I scripts/init.py apply --lang en --doc product/ --set ui.run='make ui-smoke'
python3 -I scripts/heavy-gate.py --test 'make ci' 'make lint'
```

## Arguments

| Argument | Meaning |
|---|---|
| `--lang <code>` | The project's language. Skips the language question. |
| `--doc <folder>` or `--doc claude-doc` | Where the product doc lives. Skips that question. |
| `--dry-run` | Detect, ask and show the block. Nothing is written, nothing committed. |

## Stops

- Not a git repository: `git init` is offered, nothing else happens until you agree.
- Already set up: offers `/groovio-delivery:upgrade` and stops.
- A Claude Doc needs the Claude Docs connector in the session.

## After init

Start a new session: the hooks see the project only from SessionStart on. See [Hooks](../hooks.md).

`init` writes only the skeleton and what you told it in step 6. The skeleton's Tracker already has the cost columns `Model`, `Forecast` and `Actual` ([Cost](../cost.md)). Requirements and briefs come later from you, through [`doc-sync`](doc-sync.md) (capturing features), or all at once for a new product through [`genesis`](genesis.md).

## Related

- [Getting started](../getting-started.md): the first run, end to end.
- [Configuration](../configuration.md): every `ship:` key `init` may write.
- [Product doc](../product-doc.md): the two backends and the tab structure.
- [`init.py`](../scripts/init.md), [`language.py`](../scripts/language.md), [`heavy-gate.py`](../scripts/heavy-gate.md): the scripts behind this lane.
- [`upgrade`](upgrade.md): for a project that is already set up.
