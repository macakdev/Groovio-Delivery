#!/usr/bin/env python3
"""Forecast, model router and actual cost of OpenSpec changes.

    forecast.py estimate [<change-id> …] [--all] [--plan FILE] [--freeze] [--inline MODEL] [--parallel N] [--json]
                         [--repo DIR]
    forecast.py model <change-id> [--json] [--repo DIR]
    forecast.py actual <change-id> [--pack DIR] [--projects-dir DIR] [--json] [--repo DIR]
                       [--category KEY --reason TEXT] [--write]
    forecast.py cells <change-id> … | --all [--json] [--repo DIR]
    forecast.py calibrate [--all] [--with DIR …] [--json] [--repo DIR]

estimate: what a change will cost at API price (USD) and in raw tokens, before it is built. Inputs: the
brief's `**Size:** S|M|L [(tag)]` line (no size: M, with a warning), the model the router picks, and
whether the change is visible (it names boards: evidence and a reviewer). The price comes from the
archived changes of this project and of every project with the plugin installed (their `## Cost`
sections), per bucket (size, model, visible) once a bucket has 5 of them; before that from priors
measured on 60 changes built by Sonnet workers (see PRIORS). `--all`: every change not archived, rejected or
paused, with totals, the critical path, the rounds a wave of `--parallel N` needs and the 5-hour
windows at `ship.budget`. `--plan`: the changes of a genesis plan.json instead of the Tracker.
`--freeze` writes `<main checkout>/.claude/ship/<id>/forecast.json` once, at the claim; a frozen
forecast is never rewritten, so the variance measures the forecast, not a revision of it.
`--inline MODEL`: the change is built inline by /ship-change in a session of MODEL (one main context,
not two fresh workers): the forecast takes that model and the `inline` mode, whose buckets are kept
apart, so inline runs never calibrate a wave's forecasts and the other way round.

model: the router. The Tracker's `Model` cell, when the user filled it, wins (`user`). Otherwise the
narrow rule of `skills/ship`: `ship.models.heavy` (default opus) for a `spike-*` change or a size tag
spike, protocol, format, journal or performance; `ship.models.default` (default sonnet) for the rest.
A change that "feels big" is never a reason: an opus worker cost about 6.3M weight against 1.8M for
sonnet in 2026-11, and one project ran 23 of 23 workers on opus before the rule was narrowed.

actual: what the change cost (usage.py --change: its workers and reviewers, or inline the main
session that built it), against the frozen forecast, with the facts that explain a difference
(workers beyond two, gates, reviewer, tasks and files planned against done), and whether it fell
inside the forecast's range. Beyond the variance threshold (`ship.forecast.variance`, default 100 %:
above double or below half of the forecast) the model names a category and one sentence; `--write` then writes the `## Cost` section into openspec/changes/<id>/design.md, before
archive. Categories: scope, rework, gate, restart, context, model, estimate, env, other.

cells: the Tracker's `Model`, `Forecast` and `Actual` cells of an archived change, from its `## Cost`:
the model that built it, the forecast frozen at the claim (the planned one may name another model or
price) and the actual cost with its difference from that forecast. As arguments for `doc-ops.py cell`.

calibrate: forecast accuracy from the `## Cost` sections of archived changes: per bucket the median,
p25 and p75 of the actual price, the share of changes inside their forecast's range, the bias and the
mean absolute error of the forecasts, and the categories of the differences with their reasons.

Exit: 0; 1 `actual --write` over the threshold without a category and a reason, or a bad category;
2 a change or a plan that cannot be read. Standard library only.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import math
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402
import mirror as mirror_mod  # noqa: E402
import usage  # noqa: E402

# USD at API price per change for a sonnet worker pair (propose + apply), by size: p25, median and between
# p75 and p90 of 60 changes shipped by sonnet workers from 2026-11-24 to 2026-12-22 (p25 1.41, p50 2.38,
# p75 3.43, p90 5.19). Opus: the price ratio (2) times longer runs, so 3; only 5 such changes, too few to
# measure it. Fable costs twice as much as opus, haiku a tenth to a half of sonnet, by the prompt's length.
PRIORS = {'S': 1.4, 'M': 2.4, 'L': 4.5}
MODEL_FACTOR = {'sonnet': 1.0, 'opus': 3.0, 'fable': 6.0, 'haiku': 0.33}
VISIBLE_FACTOR = 1.2           # evidence and a reviewer
# The range around a forecast from priors. The p25 and p75 of the 60 changes (0.6 and 1.45) held only 44 % of 75
# later archived changes; this band holds 55 %.
BAND = (0.55, 1.6)
# medians of the same data for sonnet and opus; fable and haiku from their price against those
TOK_PER_USD = {'sonnet': 2.8e6, 'opus': 2.2e6, 'fable': 1.5e6, 'haiku': 8.5e6}
MIN_BUCKET = 5
WIDE_BUCKET = 20               # below this many changes the range is never narrower than BAND
VARIANCE = 100.0               # %, `ship.forecast.variance`: beyond double or half a change says why
TAGS = ('spike', 'protocol', 'format', 'journal', 'performance')
CATEGORIES = ('scope', 'rework', 'gate', 'restart', 'context', 'model', 'estimate', 'env', 'other')
DONE = {'archived', 'rejected', 'paused', 'other'}


def short(model):
    m = (model or '').lower()
    for k in ('haiku', 'sonnet', 'opus', 'fable'):
        if k in m:
            return k
    return m or 'sonnet'


def models_cfg(ship):
    m = ship.get('models') if isinstance(ship.get('models'), dict) else {}
    return short(m.get('default') or 'sonnet'), short(m.get('heavy') or 'opus')


def threshold(ship):
    f = ship.get('forecast') if isinstance(ship.get('forecast'), dict) else {}
    try:
        limit = float(f.get('variance', VARIANCE))
    except (TypeError, ValueError):
        return VARIANCE
    return limit if limit > 0 else VARIANCE


def beyond(usd, forecast, limit):
    """`over`, `under` or `ok`: the actual price against the forecast, the same factor both ways
    (limit 100 %: above double or below half)."""
    if not forecast:
        return 'ok'
    factor = 1 + limit / 100
    return 'over' if usd > forecast * factor else 'under' if usd < forecast / factor else 'ok'


def in_range(usd, low, high):
    return 'below' if usd < low else 'above' if usd > high else 'inside'


def route_model(change, ship):
    """(model, reason) for a change dict with id, tag and an optional user `model`."""
    default, heavy = models_cfg(ship)
    if change.get('model'):
        return short(change['model']), 'user'
    if change['id'].startswith('spike-'):
        return heavy, 'spike'
    if change.get('tag') in TAGS:
        return heavy, change['tag']
    return default, 'default'


# ---- the ## Cost section ---------------------------------------------------------------------------------

COST_RE = {
    'forecast': re.compile(r'^- forecast:\s*(?P<size>[SML])(?:\s*\((?P<tag>\w+)\))?\s*·\s*(?P<model>\w+)'
                           r'(?P<inline>\s*·\s*inline)?(?P<visible>\s*·\s*visible)?\s*·\s*\$(?P<usd>[\d.]+)'
                           r'\s*·\s*(?P<tok>[\d.]+)M tok', re.M),
    'actual': re.compile(r'^- actual:\s*\$([\d.]+)\s*·\s*([\d.]+)M tok(.*)$', re.M),
    'range': re.compile(r'^- range:\s*\$([\d.]+)–([\d.]+)', re.M),
    'category': re.compile(r'^- category:\s*(\S+)', re.M),
    'reason': re.compile(r'^- reason:\s*(.+)$', re.M),
}


def cost_section(text):
    m = re.search(r'^## Cost\s*$(.*?)(?=^## |\Z)', text, re.M | re.S)
    return m.group(1) if m else None


def parse_cost(text):
    body = cost_section(text)
    if body is None:
        return None
    f, a = COST_RE['forecast'].search(body), COST_RE['actual'].search(body)
    if not f or not a:
        return None
    rest = a.group(3)
    am = collections.Counter({k: int(n) for k, n in re.findall(r'(haiku|sonnet|opus|fable)×(\d+)', rest)})
    cat, reason = COST_RE['category'].search(body), COST_RE['reason'].search(body)
    # how it was built: the actual line says it (`· wave ·` / `· inline ·`), else the forecast line
    m = re.match(r'\s*·\s*(wave|inline)\b', rest)
    mode = m.group(1) if m else ('inline' if f.group('inline') else 'wave')
    # a section from before 1.3 has no range line: today's band around its forecast
    r = COST_RE['range'].search(body)
    usd = float(f.group('usd'))
    low, high = (float(r.group(1)), float(r.group(2))) if r else (usd * BAND[0], usd * BAND[1])
    return {'low': low, 'high': high,'size': f.group('size'), 'tag': f.group('tag') or '', 'model': f.group('model'),
            'visible': bool(f.group('visible')), 'mode': mode,
            'forecast': float(f.group('usd')), 'forecastTok': float(f.group('tok')) * 1e6,
            'usd': float(a.group(1)), 'tok': float(a.group(2)) * 1e6,
            'actualModel': am.most_common(1)[0][0] if am else f.group('model'),
            'models': ', '.join(sorted(am)) or f.group('model'),
            'category': cat.group(1) if cat and cat.group(1) not in lib.NONE else '',
            'reason': reason.group(1).strip() if reason and reason.group(1).strip() not in lib.NONE else ''}


def installed_projects():
    try:
        with open(os.path.expanduser('~/.claude/plugins/installed_plugins.json'), encoding='utf-8') as f:
            installed = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for key, rows in installed.get('plugins', {}).items():
        if key.split('@')[0] != 'groovio-delivery':
            continue
        for row in rows:
            p = row.get('projectPath')
            if p and os.path.isdir(p) and p not in out:
                out.append(p)
    return out


def archive_costs(repo):
    out = []
    for path in sorted(glob.glob(os.path.join(lib.top(repo), 'openspec', 'changes', 'archive', '*', 'design.md'))):
        try:
            with open(path, encoding='utf-8') as f:
                c = parse_cost(f.read())
        except OSError:
            continue
        if c:
            c['change'] = re.sub(r'^\d{4}-\d{2}-\d{2}-', '', os.path.basename(os.path.dirname(path)))
            c['repo'] = os.path.basename(lib.top(repo))
            out.append(c)
    return out


def history(repo, pool):
    """(this project's costs, the pooled costs of every installed project and --with)."""
    own = archive_costs(repo)
    others = []
    me = os.path.realpath(lib.top(repo))
    for p in pool:
        if os.path.realpath(p) != me:
            others += archive_costs(p)
    return own, own + others


# ---- estimate --------------------------------------------------------------------------------------------

def bucket_stats(rows):
    xs = sorted(r['usd'] for r in rows)
    q = statistics.quantiles(xs, n=4) if len(xs) > 1 else [xs[0], xs[0], xs[0]]
    tok = statistics.median(r['tok'] / r['usd'] for r in rows if r['usd'])
    return statistics.median(xs), q[0], q[2], tok


def estimate(change, ship, own, pooled, inline=None):
    """The forecast of one change dict: id, size, tag, boards, model (user).

    `inline`: the model of the session that builds it inline (/ship-change). An inline build is one main
    context, not two fresh workers, so it has its own buckets (mode `inline`) and never calibrates a wave."""
    warn = []
    size = change.get('size') or ''
    if size not in PRIORS:
        warn.append(f'{change["id"]}: the brief has no size line (S, M or L); M assumed')
        size = 'M'
    model, why = (short(inline), 'session') if inline else route_model(change, ship)
    mode = 'inline' if inline else 'wave'
    visible = bool(change.get('boards'))
    base = dict(change=change['id'], size=size, tag=change.get('tag', ''), model=model, modelReason=why,
                mode=mode, visible=visible)
    for rows, label in ((own, 'project'), (pooled, 'pooled')):
        for exact in (True, False):
            b = [r for r in rows if r['size'] == size and r['actualModel'] == model and r.get('mode', 'wave') == mode
                 and (not exact or r['visible'] == visible)]
            if len(b) >= MIN_BUCKET:
                med, lo, hi, tpu = bucket_stats(b)
                if len(b) < WIDE_BUCKET:  # a handful of changes does not know its own spread yet
                    lo, hi = min(lo, med * BAND[0]), max(hi, med * BAND[1])
                factor = 1.0 if exact else (VISIBLE_FACTOR if visible else 1 / VISIBLE_FACTOR) ** 0.5
                return dict(base, usd=round(med * factor, 2), low=round(lo * factor, 2), high=round(hi * factor, 2),
                            tok=round(med * factor * tpu), source=f'{label} n={len(b)}'), warn
    usd = PRIORS[size] * MODEL_FACTOR.get(model, 1.0) * (VISIBLE_FACTOR if visible else 1.0)
    return dict(base, usd=round(usd, 2), low=round(usd * BAND[0], 2), high=round(usd * BAND[1], 2),
                tok=round(usd * TOK_PER_USD.get(model, 2.8e6)), source='priors'), warn


def forecast_line(e):
    tag = f' ({e["tag"]})' if e.get('tag') else ''
    mode = ' · inline' if e.get('mode') == 'inline' else ''
    vis = ' · visible' if e.get('visible') else ''
    return (f'{e["size"]}{tag} · {e["model"]}{mode}{vis} · ${e["usd"]:.2f} · {e["tok"] / 1e6:.1f}M tok '
            f'({e["source"]})')


def levels(changes):
    """Dependency level of each change among the given ones (outside dependencies count as done)."""
    ids = {c['id'] for c in changes}
    deps = {c['id']: [d for d in c.get('dependsOn', []) if d in ids] for c in changes}
    lvl, seen = {}, set()

    def depth(i, stack=()):
        if i in lvl:
            return lvl[i]
        if i in stack:
            return 0  # a cycle: the router reports it; count it flat here
        lvl[i] = 1 + max((depth(d, stack + (i,)) for d in deps[i]), default=-1)
        return lvl[i]
    for i in deps:
        depth(i)
    return lvl


def critical_path(changes, est):
    ids = {c['id']: c for c in changes}
    memo = {}

    def best(i, stack=()):
        if i in memo:
            return memo[i]
        if i in stack:
            return (0.0, [])
        options = [best(d, stack + (i,)) for d in ids[i].get('dependsOn', []) if d in ids]
        cost, path = max(options, key=lambda o: o[0], default=(0.0, []))
        memo[i] = (cost + est[i]['usd'], path + [i])
        return memo[i]
    return max((best(i) for i in ids), key=lambda o: (len(o[1]), o[0]), default=(0.0, []))


def minutes_per_change(repo):
    try:
        import retro
        return retro.history(lib.top(repo), None)['minutesProposeToArchive']['median']
    except Exception:  # noqa: BLE001 — a missing history only drops the hours line
        return None


def totals(repo, changes, est, ship, parallel):
    lv = levels(changes)
    per_level = collections.Counter(lv.values())
    rounds = sum(math.ceil(n / max(parallel, 1)) for n in per_level.values())
    usd = sum(e['usd'] for e in est.values())
    out = {'changes': len(est), 'usd': round(usd, 2), 'low': round(sum(e['low'] for e in est.values()), 2),
           'high': round(sum(e['high'] for e in est.values()), 2), 'tok': sum(e['tok'] for e in est.values()),
           'parallel': parallel, 'rounds': rounds}
    cp_usd, cp = critical_path(changes, est)
    out['criticalPath'] = cp
    budget = ship.get('budget')
    try:
        budget = float(budget) if budget not in (None, '') else None
    except (TypeError, ValueError):
        budget = None
    if budget:
        out['budget'] = budget
        out['windows'] = math.ceil(usd / budget) if usd else 0
    mins = minutes_per_change(repo)
    if mins:
        out['minutesPerChange'] = mins
        out['hours'] = round(rounds * mins / 60, 1)
    return out


def plan_changes(path):
    with open(path, encoding='utf-8') as f:
        plan = json.load(f)
    out = []
    for c in plan.get('changes', []):
        out.append({'id': c['id'], 'size': (c.get('size') or '').upper(), 'tag': c.get('tag') or '',
                    'boards': [b for b in c.get('boards', []) if b and b.lower() != 'no board'],
                    'dependsOn': c.get('depends_on', []), 'model': c.get('model') or ''})
    return out


def tracker_changes(repo):
    m = mirror_mod.build(repo)
    if m is None:
        return None
    return m['changes']


def main_top(repo):
    return os.path.dirname(lib.common_dir(repo) or os.path.join(lib.top(repo), '.git'))


def cmd_estimate(a, ship):
    pool = installed_projects() + (a.with_ or [])
    own, pooled = history(a.repo, pool)
    if a.plan:
        try:
            changes = plan_changes(a.plan)
        except (OSError, ValueError, KeyError) as e:
            print(f'forecast: cannot read the plan {a.plan}: {e}', file=sys.stderr)
            return 2
    else:
        changes = tracker_changes(a.repo)
        if changes is None:
            print('forecast: the snapshot has no Tracker (export the tabs, doc-sync › Snapshot)', file=sys.stderr)
            return 2
        if a.ids:
            known = {c['id'] for c in changes}
            missing = [i for i in a.ids if i not in known]
            if missing:
                print('forecast: not in the Tracker: ' + ', '.join(missing), file=sys.stderr)
                return 2
            changes = [c for c in changes if c['id'] in a.ids]
        elif a.all:
            changes = [c for c in changes if c['state'] not in DONE]
        else:
            print('forecast: name a change, --all or --plan', file=sys.stderr)
            return 2
    est, warnings = {}, []
    for c in changes:
        e, w = estimate(c, ship, own, pooled, inline=a.inline)
        est[c['id']], warnings = e, warnings + w
    frozen = []
    if a.freeze and not a.plan:
        for cid, e in est.items():
            path = os.path.join(main_top(a.repo), '.claude', 'ship', cid, 'forecast.json')
            if os.path.exists(path):
                with open(path, encoding='utf-8') as f:
                    est[cid] = json.load(f)
                frozen.append(f'{cid}: already frozen at {est[cid].get("at", "?")}')
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            e['at'] = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec='seconds')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(e, f, indent=1)
            frozen.append(f'{cid}: frozen → {path}')
    tot = totals(a.repo, changes, est, ship, a.parallel or int(ship.get('parallel') or 2)) if len(est) > 1 else None
    if a.json:
        json.dump({'changes': list(est.values()), 'totals': tot, 'warnings': warnings}, sys.stdout, indent=1)
        print()
        return 0
    for e in est.values():
        print(f'{e["change"]}: ${e["low"]:.2f}–{e["high"]:.2f} · {forecast_line(e)} · model {e["model"]} '
              f'({e["modelReason"]})')
    if tot:
        line = (f'total: {tot["changes"]} changes ≈ ${tot["usd"]:.2f} (${tot["low"]:.2f}–{tot["high"]:.2f}) · '
                f'{tot["tok"] / 1e6:.1f}M tok · {tot["rounds"]} rounds at --parallel {tot["parallel"]}')
        if 'windows' in tot:
            line += f' · {tot["windows"]} window(s) of ${tot["budget"]:g}'
        if 'hours' in tot:
            line += f' · about {tot["hours"]} h ({tot["minutesPerChange"]} min per change, from git)'
        print(line)
        print(f'critical path: {len(tot["criticalPath"])} steps: ' + ' → '.join(tot['criticalPath']))
    for s in frozen:
        print(s)
    for w in warnings:
        print('warning: ' + w)
    return 0


