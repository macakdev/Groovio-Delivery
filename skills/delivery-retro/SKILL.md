---
name: delivery-retro
description: Delivery retrospective — measure how the groovio-delivery framework did on this project (sessions, cost, stream failures, doc overhead, gates, refusals, cycle times, work outside the pipeline) and write an insights report with recommendations for the plugin.
when_to_use: Only when the user asks for it — "retro", "how are we doing?", "audit the delivery", "measure how the framework works"; in Slovak „retro“, „ako nám to ide?“, „audit delivery“, „zmeraj, ako funguje framework“. It reads hundreds of MB of session logs, so never on your own.
argument-hint: "[--since YYYY-MM-DD] [--out DIR]"
---

# Delivery retro

Arguments: `$ARGUMENTS`. Recommended every two weeks.

**Language and labels.** The names of tabs, columns and values below are the English labels. The project's doc uses the labels of its language (`ship.lang`, `python3 -I "<plugin root>/scripts/language.py" lang`): read those. Speak to the user in that language and write the report in it.

## Steps

1. **Up to date:** `python3 -I "<plugin root>/scripts/project-check.py"`. `outdated:` or `blocking:` lines → print them first (the project is outdated: `/groovio-delivery:upgrade`), then go on; `notice:` lines are one line of the report.
2. **Measure:** `python3 -I "<plugin root>/scripts/retro.py" --repo "$CLAUDE_PROJECT_DIR" [--since …] --samples 3`. It reads the project's Claude Code sessions and git history and prints JSON; it writes nothing. Default `--since` = the date of the newest report in the output folder, so reports do not overlap. Then `python3 -I "<plugin root>/scripts/usage.py" --repo "$CLAUDE_PROJECT_DIR" --since <the same date>`: what the ship workers cost per change (models, calls, the context they ended with, weight and API price) and the heaviest 5-hour window per day. The same command with `--roles`: where the whole price went (the main thread by lane, workers, reviewers, other agents) and what one archived change cost with its share of the main thread; judge a saving by that last number, never by the workers alone. Then `python3 -I "<plugin root>/scripts/forecast.py" calibrate` (add `--all` when the user asks about every project): how far the forecasts were from the actual costs (the share inside the range, bias, mean absolute error), per size and model, and the categories of the differences with their reasons.
3. **State:** run the router (`/route` steps 2–3; Markdown doc: nothing to export) and count the Map › Inbox rows per Kind and Status from the mirror's `inbox` (`type`, `state`) it just rebuilt.
4. **Compare** with the previous report in the output folder, when there is one: what moved (cycle time, stream failures, the share of design-gate stops, doc share of tool output, `guide` calls (Claude Docs only), refusals, commits outside the pipeline, the prompt patterns `retro.py` counts: freeze complaints, "no spec", "skip the tests", "deploy", in English and Slovak — „zamrzol“, „netreba spec“, „testy nepúšťaj“).
5. **Write** `<out>/<today>-retro.md` in the project's language (default `--out`: `docs/delivery-retro/` in the project): a one-paragraph verdict with numbers, a metrics table with the previous values beside them, what works, what does not (each with its number and evidence), a **Cost** section (the roles and the price of one archived change, now and before), a **Forecast** section (the share inside the range, bias and error now and before; the categories that keep coming back, each with what would prevent it: a brief line, a Size rule, a check, a split), and recommendations for the plugin ranked by benefit/effort, each naming the file to change. Prompt samples are paraphrased, never quoted when they are profane; no personal data (accounts, IDs, crash dumps).
6. **Report** in chat: the file path and the three biggest findings, one line each. Nothing is committed unless the user asks.
