#!/usr/bin/env python3
"""What the ship workers of a project cost, from Claude Code's transcripts.

    usage.py [--repo <project>] [--since YYYY-MM-DD] [--projects-dir <dir>] [--json]
    usage.py --window [HOURS] [--budget USD] [--projects-dir <dir>]
        one line: the API price of every session of the account in the last HOURS (default 5);
        with --budget, exit 1 when it is reached (the `ship.budget` check before a worker spawn)
    usage.py --change <id> [--repo <project>] [--projects-dir <dir>] [--json]
        what one change cost so far: its workers and reviewers, or, for a change built inline by
        /ship-change, the main sessions that worked on it between its claim and its archive
    usage.py --roles [--repo <project>] [--since YYYY-MM-DD] [--projects-dir <dir>] [--json]
        where the whole price went: the main thread by lane, the workers, the reviewers and the other
        agents; and what one archived change cost with its share of the main thread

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

--roles: every call of the project's sessions belongs to exactly one role, so the roles add up to what the
sessions cost. A main-thread call belongs to the lane started last before it in its session (a typed
/groovio-delivery:<lane> or a Skill call); the skills a lane loads on its way (doc-sync, ship, project-docs,
doc-push) do not start one. Before the first lane it is `none`. The price of a build is the ship lanes' main thread,
the workers and the reviewers over the changes archived in the period (openspec/changes/archive).

Weight is the list price of a call in units of one input token of the current Opus, from the
table PRICES (by model and version; an unknown model counts as Opus, a synthetic message as 0).
Per change the table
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

# USD per million tokens (input, output, cache read) at list price, 2026-12: the first pattern that matches
# wins, so an older version stands before its family; a family's last row is its newest model, and a model
# newer than this table is priced as that. A cache write is 1.25 × input, 2 × with the 1-hour cache.
PRICES = tuple((re.compile(p), family, *usd) for p, family, *usd in (
    (r'opus-(4|5(?!-\d\b))', 'opus', 5, 25, 0.5),
    (r'opus', 'opus', 4, 20, 0.2),
    (r'sonnet-4', 'sonnet', 3, 15, 0.3),
    (r'sonnet-5(?!-\d\b)', 'sonnet', 2, 10, 0.2),
    (r'sonnet', 'sonnet', 2, 10, 0.1),
    (r'(fable|mythos)-5-1', 'fable', 10, 50, 0.25),
    (r'(fable|mythos)-5(?!-\d\b)', 'fable', 10, 50, 1),
    (r'fable|mythos', 'fable', 8, 40, 0.2),
    (r'haiku-4', 'haiku', 1, 5, 0.1),
    (r'haiku', 'haiku', 0.1, 0.5, 0.01),
))
UNIT = 4e-6                    # one weight unit: an input token of the current Opus
HAIKU_LONG = 100_000           # the current Haiku costs five times as much for a longer prompt
# USD per weight unit when a session has no cost-state and the project has no session that does: list price
# times 1.04, the median of what 194 sessions of 2026-12 cost against it (p10 1.00, p90 1.24).
FALLBACK_RATE = 1.04 * UNIT


def price(model):
    """(family, input, output, cache read) of a model id; an unknown one is priced as the current Opus."""
    m = (model or '').lower()
    for pattern, family, *usd in PRICES:
        if pattern.search(m):
            return (family, *usd)
    return ('', 4, 20, 0.2)


def weight(u, model):
    if 'synthetic' in (model or '').lower():
        return 0.0
    n = lambda key: u.get(key, 0) or 0
    family, inp, out, read = price(model)
    cw = n('cache_creation_input_tokens')
    cw1h = (u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens', 0) or 0
    usd = (inp * (n('input_tokens') + 1.25 * (cw - cw1h) + 2 * cw1h) + out * n('output_tokens')
           + read * n('cache_read_input_tokens'))
    if family == 'haiku' and inp < 1 and n('input_tokens') + cw + n('cache_read_input_tokens') > HAIKU_LONG:
        usd *= 5
    return usd / (UNIT * 1e6)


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


def archived_since(repo, since):
    """The changes archived on or after `since`, from the dated folders of openspec/changes/archive."""
    out = []
    for path in glob.glob(os.path.join(repo, 'openspec', 'changes', 'archive', '*')):
        m = re.fullmatch(r'(\d{4}-\d{2}-\d{2})-(.+)', os.path.basename(path))
        if m and m.group(1) >= since:
            out.append(m.group(2))
    return sorted(out)


def known_changes(repo):
    open_ = {os.path.basename(p) for p in glob.glob(os.path.join(repo, 'openspec', 'changes', '*'))} - {'archive'}
    return open_ | set(archived_since(repo, ''))


def reviewed(words, known):
    """The change a reviewer's description names: `review <id>`, or any known change-id in it (`Re-review <id> UI`)."""
    for w in words:
        if w.strip('`:,.') in known:
            return w.strip('`:,.')
    return words[1] if len(words) > 1 and words[0].lower() == 'review' else None


def collect(repo, projects_dir, since, read=None):
    """Per change its workers and reviewers, and every call. `read`: what `sessions` gave, when the caller has it."""
    changes = collections.defaultdict(new_change)
    known = known_changes(repo)
    everything, agents = [], []
    for main, per_file in read if read is not None else sessions(repo, projects_dir):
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
        elif kind.endswith('ship-reviewer') and reviewed(words, known):
            c = changes[reviewed(words, known)]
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
    read = list(sessions(repo, projects_dir))
    changes, _ = collect(repo, projects_dir, '', read)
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
    for main, per_file in read:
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