def cmd_model(a, ship):
    changes = tracker_changes(a.repo)
    c = next((c for c in changes or [] if c['id'] == a.ids[0]), None) if a.ids else None
    if c is None:
        print(f'forecast: {a.ids[0] if a.ids else "?"} is not in the Tracker of the snapshot', file=sys.stderr)
        return 2
    model, why = route_model(c, ship)
    if a.json:
        print(json.dumps({'change': c['id'], 'model': model, 'modelReason': why}))
    else:
        print(f'{model} ({why})')
    return 0


# ---- actual ----------------------------------------------------------------------------------------------

def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def task_counts(text):
    done = len(re.findall(r'^\s*- \[[xX]\]', text, re.M))
    return done, done + len(re.findall(r'^\s*- \[ \]', text, re.M))


def facts(top, cid, base, pack):
    out = []
    report, review = read_json(os.path.join(pack, 'report.json')), read_json(os.path.join(pack, 'review.json'))
    log = lib.git(top, 'log', '--format=%H%x1f%s', f'{base}..HEAD').splitlines()
    gates = [s for s in log if re.search(rf'\x1fWIP {re.escape(cid)}: gate', s)]
    if gates:
        out.append(f'gates: {len(gates)} (WIP commits)')
    propose = next((s.split('\x1f')[0] for s in log if s.endswith(f'\x1f{cid}: propose')), None)
    tasks_path = os.path.join('openspec', 'changes', cid, 'tasks.md')
    now = ''
    if os.path.exists(os.path.join(top, tasks_path)):
        with open(os.path.join(top, tasks_path), encoding='utf-8') as f:
            now = f.read()
    planned = task_counts(lib.git(top, 'show', f'{propose}:{tasks_path}'))[1] if propose else None
    done, total = task_counts(now)
    out.append(f'tasks: {done}/{total}' + (f' (planned {planned} at propose)' if planned is not None else ''))
    diff = [p for p in lib.git(top, 'diff', '--name-only', f'{base}...HEAD').splitlines()
            if p and not p.startswith('openspec/')]
    touches = report.get('touches') or []
    out.append(f'files changed: {len(diff)}' + (f' (planned {len(touches)})' if touches else ''))
    out.append(f'commits: {len(log)}')
    if report.get('flaky'):
        out.append('flaky: ' + '; '.join(report['flaky']))
    if review:
        blockers = [f for f in review.get('findings', []) if f.get('severity') == 'blocker']
        out.append(f'review: {review.get("verdict", "?")}, {len(blockers)} blocker(s) open, '
                   f'{len(review.get("findings", []))} finding(s)')
    if report.get('notes'):
        out.append('notes: ' + str(report['notes'])[:200])
    return out


