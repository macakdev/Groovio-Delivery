# genesis-scope

> Turns a new product idea into candidate requirements with checkable criteria and cuts the smallest first phase that delivers the core value: segments and jobs, first and core value as events, P0/P1/P2, non-goals, and what exists already. Writes `scope.md`.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 4, in one message with the three other researchers |
| Model | `sonnet` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `Bash`, `Write` |
| Gets | `intake` (`intake.md`), `out` (where to write `scope.md`), `lang`, `repo` (the repository, may be empty; read only) |
| Writes | Only `scope.md` at `out`, in the genesis run folder inside the git directory |
| Source | [`agents/genesis-scope.md`](../../agents/genesis-scope.md) |

## Why a separate agent

Every feature costs its builder once and its owner forever, and a first phase that tries everything ships nothing. This agent's one job is the cut. It works from the intake alone, in parallel with the market, architecture and design researchers, and never sees the lane's reasoning.

## What it does

It reads the intake once, and the repo and whatever the intake says exists (code, a template, designs) read only and narrowly (`grep -rln`, then ranges).

1. **Segments and jobs.** Who uses it, who pays, the job each segment hires the product for. The user who owns the product counts as a segment when they will use it themselves.
2. **Value moments.** First value (the first moment a new user gets what they came for) and core value (the habit), as concrete events in the product: "the first exported PDF", "the third note in a week".
3. **Candidate requirements.** One per capability a user perceives: a title, one sentence and **2–5 acceptance criteria** written as checkable statements, each becoming one OpenSpec scenario. No "works well" or "is fast": it says how the result is seen or measured.
4. **The cut.** P0 is the smallest set that delivers first value and core value to the paying segment, nothing else; P1 is what makes it worth paying for after that; P2 later. Non-goals, each with why. For every P0 requirement it says what would happen if it were left out; if nothing bad, it is not P0.
5. **What exists, improve, new.** Per requirement: does something already cover it (the repo, a template, the platform, an open-source library, the user's other work), does it need improving, or is it new. Reuse is the default.
6. **Rough size** of each P0 requirement: S ≤ 2 days, M ≤ 1 week, L more, of AI-first work, and what makes an L one.

## Boundaries

- Read only, except `out`.
- Never the product doc, never the other researchers' files.

## Output

`scope.md`, in the project's language:

```
# Scope — <idea> <date>
## TL;DR — phase 1 in three lines, its size, what it leaves out
## Segments and jobs
## Value moments — first value, core value
## Requirements — per candidate: R? title · priority · sentence · criteria (2–5) · exists / improve / new · size
## Phase 1 — the P0 list and why each is P0
## Non-goals
## Assumptions — what the intake did not say and you assumed
```

Its final message is three lines: the number of P0 requirements and their total size, the requirement it was least sure to keep in phase 1, and the biggest assumption.

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it and turns the candidates into `R-NNN` in the synthesis.
- [`genesis-market`](genesis-market.md), [`genesis-architect`](genesis-architect.md), [`genesis-design`](genesis-design.md): the researchers beside it.
- [`genesis-critic`](genesis-critic.md): checks that the first phase is the smallest that delivers the core value.
- [Product doc](../product-doc.md): requirements and their criteria.