PLUGIN = 'groovio-delivery'
NOT_LANES = {'doc-sync', 'ship', 'project-docs', 'doc-push'}   # loaded inside a lane; doc-push also runs from a hook
SHIP_LANES = {'ship-change', 'ship-wave'}
COMMAND = re.compile(r'<command-name>/?(?:' + PLUGIN + r':)?([a-z][a-z-]*)</command-name>')


def lane_names():
    skills = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skills')
    return {n for n in os.listdir(skills) if os.path.isfile(os.path.join(skills, n, 'SKILL.md'))} - NOT_LANES


def lane_starts(path, lanes):
    """[(timestamp, lane)] of a main transcript, in the order they were started."""
    out = []
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if '<command-name>' not in line and '"Skill"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            content = (d.get('message') or {}).get('content') if isinstance(d.get('message'), dict) else None
            name = None
            if d.get('type') == 'user':
                texts = [content] if isinstance(content, str) else \
                    [b.get('text') or '' for b in content or [] if isinstance(b, dict) and b.get('type') == 'text']
                m = next((m for m in map(COMMAND.search, texts) if m), None)
                name = m.group(1) if m else None
            elif d.get('type') == 'assistant':
                for b in content if isinstance(content, list) else []:
                    if isinstance(b, dict) and b.get('type') == 'tool_use' and b.get('name') == 'Skill':
                        plugin, _, skill = str((b.get('input') or {}).get('skill') or '').rpartition(':')
                        name = skill if plugin == PLUGIN else name
            if name in lanes and d.get('timestamp'):
                out.append((d['timestamp'], name))
    return sorted(out, key=lambda x: x[0])


def roles(repo, projects_dir, since):
    """Where the price of the project's sessions went: {role: {usd, calls, …}}, the main thread by lane."""
    new = lambda: {'usd': 0.0, 'calls': 0, 'tok': 0}
    out, lanes, agents = collections.defaultdict(new), collections.defaultdict(new), collections.defaultdict(new)
    names, est = lane_names(), False

    def add(bucket, r):
        bucket['usd'] += r['usd']
        bucket['calls'] += 1
        bucket['tok'] += r['tok']

    for main, per_file in sessions(repo, projects_dir):
        for f, rows in per_file.items():
            rows = sorted((r for r in rows if r['ts'][:10] >= since), key=lambda r: r['ts'])
            if not rows:
                continue
            est = est or any(r.get('est') for r in rows)
            if f == main:
                starts, i, lane = lane_starts(f, names), 0, 'none'
                for r in rows:
                    while i < len(starts) and starts[i][0] <= r['ts']:
                        lane = starts[i][1]
                        i += 1
                    add(out['main'], r)
                    add(lanes[lane], r)
                continue
            kind = str((agent_meta(f) or {}).get('agentType') or '?').split(':')[-1]
            role = {'ship-worker': 'workers', 'ship-reviewer': 'reviewers'}.get(kind, 'other agents')
            for r in rows:
                add(out[role], r)
                if role == 'other agents':
                    add(agents[kind], r)
    done = archived_since(repo, since)
    build = sum(out[k]['usd'] for k in ('workers', 'reviewers') if k in out)
    ship = sum(v['usd'] for k, v in lanes.items() if k in SHIP_LANES)
    return {'since': since, 'usd': sum(v['usd'] for v in out.values()), 'usdEstimated': est, 'roles': dict(out),
            'lanes': dict(lanes), 'agents': dict(agents), 'archived': len(done),
            'perChange': {'agents': build / len(done), 'withMainThread': (build + ship) / len(done)} if done else None}


def print_roles(o):
    total = o['usd'] or 1
    print(f'since {o["since"]}: ${o["usd"]:.2f} at API price' + (' (part of it estimated)' if o['usdEstimated'] else ''))

    def table(rows, indent=''):
        for k, v in sorted(rows.items(), key=lambda kv: -kv[1]['usd']):
            print(f'{indent + k:24} {v["usd"]:8.2f} {100 * v["usd"] / total:4.0f} %  {v["calls"]:6d} calls')
    for role, v in sorted(o['roles'].items(), key=lambda kv: -kv[1]['usd']):
        table({role: v})
        table({'main': o['lanes'], 'other agents': o['agents']}.get(role, {}), '  ')
    if o['perChange']:
        p = o['perChange']
        print(f'{o["archived"]} changes archived: ${p["agents"]:.2f} each for workers and reviewers, '
              f'${p["withMainThread"]:.2f} with the main thread of {" and ".join(sorted(SHIP_LANES))}')
    else:
        print('no change archived in this period')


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
    return price(m)[0] or m or '?'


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
    ap.add_argument('--roles', action='store_true', help='where the price went: main thread by lane, workers, '
                                                         'reviewers, other agents')
    a = ap.parse_args(argv)
    if a.roles:
        o = roles(a.repo, a.projects_dir, a.since)
        if a.json:
            json.dump(o, sys.stdout, indent=1)
            print()
        else:
            print_roles(o)
        return 0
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