def cost_block(e, act, variance, verdict, category, reason):
    models = ' '.join(f'{k}×{n}' for k, n in sorted(act['models'].items())) or '–'
    return '\n'.join([
        '## Cost', '',
        f'- forecast: {forecast_line(e)}',
        f'- range: ${e["low"]:.2f}–{e["high"]:.2f} ({in_range(act["usd"], e["low"], e["high"])})',
        f'- actual: ${act["usd"]:.2f} · {act["tok"] / 1e6:.1f}M tok · {act["mode"]} · {models} · workers '
        f'{act["workers"]} · reviewers {act["reviewers"]} · calls {act["calls"]} · end ctx {act["endctx"] // 1000}k',
        f'- variance: {variance:+.0f} % ({verdict})',
        f'- category: {category or "–"}',
        f'- reason: {reason or "–"}', ''])


def write_cost(design, block):
    text = ''
    if os.path.exists(design):
        with open(design, encoding='utf-8') as f:
            text = f.read()
    if cost_section(text) is not None:
        text = re.sub(r'^## Cost\s*$.*?(?=^## |\Z)', block + '\n', text, count=1, flags=re.M | re.S)
    else:
        text = text.rstrip('\n') + '\n\n' + block
    with open(design, 'w', encoding='utf-8') as f:
        f.write(text)


