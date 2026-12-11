#!/usr/bin/env python3
"""What the ship workers of a project cost, from Claude Code's transcripts.

    usage.py [--repo <project>] [--since YYYY-MM-DD] [--projects-dir <dir>] [--json]
    usage.py --window [HOURS] [--budget USD] [--projects-dir <dir>]
        one line: the API price of every session of the account in the last HOURS (default 5);
        with --budget, exit 1 when it is reached (the `ship.budget` check before a worker spawn)
    usage.py --change <id> [--repo <project>] [--projects-dir <dir>] [--json]
        what one change cost so far: its workers and reviewers, or, for a change built inline by
        /ship-change, the main sessions that worked on it between its claim and its archive

Reads ~/.claude/projects/<encoded repo path>/ and <encoded repo path>--*/ (worktree sessions), the path
as given and resolved (the main sessions and their
subagents/*.jsonl with *.meta.json), counts each API call once (a transcript
writes one call on several lines) and prints:

- per change: its ship workers (meta description `ship <id>` or `ship <id> apply`),
  their models, calls, the context a worker ended with (the largest, when
  a change had several) and the weight; its reviewers (`ship-reviewer`, description
  `review <id>`) beside them;
- per day: the weight and the heaviest 5-hour window, all sessions of the project.

tok is the raw token count of a call: input + cache write + cache read + output. Most of it
is cache reads, so it says little about price; it is what a usage limit sees.

--change, inline: a change without workers was built in a main session. Its calls are those of
the project's main transcripts between the claim commit (`chore: doc-pull … <id>`, else the first
`<id>: …` commit) and the `<id>: archive` commit (else now), in sessions that name the change-id
inside that window. Another session of the same project working on the same change in that
window would count too; the integrator of a wave is never counted (a change with workers is
measured by its workers and reviewers only).

Weight approximates API price in units of one opus input token: opus and fable 1,
sonnet 0.6, haiku 0.2, an unknown model 1, synthetic messages 0; input 1, cache
write 1.25 (2 with the 1-hour cache), cache read 0.1, output 5. Per change the table
counts the ship workers only (not the integrator's main session; the reviewers are in the
JSON under `review`, and --change adds them). How a subscription counts usage is not published, so compare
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
import subprocess
import sys

MODEL = (('haiku', 0.2), ('sonnet', 0.6), ('opus', 1.0), ('fable', 1.0))
# USD per weight unit when a session has no cost-state and the project has no session that does:
# the median of 252 sessions of 2026-11/12 (p10 2.46, p90 4.00 per million).
FALLBACK_RATE = 3.18e-6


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
            ctx = sum(u.get(k, 0) or 0 for k in ('input_tokens', 'cache_read_input_tokens',
                                                  'cache_creation_input_tokens'))
            yield {'ts': ts, 'model': m.get('model') or '', 'ctx': ctx,
                   'tok': ctx + (u.get('output_tokens', 0) or 0),
                   'w': weight(u, m.get('model'))}


def encodings(path):
    """Claude Code names a project's transcript folder after its path with every other character a dash. The
    path as given and the resolved one (a symlink) can both occur, so both are looked up."""
    return {re.sub(r'[^A-Za-z0-9]', '-', p) for p in (os.path.abspath(path), os.path.realpath(path))}


def project_dirs(repo, projects_dir):
    """The project's transcript folders: its own and those of its worktrees (`<encoded path>--…`)."""
    prefixes = encodings(repo)
    return [d for d in glob.glob(os.path.join(projects_dir, '*'))
            if any(os.path.basename(d) == p or os.path.basename(d).startswith(p + '--') for p in prefixes)]


def new_change():
    return {'workers': 0, 'models': collections.Counter(), 'calls': 0, 'endctx': 0, 'w': 0.0, 'usd': 0.0,
            'tok': 0, 'reviewers': 0, 'review': {'calls': 0, 'w': 0.0, 'usd': 0.0, 'tok': 0}, 'est': False}


