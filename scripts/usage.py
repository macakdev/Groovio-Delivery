#!/usr/bin/env python3
"""What the ship workers of a project cost, from Claude Code's transcripts.

    usage.py [--repo <project>] [--since YYYY-MM-DD] [--projects-dir <dir>] [--json]
    usage.py --window [HOURS] [--budget USD] [--projects-dir <dir>]
        one line: the API price of every session of the account in the last HOURS (default 5);
        with --budget, exit 1 when it is reached (the `ship.budget` check before a worker spawn)

Reads ~/.claude/projects/<encoded repo path>/ and <encoded repo path>--*/ (worktree sessions), the path
as given and resolved (the main sessions and their
subagents/*.jsonl with *.meta.json), counts each API call once (a transcript
writes one call on several lines) and prints:

- per change: its ship workers (meta description `ship <id>` or `ship <id> apply`),
  their models, calls, the context a worker ended with (the largest, when
  a change had several) and the weight;
- per day: the weight and the heaviest 5-hour window, all sessions of the project.

Weight approximates API price in units of one opus input token: opus and fable 1,
sonnet 0.6, haiku 0.2, an unknown model 1, synthetic messages 0; input 1, cache
write 1.25 (2 with the 1-hour cache), cache read 0.1, output 5. Per change it
counts the ship workers only (not the integrator's main session, not the reviewer). How a subscription counts usage is not published, so compare
weights with each other (before and after a plugin change), not with a bill.

usd is Claude Code's own API price of a session (the highest, i.e. the latest,
`cost-state` totalCostUSD of the main transcript, subagents included), spread over that
session's calls by weight. It is what the same work would cost on the API.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import sys

MODEL = (('haiku', 0.2), ('sonnet', 0.6), ('opus', 1.0), ('fable', 1.0))


def model_mult(model):
    m = (model or '').lower()
    if 'synthetic' in m:
        return 0.0
    for key, mult in MODEL:
        if key in m:
            return mult
    return 1.0


def weight(u, model):
    cw = u.get('cache_creation_input_tokens', 0) or 0
    cw1h = (u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens', 0) or 0
    return model_mult(model) * ((u.get('input_tokens', 0) or 0) + 1.25 * (cw - cw1h) + 2 * cw1h
                                + 0.1 * (u.get('cache_read_input_tokens', 0) or 0)
                                + 5 * (u.get('output_tokens', 0) or 0))


def calls(path, since):
    """One dict per API call in a transcript, duplicates dropped."""
    seen = set()
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get('message')
            if d.get('type') != 'assistant' or not isinstance(m, dict) or not m.get('usage'):
                continue
            ts = d.get('timestamp') or ''
            if ts[:10] < since:
                continue
            key = (m.get('id'), d.get('requestId'))
            if key in seen:
                continue
            seen.add(key)
            u = m['usage']
            yield {'ts': ts, 'model': m.get('model') or '',
                   'ctx': sum(u.get(k, 0) or 0 for k in ('input_tokens', 'cache_read_input_tokens',
                                                          'cache_creation_input_tokens')),
                   'w': weight(u, m.get('model'))}


def encodings(path):
    """Claude Code names a project's transcript folder after its path with every other character a dash. The
    path as given and the resolved one (a symlink) can both occur, so both are looked up."""
    return {re.sub(r'[^A-Za-z0-9]', '-', p) for p in (os.path.abspath(path), os.path.realpath(path))}


def collect(repo, projects_dir, since):
    prefixes = encodings(repo)
    dirs = [d for d in glob.glob(os.path.join(projects_dir, '*'))
            if any(os.path.basename(d) == p or os.path.basename(d).startswith(p + '--') for p in prefixes)]
    changes = collections.defaultdict(lambda: {'workers': 0, 'models': collections.Counter(), 'calls': 0,
                                               'endctx': 0, 'w': 0.0, 'usd': 0.0})
    everything = []
    # Claude Code's own price of a session (cost-state, subagents included), spread over
    # its calls by weight: usd per weight unit, per session.
    rate, workers = {}, []
    for d in dirs:
        for main in glob.glob(os.path.join(d, '*.jsonl')):
            sid = os.path.basename(main)[:-len('.jsonl')]
            files = [main] + glob.glob(os.path.join(d, sid, 'subagents', '*.jsonl'))
            per_file = {f: list(calls(f, '')) for f in files}
            total = sum(r['w'] for rows in per_file.values() for r in rows)
            usd = session_cost(main)
            rate[sid] = usd / total if total and usd else 0.0
            for f, rows_all in per_file.items():
                rows = [r for r in rows_all if r['ts'][:10] >= since]
                for r in rows:
                    r['usd'] = r['w'] * rate[sid]
                everything.extend(rows)
                if rows and f != main:
                    workers.append((f, rows))
    for f, rows in workers:
        meta_path = f[:-len('.jsonl')] + '.meta.json'
        if not os.path.exists(meta_path):
            continue
        try:
            with open(meta_path, encoding='utf-8') as fh:
                meta = json.load(fh)
        except (OSError, ValueError):
            continue
        if not str(meta.get('agentType', '')).endswith('ship-worker'):
            continue
        words = str(meta.get('description', '')).split()
        cid = words[1] if len(words) > 1 and words[0].lower() == 'ship' else '?'
        c = changes[cid]
        c['workers'] += 1
        c['models'][short_model(rows[0]['model'])] += 1
        c['calls'] += len(rows)
        c['endctx'] = max(c['endctx'], max(rows, key=lambda r: r['ts'])['ctx'])
        c['w'] += sum(r['w'] for r in rows)
        c['usd'] += sum(r['usd'] for r in rows)
    return changes, everything


def window_usage(projects_dir, hours, now=None):
    """API price (usd) and weight of every call in the last `hours`, all projects of the account.

    The usage limit is per account, so a wave's budget counts every session, not only the project's.
    Only sessions with a file written inside the window are read."""
    now = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    cutoff = now - hours * 3600
    cutoff_iso = dt.datetime.fromtimestamp(cutoff, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    usd = w = 0.0
    for main in glob.glob(os.path.join(projects_dir, '*', '*.jsonl')):
        sid_dir = main[:-len('.jsonl')]
        files = [main] + glob.glob(os.path.join(sid_dir, 'subagents', '*.jsonl'))
        if max(os.path.getmtime(f) for f in files) < cutoff:
            continue
        per_file = [list(calls(f, '')) for f in files]
        total = sum(r['w'] for rows in per_file for r in rows)
        cost = session_cost(main)
        rate = cost / total if total and cost else 0.0
        for rows in per_file:
            for r in rows:
                if r['ts'][:19] >= cutoff_iso:
                    w += r['w']
                    usd += r['w'] * rate
    return usd, w


def session_cost(path):
    """The last totalCostUSD a session wrote (cumulative), or 0."""
    usd = 0.0
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if '"cost-state"' not in line:
                continue
            try:
                usd = max(usd, float(json.loads(line).get('totalCostUSD') or 0))
            except (ValueError, TypeError):
                continue
    return usd


def short_model(m):
    for key, _ in MODEL:
        if key in m.lower():
            return key
    return m or '?'


def days(rows):
    """Per local day: weight, USD and the heaviest 5-hour window (weight) ending that day."""
    ev = sorted((dt.datetime.fromisoformat(r['ts'].replace('Z', '+00:00')).timestamp(), r['w'], r.get('usd', 0.0))
                for r in rows)
    out = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    j, window = 0, 0.0
    for t, w, usd in ev:
        window += w
        while ev[j][0] < t - 5 * 3600:
            window -= ev[j][1]
            j += 1
        day = dt.datetime.fromtimestamp(t).strftime('%Y-%m-%d')
        out[day][0] += w
        out[day][1] = max(out[day][1], window)
        out[day][2] += usd
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default='.')
    ap.add_argument('--since', default=(dt.date.today() - dt.timedelta(days=14)).isoformat())
    ap.add_argument('--projects-dir', default=os.path.expanduser('~/.claude/projects'))
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--window', type=float, nargs='?', const=5.0,
                    help='only the last N hours (default 5), every project of the account; one line')
    ap.add_argument('--budget', type=float, help='with --window: USD at API price; exit 1 when reached')
    a = ap.parse_args(argv)
    if a.window is not None:
        usd, w = window_usage(a.projects_dir, a.window)
        if a.budget:
            over = usd >= a.budget
            print(f'window {a.window:g} h: ${usd:.1f} of ${a.budget:g} budget ({100 * usd / a.budget:.0f} %)'
                  f' — {"over" if over else "ok"}')
            return 1 if over else 0
        print(f'window {a.window:g} h: ${usd:.1f}, weight {w / 1e6:.1f}M')
        return 0
    changes, rows = collect(a.repo, a.projects_dir, a.since)
    per_day = days(rows)
    if a.json:
        json.dump({'since': a.since,
                   'changes': {k: dict(v, models=dict(v['models'])) for k, v in changes.items()},
                   'days': {k: {'weight': v[0], 'peak5h': v[1], 'usd': v[2]} for k, v in sorted(per_day.items())}},
                  sys.stdout, indent=1)
        print()
        return 0
    print(f'since {a.since}; weight in millions, usd = API price by Claude Code (see --help)')
    if changes:
        print('change                              workers models          calls  end ctx  weight     usd')
        for cid, c in sorted(changes.items(), key=lambda x: -x[1]['w']):
            models = ' '.join(f'{k}×{n}' for k, n in sorted(c['models'].items()))
            print(f'{cid[:35]:35} {c["workers"]:7d} {models:15} {c["calls"]:5d} {c["endctx"] // 1000:6d}k {c["w"] / 1e6:7.1f} {c["usd"]:7.1f}')
        n = sum(c['workers'] > 0 for c in changes.values())
        print(f'{n} changes, average {sum(c["w"] for c in changes.values()) / n / 1e6:.1f} weight, '
              f'${sum(c["usd"] for c in changes.values()) / n:.1f} per change')
    else:
        print('no ship workers in this period')
    if per_day:
        print('day         weight  peak 5h     usd')
        for d, (w, p, usd) in sorted(per_day.items()):
            print(f'{d} {w / 1e6:7.1f} {p / 1e6:8.1f} {usd:7.1f}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