def cost_cells(c):
    """The Tracker's three cost cells of an archived change, all from the same section, so they agree."""
    tag = f' ({c["tag"]})' if c['tag'] else ''
    mode = ' · inline' if c['mode'] == 'inline' else ''
    pct = round((c['usd'] / c['forecast'] - 1) * 100) if c['forecast'] else 0
    cat = f', {c["category"]}' if c['category'] else ''
    return {'model': c['models'], 'forecast': f'{c["size"]}{tag} · {c["model"]}{mode} · ${c["forecast"]:.2f}',
            'actual': f'${c["usd"]:.2f} ({pct:+d} %{cat})'}


def cmd_cells(a, ship):
    costs = {c['change']: c for c in archive_costs(a.repo)}
    ids = a.ids or (sorted(costs) if a.all else [])
    if not ids:
        print('forecast: cells needs a change-id, or --all', file=sys.stderr)
        return 2
    out = {i: cost_cells(costs[i]) for i in ids if i in costs}
    for i in ids:
        if i not in costs:
            print(f'forecast: no archived change {i} with a ## Cost section', file=sys.stderr)
    if a.json:
        json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
        print()
    else:
        for i, c in out.items():
            # single quotes: a `$` in double quotes would be a variable to the shell
            print(f'{i} ' + ' '.join(f"{k}='{v}'" for k, v in c.items()))
    return 0 if out else 2


