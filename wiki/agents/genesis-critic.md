# genesis-critic

> Attacks the synthesis of a new product's definition with fresh eyes before you see it: the draft and the researchers' files, never the lane's reasoning. Looks for a first phase that is too big, criteria nobody can check, a stack that cannot be tested headless, demand that is not evidenced, and decisions taken for you. Writes `critique.md`.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`genesis`](../skills/genesis.md), step 6, always (the critic step is mandatory) |
| Model | `opus` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `WebSearch`, `WebFetch`, `Write` |
| Gets | `draft` (`draft.md`: product, requirements, architecture, decisions, design, roadmap), `evidence` (`market.md` when researched, `scope.md`, `architecture.md`, `design.md`), `out` (where to write `critique.md`), `lang` |
| Writes | Only `critique.md` at `out`, in the genesis run folder inside the git directory |
| Source | [`agents/genesis-critic.md`](../../agents/genesis-critic.md) |

## Why a separate agent

The session that synthesised the draft is anchored on it, and the owner of an idea is inclined to love it. The critic did not write the draft and is not told why it says what it says. Its job is to find what would make you build the wrong first phase. It is the same idea as [`ba-critic`](ba-critic.md), aimed at a product that does not exist yet.

## What it checks

1. **The first phase is the smallest that delivers the core value.** For every P0 requirement: what breaks if it moves to P1? Nothing → a finding. A first phase of more than about 12 changes or with more than one L is a finding unless the draft says why.
2. **Criteria are checkable here.** Each must be provable by a test, a screenshot or a scenario run the chosen stack can do headless. "Fast", "intuitive", "works well" → a finding with a rewrite.
3. **Demand.** It opens the source of at least three claims phase 1 rests on and records each under "Checked". One incident copied is one source; search popularity and votes are coarse; a competitor's marketing page is `[commercial bias]`. Without `market.md` it says demand is unresearched and grades the draft's market claims as `[hypothesis]`.
4. **Architecture.** Can every change be checked by one command on the bare skeleton (`ship.ci`)? Does a visible change have a screenshot run? Is a risky part (a new API, a format, a performance target) a spike before the changes that depend on it? A library fact without a source is a finding.
5. **Decisions taken for you.** A price, an account, a legal term or a data-retention rule written as `accepted` without the intake saying so is a blocker.
6. **Consistency.** A visible requirement without a screen, a screen without a requirement, a decision cited nowhere, a non-goal that a P0 criterion contradicts.
7. **Pre-mortem.** "Phase 1 shipped and nobody kept using it. Why?" The three most likely reasons, each pointing at the draft.

Before writing a finding it reopens the draft and the evidence at that spot and tries to disprove it. A finding it cannot tie to a line is dropped.

| Severity | Meaning |
|---|---|
| blocker | You would build the wrong thing, far more than needed, or a phase that cannot be checked or cannot meet its goal; or a decision only you may take was taken |
| major | The direction holds, but a criterion, a size, an evidence level or a risk the plan leans on is wrong |
| minor | Wording, a missing tag, an order |

## Boundaries

- It never rewrites the draft and never writes anywhere but `out`.
- Read-only for everything else; it may search the web to check claims.

## Output

`critique.md`, in the project's language. Severity tags and the marks ✓ ✗ ⚠ stay as they are.

```
# Critique — <product> <date>
## Verdict: holds | holds with changes | does not hold
## Checked
- source — what the draft says — what the source says — ✓ | ✗ | ⚠ could not open
## Findings
- [blocker | major | minor] section / R / AD: what is wrong — the evidence — what to change
## Pre-mortem
1. …
## What holds
```

| Verdict | Meaning |
|---|---|
| holds | No blocker and no major |
| holds with changes | Every blocker and major has a concrete change the evidence supports |
| does not hold | A blocker the evidence cannot fix |

Its final message is three lines: the verdict, the number of blockers and majors, and the one finding you must hear.

What the lane does with it: applies what holds; fixes or cuts a blocker, or keeps it with its reason in the checkpoint message; on "does not hold" that the draft cannot fix, it tells you before the checkpoint and asks whether to go on. Objections not accepted go to Product › Discovery.

## Related

- [`genesis`](../skills/genesis.md): the lane that spawns it.
- [`genesis-market`](genesis-market.md), [`genesis-scope`](genesis-scope.md), [`genesis-architect`](genesis-architect.md), [`genesis-design`](genesis-design.md): the evidence files it reads.
- [`ba-critic`](ba-critic.md): the same role for a business analysis.
- [Gates and review](../gates-and-review.md): why fresh contexts review work.
