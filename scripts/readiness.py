#!/usr/bin/env python3
"""Is the Tracker ready for a wave that runs without stopping? The deterministic half of /readiness.

    readiness.py [audit] [<change-id> …] [--parallel N] [--json] [--repo DIR]
    readiness.py record --wave ID[,ID…] [--focus now|later|skip] [--budget USD] [--repo DIR]
    readiness.py check [<change-id> …] [--repo DIR]

audit (the default): every change the router could start (state `proposed`), or the ones named, with
what a wave would stop on, from the doc snapshot (a Markdown doc: its files) and the `ship:` block:

  blocked   it cannot start until something outside this sitting happens: a dependency that is
            neither in the Tracker nor archived, a board that is not drawn (/design, or the user
            says "no board").
  question  the user answers it now, once: an open `decision` Inbox row naming it, a cited AD that is
            only `proposed`, a verification only the user can do (V3, V4) without "after archive".
  fix       the brief is missing, or lacks Scope, Out of scope, Done when, Verification or Size; the
            change's criteria are fewer than 2 or more than 5. /readiness drafts these and shows them.
  risk      it will run, but may stop or cost more: a visible change while `ship.ui.run` is not set
            (no screenshots, so the evidence step stops it), size L.
  waits     its dependencies are in the Tracker and not archived yet: a later round of the wave.

Then for the wave: the router's parallel set, `focus` hooks (a question for the whole wave), open
`review` and `verify` rows against `ship.review_limit`, and the forecast of every startable change
(forecast.py) against `ship.budget`. Writes nothing.

record: after /readiness asked its questions, keeps the wave-level answers (`--focus`, and `--budget`: the
5-hour cap for this wave, USD per rolling 5 hours for the whole account like `ship.budget`, which it
replaces while the wave runs; not a total for the wave) in
`<git common dir>/groovio/readiness.json` with a fingerprint of the wave's briefs and Tracker rows
(state, commit, date and the cost columns left out, so the claim does not change it).
check: prints that file's answers when the fingerprint of the same changes still matches and the
record is under 7 days old, else `stale` and why; /ship-wave asks again only then.

Exit: 0; 2 no Tracker in the snapshot; 3 check: no valid record. Standard library only.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402
import mirror as mirror_mod  # noqa: E402
import pack as pack_mod  # noqa: E402
import route as route_mod  # noqa: E402

LEVELS = ('blocked', 'question', 'fix', 'risk', 'waits', 'ready')
VOLATILE = ('state', 'commit', 'date', 'forecast', 'actual')
MAX_AGE_DAYS = 7


def form(v, group, key):
    return '|'.join(re.escape(f) for f in v.forms(group, key))


def has_line(v, brief, key):
    return re.search(r'\*\*(?:' + form(v, 'brief', key) + r'):?\*\*', brief or '', re.I) is not None


def criteria(md_req, rs, cid):
    """Acceptance criteria of the change: those of its R sections, and single ones ending with its id."""
    n = 0
    for _, title, start, end in lib.sections(md_req or ''):
        m = re.match(r'(R-\d+)\b', lib.clean(title))
        if not m:
            continue
        lines = [ln for ln in lib.section_text(md_req, start, end).split('\n') if re.match(r'\s*- \[[ xX]\]', ln)]
        n += len(lines) if m.group(1) in rs else len([ln for ln in lines if re.search(rf'`?{re.escape(cid)}`?', ln)])
    return n


def audit(repo, ids, parallel):
    v = lib.vocab(repo)
    ship = lib.ship(repo) or {}
    m = mirror_mod.build(repo)
    if m is None:
        return None
    tabs = lib.snapshot_tabs(repo)
    md = {k: lib.read_tab_key(repo, v, k, tabs) for k in ('briefs', 'requirements')}
    r = route_mod.route(m, route_mod.archived_ids(repo), max(1, parallel), v)
    bucket = {c['id']: k for k, rows in r['rows'].items() for c in rows}
    extra = {c['id']: c for rows in r['rows'].values() for c in rows}
    ui = ship.get('ui') if isinstance(ship.get('ui'), dict) else {}
    after = form(v, 'terms', 'after_archive')
    out = []
    startable = [c for c in m['changes'] if c['state'] == 'proposed' and (not ids or c['id'] in ids)]
    for c in startable:
        cid, f = c['id'], []
        add = lambda level, what: f.append({'level': level, 'what': what})
        b = bucket.get(cid)
        x = extra.get(cid, {})
        for d in x.get('_unknown', []):
            add('blocked', f'depends on {d}, which is neither in the Tracker nor archived')
        if b == 'deps' and not x.get('_unknown'):
            add('waits', 'waits on ' + ', '.join(x.get('_waiting', [])))
        for board in x.get('_boards', []):
            add('blocked', f'board {board} is not drawn (/design {cid}, or the user decides "no board")')
        for row in r['decisions'].get(cid, []):
            add('question', f'open decision {row} blocks it')
        brief = pack_mod.brief_section(md['briefs'], cid) if md['briefs'] else None
        if not brief:
            add('fix', 'no brief')
        else:
            for key in ('scope', 'out_of_scope', 'done_when', 'verification', 'size'):
                if not has_line(v, brief, key):
                    add('fix', f'the brief has no "{v.label("brief", key)}" line')
            ver = re.search(r'\*\*(?:' + form(v, 'brief', 'verification') + r'):?\*\*:?\s*([^\n*]*)', brief, re.I)
            if ver and re.search(r'\bV[34]\b', ver.group(1)) and not re.search(after, ver.group(1), re.I):
                add('question', f'{ver.group(1).strip()[:60]}: the user verifies it; agree now whether after archive')
            if c.get('size') == 'L':
                add('risk', 'size L: consider splitting it')
        if brief is not None:
            _, warns = pack_mod.build(repo, cid)
            for w in warns:
                if 'only proposed' in w:
                    add('question', w)
        n = criteria(md['requirements'], set(c['r']), cid)
        if n < 2 or n > 5:
            add('fix', f'{n} acceptance criteria (2–5 map one-to-one to scenarios)')
        if c['boards'] and not ui.get('run'):
            add('risk', 'visible (it names boards) and ship.ui.run is not set: no screenshots, the evidence step stops')
        level = next((lv for lv in LEVELS if any(x['level'] == lv for x in f)), 'ready')
        out.append({'id': cid, 'status': level, 'size': c.get('size', ''), 'model': c.get('model', ''),
                    'preAnswered': bool(brief and has_line(v, brief, 'pre_answered')), 'findings': f})

    hooks = ship.get('hooks') if isinstance(ship.get('hooks'), list) else []
    focus = [h.get('run', '?') for h in hooks if isinstance(h, dict) and h.get('focus') is True]
    open_rows = [row for row in m['inbox'] if row.get('type') in ('review', 'verify')
                 and row.get('state') not in ('done', 'rejected')]
    limit = int(ship.get('review_limit') or 8)
    wave = {'parallel': r['wave'], 'focusHooks': focus, 'openReviewRows': len(open_rows), 'reviewLimit': limit,
            'overReviewLimit': len(open_rows) >= limit}
    try:
        import forecast as fc
        own, pooled = fc.history(repo, fc.installed_projects())
        est = {}
        for c in startable:
            est[c['id']] = fc.estimate(c, ship, own, pooled)[0]
        if est:
            wave['forecast'] = fc.totals(repo, startable, est, ship, parallel)
            for item in out:
                e = est.get(item['id'])
                item['forecast'] = fc.forecast_line(e) if e else ''
            if wave['forecast'].get('budget') and wave['forecast']['usd'] > wave['forecast']['budget']:
                wave['overBudget'] = True
    except Exception as e:  # noqa: BLE001 — the forecast is a line of the report, never a reason to fail it
        wave['forecastError'] = str(e)
    return {'changes': out, 'wave': wave}


def fingerprint(repo, ids):
    """A hash of the briefs and the Tracker rows of these changes, without what a claim or a push changes."""
    v = lib.vocab(repo)
    tabs = lib.snapshot_tabs(repo)
    tracker = lib.read_tab_key(repo, v, 'tracker', tabs) or ''
    briefs = lib.read_tab_key(repo, v, 'briefs', tabs) or ''
    t = lib.find_table(tracker, v.col('change_id'), v.col('state'))
    drop = {lib.col(t, v.col(k)) for k in VOLATILE} if t else set()
    h = hashlib.sha256()
    for cid in sorted(ids):
        row = next((r for r in (t or {}).get('rows', []) if lib.cell(t, r, v.col('change_id')) == cid), None)
        if row is None:
            return None
        h.update('|'.join(lib.clean(x) for i, x in enumerate(row) if i not in drop).encode())
        h.update((pack_mod.brief_section(briefs, cid) or '').encode())
    return h.hexdigest()[:16]


def record_path(repo):
    return lib.groovio_dir(repo, 'readiness.json')


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('args', nargs='*')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--parallel', type=int)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--wave')
    ap.add_argument('--focus', choices=('now', 'later', 'skip'))
    ap.add_argument('--budget', type=float)
    a = ap.parse_args(argv)
    cmd = a.args[0] if a.args and a.args[0] in ('audit', 'record', 'check') else 'audit'
    ids = a.args[1:] if a.args and a.args[0] == cmd else a.args
    ship = lib.ship(a.repo) or {}

    if cmd == 'record':
        wave = [i for i in (a.wave or '').split(',') if i]
        fp = fingerprint(a.repo, wave) if wave else None
        if not wave or fp is None:
            print('readiness: record needs --wave with change-ids that are in the Tracker', file=sys.stderr)
            return 2
        rec = {'at': dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec='seconds'), 'wave': wave,
               'fingerprint': fp, 'focus': a.focus, 'budget': a.budget}
        path = record_path(a.repo)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(rec, f, indent=1)
        print(f'readiness: recorded {len(wave)} changes, focus {a.focus or "–"}, budget {a.budget or "–"} → {path}')
        return 0

    if cmd == 'check':
        try:
            with open(record_path(a.repo), encoding='utf-8') as f:
                rec = json.load(f)
        except (OSError, ValueError, TypeError):
            print('stale: no readiness record (run /readiness)')
            return 3
        wave = [i for i in (ids or rec['wave']) if i in rec['wave']]
        missing = [i for i in ids if i not in rec['wave']]
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(rec['at'])).days
        why = ('not in the record: ' + ', '.join(missing)) if missing else \
              (f'{age} days old' if age >= MAX_AGE_DAYS else
               ('the briefs or Tracker rows changed since' if fingerprint(a.repo, rec['wave']) != rec['fingerprint']
                else ''))
        if why:
            print(f'stale: {why}')
            return 3
        print(json.dumps({'valid': True, 'wave': wave, 'focus': rec.get('focus'), 'budget': rec.get('budget'),
                          'at': rec['at']}))
        return 0

    res = audit(a.repo, ids, a.parallel or int(ship.get('parallel') or 2))
    if res is None:
        print('readiness: the snapshot has no Tracker (export the tabs, doc-sync › Snapshot)', file=sys.stderr)
        return 2
    if a.json:
        json.dump(res, sys.stdout, indent=1, ensure_ascii=False)
        print()
        return 0
    for c in res['changes']:
        head = f'{c["id"]}: {c["status"]}' + (f' · {c["forecast"]}' if c.get('forecast') else '')
        print(head)
        for x in c['findings']:
            print(f'  {x["level"]}: {x["what"]}')
    w = res['wave']
    print('wave: ' + (' ∥ '.join(w['parallel']) or 'nothing ready'))
    if w['focusHooks']:
        print('focus steps (ask once for the wave): ' + ', '.join(w['focusHooks']))
    print(f'open review and verify rows: {w["openReviewRows"]} of {w["reviewLimit"]}'
          + (' — at the limit, a wave starts nothing' if w['overReviewLimit'] else ''))
    t = w.get('forecast')
    if t:
        print(f'forecast: {t["changes"]} changes ≈ ${t["usd"]:.2f} (${t["low"]:.2f}–{t["high"]:.2f}) · '
              f'{t["tok"] / 1e6:.1f}M tok · {t["rounds"]} rounds'
              + (f' · {t["windows"]} window(s) of ${t["budget"]:g}' if 'windows' in t else '')
              + (f' · about {t["hours"]} h' if 'hours' in t else ''))
    if w.get('overBudget'):
        print('budget: the wave needs more than one 5-hour window at ship.budget: agree the 5-hour cap for this wave')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