def cmd_actual(a, ship):
    cid = a.ids[0] if a.ids else None
    if not cid:
        print('forecast: actual needs a change-id', file=sys.stderr)
        return 2
    top, main = lib.top(a.repo), main_top(a.repo)
    pack = a.pack or os.path.join(main, '.claude', 'ship', cid)
    e = read_json(os.path.join(pack, 'forecast.json'))
    note = ''
    act = usage.change_actual(main, a.projects_dir, cid, git_repo=top)
    if not e:
        changes = tracker_changes(main) or []
        c = next((c for c in changes if c['id'] == cid), None)
        if c is None:
            print(f'forecast: no frozen forecast in {pack} and {cid} is not in the Tracker', file=sys.stderr)
            return 2
        pool = installed_projects() + (a.with_ or [])
        inline = max(act['models'], key=act['models'].get) if act['mode'] == 'inline' and act['models'] else None
        e, _ = estimate(c, ship, *history(main, pool), inline=inline)
        note = 'the forecast was not frozen at the claim; this one is computed now'
    e.setdefault('low', e['usd'] * BAND[0])
    e.setdefault('high', e['usd'] * BAND[1])
    variance = (act['usd'] / e['usd'] - 1) * 100 if e['usd'] else 0.0
    limit = threshold(ship)
    verdict = beyond(act['usd'], e['usd'], limit)
    allowed = f'${e["usd"] / (1 + limit / 100):.2f}–{e["usd"] * (1 + limit / 100):.2f}'
    base = ship.get('base') or 'main'
    fx = facts(top, cid, base, pack)
    if act['extraWorkers']:
        fx.insert(0, f'workers beyond two: {act["extraWorkers"]}')
    if a.category and a.category not in CATEGORIES:
        print(f'forecast: unknown category {a.category}; one of: ' + ', '.join(CATEGORIES), file=sys.stderr)
        return 1
    needs = verdict != 'ok' and not (a.category and a.reason)
    block = cost_block(e, act, variance, verdict, a.category, a.reason)
    if a.json:
        json.dump({'forecast': e, 'actual': act, 'variance': round(variance, 1), 'verdict': verdict,
                   'threshold': limit, 'range': in_range(act['usd'], e['low'], e['high']), 'facts': fx, 'needsReason': needs, 'note': note, 'block': block},
                  sys.stdout, indent=1)
        print()
    else:
        print(block.rstrip('\n'))
        print('facts:')
        for f in fx:
            print('  ' + f)
        if note:
            print('note: ' + note)
    if a.write:
        if needs:
            print(f'needs: ${act["usd"]:.2f} is outside {allowed} (ship.forecast.variance {limit:g} %): rerun with --category <'
                  + '|'.join(CATEGORIES) + '> --reason "<one sentence, in the project\'s language>" --write',
                  file=sys.stderr)
            return 1
        design = os.path.join(top, 'openspec', 'changes', cid, 'design.md')
        write_cost(design, block)
        print(f'written: ## Cost → {design}')
    elif needs:
        print(f'needs: a category and a reason (outside {allowed}), then --write')
    return 0