def agent_meta(path):
    meta_path = path[:-len('.jsonl')] + '.meta.json'
    try:
        with open(meta_path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def sessions(repo, projects_dir):
    """Every session of the project: (main transcript, {file: calls}), each call with its `usd`.

    Claude Code's own price of a session (cost-state, subagents included) is spread over its calls by
    weight. A session without a cost-state line (one still running, or cut off) is priced at the median
    usd per weight unit of the project's other sessions, else at FALLBACK_RATE; its calls carry `est`."""
    out, rates = [], []
    for d in project_dirs(repo, projects_dir):
        for main in glob.glob(os.path.join(d, '*.jsonl')):
            sid = os.path.basename(main)[:-len('.jsonl')]
            files = [main] + glob.glob(os.path.join(d, sid, 'subagents', '*.jsonl'))
            per_file = {f: list(calls(f, '')) for f in files}
            total = sum(r['w'] for rows in per_file.values() for r in rows)
            usd = session_cost(main)
            rate = usd / total if total and usd else None
            if rate is not None and total > 1e5:
                rates.append(rate)
            out.append((main, per_file, rate))
    fallback = sorted(rates)[len(rates) // 2] if rates else FALLBACK_RATE
    for main, per_file, rate in out:
        for rows in per_file.values():
            for r in rows:
                r['usd'] = r['w'] * (rate if rate is not None else fallback)
                if rate is None and r['w']:
                    r['est'] = True
        yield main, per_file


def collect(repo, projects_dir, since):
    changes = collections.defaultdict(new_change)
    everything, agents = [], []
    for main, per_file in sessions(repo, projects_dir):
        for f, rows_all in per_file.items():
            rows = [r for r in rows_all if r['ts'][:10] >= since]
            everything.extend(rows)
            if rows and f != main:
                agents.append((f, rows))
    for f, rows in agents:
        meta = agent_meta(f)
        if not meta:
            continue
        kind = str(meta.get('agentType', ''))
        words = str(meta.get('description', '')).split()
        est = any(r.get('est') for r in rows)
        if kind.endswith('ship-worker'):
            cid = words[1] if len(words) > 1 and words[0].lower() == 'ship' else '?'
            c = changes[cid]
            c['workers'] += 1
            c['models'][short_model(rows[0]['model'])] += 1
            c['calls'] += len(rows)
            c['endctx'] = max(c['endctx'], max(rows, key=lambda r: r['ts'])['ctx'])
            c['w'] += sum(r['w'] for r in rows)
            c['usd'] += sum(r['usd'] for r in rows)
            c['tok'] += sum(r['tok'] for r in rows)
            c['est'] = c['est'] or est
        elif kind.endswith('ship-reviewer') and len(words) > 1 and words[0].lower() == 'review':
            c = changes[words[1]]
            c['reviewers'] += 1
            for k in ('w', 'usd', 'tok'):
                c['review'][k] += sum(r[k] for r in rows)
            c['review']['calls'] += len(rows)
            c['est'] = c['est'] or est
    return changes, everything


def git_times(repo, cid):
    """(start, end) of a change in epoch seconds from the repo's history: its claim and its archive."""
    out = subprocess.run(['git', '-C', repo, 'log', '--format=%at%x1f%s'], capture_output=True, text=True).stdout
    claim = first = archive = None
    word = re.compile(r'(?<![a-z0-9-])' + re.escape(cid) + r'(?![a-z0-9-])')
    for line in out.splitlines():            # newest first
        t, _, s = line.partition('\x1f')
        if not t.isdigit():
            continue
        t = int(t)
        if s == f'{cid}: archive' and archive is None:
            archive = t
        elif s.startswith(f'{cid}: '):
            first = t
        elif s.startswith('chore: doc-pull') and word.search(s) and claim is None:
            claim = t
    return (claim or first), archive


def iso(epoch):
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')


def names_change(path, cid, start, end):
    """Whether a main transcript names the change-id on a line written inside [start, end]."""
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if cid not in line:
                continue
            m = re.search(r'"timestamp"\s*:\s*"([^"]+)"', line)
            if m and start <= m.group(1)[:19] <= end:
                return True
    return False


def change_actual(repo, projects_dir, cid, now=None, git_repo=None):
    """What one change cost: workers and reviewers, else (inline) the main sessions that built it.

    `repo` names the transcript folders (the main checkout); `git_repo` is the checkout whose history
    holds the change's commits (a worktree or the change branch), default `repo`."""
    changes, _ = collect(repo, projects_dir, '')
    c = changes.get(cid) or new_change()
    out = {'change': cid, 'mode': 'wave' if c['workers'] else 'none', 'workers': c['workers'],
           'models': dict(c['models']), 'extraWorkers': max(c['workers'] - 2, 0), 'reviewers': c['reviewers'],
           'calls': c['calls'] + c['review']['calls'], 'endctx': c['endctx'],
           'w': c['w'] + c['review']['w'], 'usd': c['usd'] + c['review']['usd'], 'tok': c['tok'] + c['review']['tok'],
           'window': None, 'usdEstimated': c['est']}
    if c['workers']:
        return out
    start, end = git_times(git_repo or repo, cid)
    if start is None:
        return out
    end = end if end is not None else (now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp())
    lo, hi = iso(start), iso(end)
    out['window'] = {'start': lo, 'end': hi}
    models = collections.Counter()
    for main, per_file in sessions(repo, projects_dir):
        rows = [r for r in per_file[main] if lo <= r['ts'][:19] <= hi]
        if not rows or not names_change(main, cid, lo, hi):
            continue
        out['mode'] = 'inline'
        models[short_model(rows[0]['model'])] += 1
        out['calls'] += len(rows)
        out['endctx'] = max(out['endctx'], max(rows, key=lambda r: r['ts'])['ctx'])
        for k in ('w', 'usd', 'tok'):
            out[k] += sum(r[k] for r in rows)
        out['usdEstimated'] = out['usdEstimated'] or any(r.get('est') for r in rows)
    if models:
        out['models'] = dict(models)
    return out


def window_usage(projects_dir, hours, now=None):
    """API price (usd) and weight of every call in the last `hours`, all projects of the account.

    The usage limit is per account, so a wave's budget counts every session, not only the project's.
    Only sessions with a file written inside the window are read. A session without a cost-state line
    (one still running writes none yet) is priced like `sessions` does: the median rate of the others."""
    now = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    cutoff = now - hours * 3600
    cutoff_iso = dt.datetime.fromtimestamp(cutoff, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    read, rates = [], []
    for main in glob.glob(os.path.join(projects_dir, '*', '*.jsonl')):
        sid_dir = main[:-len('.jsonl')]
        files = [main] + glob.glob(os.path.join(sid_dir, 'subagents', '*.jsonl'))
        if max(os.path.getmtime(f) for f in files) < cutoff:
            continue
        rows = [r for f in files for r in calls(f, '')]
        total = sum(r['w'] for r in rows)
        cost = session_cost(main)
        rate = cost / total if total and cost else None
        if rate is not None and total > 1e5:
            rates.append(rate)
        read.append((rows, rate))
    fallback = sorted(rates)[len(rates) // 2] if rates else FALLBACK_RATE
    usd = w = 0.0
    for rows, rate in read:
        for r in rows:
            if r['ts'][:19] >= cutoff_iso:
                w += r['w']
                usd += r['w'] * (rate if rate is not None else fallback)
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
    ap.add_argument('--change', help='what one change cost so far (workers and reviewers, or inline)')
    a = ap.parse_args(argv)
    if a.change:
        o = change_actual(a.repo, a.projects_dir, a.change)
        if a.json:
            json.dump(o, sys.stdout, indent=1)
            print()
        else:
            models = ' '.join(f'{k}×{n}' for k, n in sorted(o['models'].items())) or '–'
            print(f'{o["change"]}: {o["mode"]} · ${o["usd"]:.2f} · {o["tok"] / 1e6:.1f}M tok · weight {o["w"] / 1e6:.1f}M'
                  f' · workers {o["workers"]} ({models}) · reviewers {o["reviewers"]} · calls {o["calls"]}'
                  f' · end ctx {o["endctx"] // 1000}k')
        return 0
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
                   'changes': {k: dict(v, models=dict(v['models'])) for k, v in changes.items() if v['workers']},
                   'days': {k: {'weight': v[0], 'peak5h': v[1], 'usd': v[2]} for k, v in sorted(per_day.items())}},
                  sys.stdout, indent=1)
        print()
        return 0
    print(f'since {a.since}; weight in millions, usd = API price by Claude Code (see --help)')
    changes = {k: v for k, v in changes.items() if v['workers']}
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