# ---- calibrate -------------------------------------------------------------------------------------------

def cmd_calibrate(a, ship):
    pool = (installed_projects() if a.all else []) + (a.with_ or [])
    own, rows = history(a.repo, pool)
    rows = rows if pool else own
    if not rows:
        print('calibrate: no archived change has a ## Cost section yet')
        return 0
    buckets = collections.defaultdict(list)
    for r in rows:
        buckets[(r['size'], r['actualModel'], r.get('mode', 'wave'), r['visible'])].append(r)
    errs = [r['usd'] / r['forecast'] - 1 for r in rows if r['forecast']]
    cats = collections.defaultdict(list)
    for r in rows:
        if r['category']:
            cats[r['category']].append(f'{r["repo"]}/{r["change"]}: {r["reason"]}')
    out = {'changes': len(rows), 'projects': sorted({r['repo'] for r in rows}),
           'inRange': sum(in_range(r['usd'], r['low'], r['high']) == 'inside' for r in rows),
           'bias': round(statistics.mean(errs) * 100, 1) if errs else None,
           'mape': round(statistics.mean(abs(x) for x in errs) * 100, 1) if errs else None,
           'buckets': [], 'categories': {k: {'n': len(v), 'examples': v[:3]} for k, v in
                                          sorted(cats.items(), key=lambda kv: -len(kv[1]))}}
    for (size, model, mode, vis), b in sorted(buckets.items()):
        med, lo, hi, tpu = bucket_stats(b)
        fe = [r['usd'] / r['forecast'] - 1 for r in b if r['forecast']]
        out['buckets'].append({'size': size, 'model': model, 'mode': mode, 'visible': vis, 'n': len(b),
                               'median': round(med, 2),
                               'p25': round(lo, 2), 'p75': round(hi, 2), 'tokPerUsd': round(tpu),
                               'bias': round(statistics.mean(fe) * 100, 1) if fe else None,
                               'used': len(b) >= MIN_BUCKET})
    if a.json:
        json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
        print()
        return 0
    print(f'{out["changes"]} changes with ## Cost in {len(out["projects"])} project(s); '
          f'{out["inRange"]} inside their range ({100 * out["inRange"] / len(rows):.0f} %); '
          f'bias {out["bias"]:+.0f} %, mean absolute error {out["mape"]:.0f} %')
    print('size model  mode    visible   n  median    p25    p75   bias  used')
    for b in out['buckets']:
        print(f'{b["size"]:4} {b["model"]:6} {b["mode"]:7} {"yes" if b["visible"] else "no":7} {b["n"]:3} '
              f'{b["median"]:7.2f} '
              f'{b["p25"]:6.2f} {b["p75"]:6.2f} {b["bias"] if b["bias"] is not None else 0:+5.0f}%  '
              f'{"yes" if b["used"] else "priors"}')
    for k, c in out['categories'].items():
        print(f'{k}: {c["n"]} — ' + ' | '.join(c['examples']))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('estimate', 'model', 'actual', 'cells', 'calibrate'))
    ap.add_argument('ids', nargs='*')
    ap.add_argument('--repo', help='default: the project ($CLAUDE_PROJECT_DIR); for actual, the current '
                                   'directory (the checkout that holds the change, a worktree too)')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--plan')
    ap.add_argument('--freeze', action='store_true')
    ap.add_argument('--inline', metavar='MODEL', help='estimate: built inline by /ship-change in a session of MODEL')
    ap.add_argument('--parallel', type=int)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--pack')
    ap.add_argument('--projects-dir', default=os.path.expanduser('~/.claude/projects'))
    ap.add_argument('--category')
    ap.add_argument('--reason')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--with', dest='with_', nargs='+', help='more project checkouts to pool archived costs from')
    a = ap.parse_args(argv)
    if not a.repo:
        a.repo = os.getcwd() if a.command == 'actual' else (os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ship = lib.ship(a.repo) or {}
    return {'estimate': cmd_estimate, 'model': cmd_model, 'actual': cmd_actual, 'cells': cmd_cells,
            'calibrate': cmd_calibrate}[a.command](a, ship)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
