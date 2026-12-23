#!/usr/bin/env python3
"""Everything that waits on the user's decision, on one page they click through.

    decisions.py collect [<IN-NNN | AD-NN | change-id> …] [--empty] [--repo DIR]
    decisions.py serve <run> [--no-open] [--timeout MINUTES] [--repo DIR]
    decisions.py done <run>

collect: finds what is open in the doc snapshot (a Markdown doc: its files) and in the reports of a
wave, puts what blocks the most first, and writes `<run>/collected.json`, where <run> is a new folder
`<git common dir>/groovio/decide/<date-time>/`. Prints the run and the items as JSON:

  gate      a change stopped at a gate (its report.json), with the worker's question and options
  decision  an open `decision` row of the Inbox; the AD it cites is folded into it
  ad        an AD still `proposed` that no such row asks about
  review    a `review` row of the Inbox (to confirm or reword what a push wrote)

Each item has `blocks` (open changes waiting on it), `then` (how many more follow from those),
`critical` (it holds the critical path), `about` (the text of what it cites, for the model) and, where the
answer is always the same choice, `options`. `complete: false`: the model has to add the rest.
An `ad` or `review` that blocks nothing is `backlog`: complete as it is, folded away at the end of the page
with one button to accept them all. Only their ids are printed (`backlog`); the model adds nothing to them.
With ids: only those rows, ADs, or what blocks those changes (the run is made even when nothing does). --empty: a run without items, for a lane
that brings its own (design variants). `unprocessed` lists runs whose answers were sent and never written.

The model then writes `<run>/items.json`: {"title", "intro", "items": [...]}. An item with the id of a
collected one is laid over it (only the fields it names; "skip": true leaves it out), any other is added:

  {"id", "kind", "question", "context", "recommended": "<option key>" | null, "why", "multi": false, "image",
   "refs": ["AD-03", "R-012"],
   "options": [{"key": "a", "title", "text", "pros": [], "cons": [], "facts": [["label", "value"]],
                "flow": ["App", "Cache", "API"], "image": "/abs/board.png", "needs_note": false}]}

Every id in the page's text that the doc defines (AD-03, R-012, IN-004, BA-02, G2, a change-id) opens its detail
on the page: the row, the text under its heading, and where it is in the doc. `refs` are shown on the card as well.

serve: checks the items, serves the page on 127.0.0.1 (a random port and a secret path), opens the browser
and waits. Every click is kept in `<run>/draft.json`, so a closed tab or a timeout loses nothing. When the
user sends the page, the answers are written to `<run>/answers.json` (a gate's also into its report.json, as
`gate.answer`), printed as JSON, and the command ends: run it in the background and its end is the signal.
A run whose answers are already there prints them at once.

done: marks a run's answers as written into the doc.

Exit: 0; 1 the items have errors (one per line); 2 nothing to read (no snapshot, no such run); 3 the timeout
passed without an answer; 4 no page can be shown here (no local port, a remote or a headless session): ask in the chat.
Standard library only.
"""
import argparse
import datetime as dt
import glob
import hmac
import http.server
import json
import mimetypes
import os
import re
import secrets
import socketserver
import subprocess
import sys
import threading
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402
import mirror as mirror_mod  # noqa: E402
import pack as pack_mod  # noqa: E402
import route as route_mod  # noqa: E402

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'decisions.html')
KINDS = ('gate', 'decision', 'ad', 'design', 'question', 'review')
IMAGES = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg')
ABOUT_MAX = 1200          # characters per cited section
TERM_MAX = 4000           # characters of a detail on the page
MAX_BODY = 1_000_000
DONE = {'archived', 'rejected'}


def fail(msg, code):
    print('decisions: ' + msg, file=sys.stderr)
    return code


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path, data):
    tmp = f'{path}.{os.getpid()}.{threading.get_ident()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# ---- collect ---------------------------------------------------------------------------------------------

def downstream(changes, roots):
    """Open changes that wait, directly or not, on one of `roots` (the roots left out)."""
    out, grew = set(roots), True
    while grew:
        new = {c['id'] for c in changes if c['id'] not in out and out & set(c.get('dependsOn', []))}
        out |= new
        grew = bool(new)
    return out - set(roots)


def cited(md, ids):
    """The sections and table rows of the doc that define these AD and R ids, cut to a readable length."""
    out = {}
    for ref in ids:
        text = (md['decisions'] if ref.startswith('AD-') else md['requirements']) or ''
        parts = []
        for t in lib.tables(text):
            parts += [' | '.join(lib.clean(c) for c in r) for r in t['rows'] if r and lib.clean(r[0]) == ref]
        for _, title, start, end in lib.sections(text):
            if re.match(re.escape(ref) + r'\b', lib.clean(title)):
                parts.append(lib.section_text(text, start, end))
                break
        if parts:
            body = '\n'.join(parts)
            out[ref] = body if len(body) <= ABOUT_MAX else body[:ABOUT_MAX - 1] + '…'
    return out


def reasoning(decisions, ad):
    """The text under an AD's own heading, as plain text of a few lines."""
    for _, title, start, end in lib.sections(decisions or ''):
        if re.match(re.escape(ad) + r'\b', lib.clean(title)):
            body = re.sub(r'\*\*|`', '', lib.section_text(decisions, start + 1, end)).strip()
            return body if len(body) <= 400 else body[:399] + '…'
    return ''


def gate_reports(repo):
    """{change: (path, gate)} of the wave's workers that stopped at a gate."""
    out = {}
    root = os.path.dirname(lib.common_dir(repo) or os.path.join(lib.top(repo), '.git'))
    for path in sorted(glob.glob(os.path.join(root, '.claude', 'ship', '*', 'report.json'))):
        r = read_json(path)
        if isinstance(r, dict) and r.get('status') == 'gate' and isinstance(r.get('gate'), dict):
            out[r.get('change') or os.path.basename(os.path.dirname(path))] = (path, r['gate'])
    return out


def gate_item(cid, gate):
    options = [{'title': str(o)} for o in gate.get('options') or []]
    rec = str(gate.get('recommendation') or '').strip()
    low = rec.lower()
    hit = [i for i, o in enumerate(options) if low and (o['title'].strip().lower() in low or low in o['title'].lower())]
    return {'id': f'{gate.get("id") or "G?"} {cid}', 'kind': 'gate', 'change': cid,
            'question': str(gate.get('question') or ''), 'context': str(gate.get('what') or ''), 'options': options,
            'recommended': chr(97 + hit[0]) if len(hit) == 1 else None, 'why': rec, 'blocks': [cid],
            'complete': bool(gate.get('question')) and len(options) >= 2}


def fixed(v, *keys):
    """Ready-made options from the locale: (option key, ui key, needs a note)."""
    return [dict({'key': k, 'title': v.ui('decide.' + ui)}, **({'needs_note': True} if note else {}))
            for k, ui, note in keys]


def collect(repo, ids):
    v = lib.vocab(repo)
    m = mirror_mod.build(repo)
    if m is None:
        return None
    accept = lambda: fixed(v, ('a', 'accept', False), ('b', 'accept_changes', True), ('c', 'reject', True))
    tabs = lib.snapshot_tabs(repo)
    md = {k: lib.read_tab_key(repo, v, k, tabs) for k in ('map', 'inbox', 'decisions', 'requirements', 'briefs')}
    archived = route_mod.archived_ids(repo)
    r = route_mod.route(m, archived, 1, v)
    done = set(archived) | {c['id'] for c in m['changes'] if c['state'] in DONE}
    live = [c for c in m['changes'] if c['id'] not in done]
    live_ids = {c['id'] for c in live}
    path = set(r['path']) if len(r['path']) > 1 else set()

    # proposed ADs, with the open changes that name them (the register's Change-id, a brief that cites them)
    briefs = {c['id']: lib.ids_in(pack_mod.brief_section(md['briefs'] or '', c['id']) or '', r'AD-\d+') for c in live}
    ads = {}
    table = lib.find_table(md['decisions'], v.col('id'), v.col('state')) if md['decisions'] else None
    for row in (table or {}).get('rows', []):
        ad = lib.cell(table, row, v.col('id'))
        if not re.fullmatch(r'AD-\d+', ad) or \
                v.key('decision_state', lib.cell(table, row, v.col('state'))) != 'proposed':
            continue
        i = lib.col(table, v.col('change_id'))
        named = lib.split_list(row[i]) if i is not None and i < len(row) else []
        named += [cid for cid, refs in briefs.items() if ad in refs]
        ads[ad] = {'text': lib.cell(table, row, v.col('decision')),
                   'changes': [c for c in dict.fromkeys(named) if c in live_ids]}

    # the mirror cuts a row's text to 140 characters: the full one comes from the table itself
    full = {}
    for name in ('inbox', 'map'):
        t = lib.find_table(md[name], v.col('id'), v.col('state'), v.col('change_id')) if md[name] else None
        if t:
            full = {lib.cell(t, row, v.col('id')): (lib.cell(t, row, v.col('text')), lib.cell(t, row, v.col('refs')),
                                                   lib.cell(t, row, v.col('date'))) for row in t['rows']}
            break

    items = [gate_item(cid, gate) for cid, (_, gate) in gate_reports(repo).items() if not gate.get('answer')]
    folded = set()
    for row in m['inbox']:
        kind = row['type']
        if kind not in ('decision', 'review') or (kind == 'decision' and row['state'] != 'new'):
            continue
        text, refs, date = full.get(row['id'], (row['text'], '', ''))
        text = text or row['text']
        refs = lib.ids_in(text + ' ' + refs, r'(?:AD|R)-\d+')
        item = {'id': row['id'], 'kind': kind, 'question': text, 'date': date, 'refs': refs, 'complete': False,
                'blocks': [c for c in row['changeIds'] if c in live_ids]}
        if kind == 'review':
            item.update(options=fixed(v, ('a', 'confirm', False), ('b', 'reword', True), ('c', 'reject', True)),
                        recommended=None, complete=True, blocks=[])
        else:
            mine = [x for x in refs if x in ads]
            folded.update(mine)
            item['ads'] = mine
            item['blocks'] = list(dict.fromkeys(item['blocks'] + [c for x in mine for c in ads[x]['changes']]))
            ba = re.match(r'(BA-\d+)\s*:', text)
            if ba:
                item.update(ba=ba.group(1), options=accept())
        items.append(item)
    for ad, a in ads.items():
        if ad not in folded:
            items.append({'id': ad, 'kind': 'ad', 'question': a['text'], 'refs': [ad], 'blocks': a['changes'],
                          'options': accept(), 'complete': False})
    want = set(ids)
    for it in items:
        it['then'] = len(downstream(live, it['blocks'])) if it['blocks'] else 0
        it['critical'] = bool(path & set(it['blocks']))
        about = cited(md, it.get('refs', []))
        if it['kind'] in ('ad', 'review') and not it['blocks'] and it['id'] not in want:
            it.update(backlog=True, complete=True, recommended=None)
            if it['kind'] == 'ad':
                it['context'] = reasoning(md['decisions'], it['id'])
        elif about:
            it['about'] = about
    if ids:
        items = [i for i in items if want & ({i['id'], i.get('change')} | set(i['blocks']) | set(i.get('ads', [])))]
    stage = {'gate': 0, 'review': 2}
    items.sort(key=lambda i: (bool(i.get('backlog')), stage.get(i['kind'], 1), not i['critical'], -(len(i['blocks']) + i['then']), i['id']))
    return {'lang': v.lang, 'items': items}


def unprocessed(repo):
    return [os.path.dirname(p) for p in sorted(glob.glob(os.path.join(lib.groovio_dir(repo, 'decide'), '*',
                                                                      'answers.json')))
            if not os.path.exists(os.path.join(os.path.dirname(p), 'processed'))]


def new_run(repo):
    base = os.path.join(lib.groovio_dir(repo, 'decide'), dt.datetime.now().strftime('%Y-%m-%d-%H%M%S'))
    path, n = base, 1
    while True:
        try:
            os.makedirs(path)
            return path
        except FileExistsError:
            n += 1
            path = f'{base}-{n}'


# ---- the items of a run ----------------------------------------------------------------------------------

def load_items(run):
    """(page dict, errors): the collected items with the model's laid over them."""
    collected = read_json(os.path.join(run, 'collected.json')) or {'items': []}
    path = os.path.join(run, 'items.json')
    mine = read_json(path) if os.path.exists(path) else {}
    if mine is None:
        return None, ['items.json is not valid JSON']
    if not isinstance(mine, dict) or not isinstance(mine.get('items', []), list) or \
            not all(isinstance(i, dict) for i in mine.get('items', [])):
        return None, ['items.json must be {"title", "intro", "items": [{…}]}']
    items = [dict(i) for i in collected['items']]
    at = {i['id']: n for n, i in enumerate(items)}
    errors = []
    for i in mine.get('items', []):
        iid = str(i.get('id') or '')
        if not iid:
            errors.append('an item has no id')
        elif iid in at:
            items[at[iid]].update(i)
            if 'options' in i:
                items[at[iid]].pop('backlog', None)      # it has options of its own now: a card like the others
        else:
            at[iid] = len(items)
            items.append(dict(i))
    # the backlog stays last, also behind the items the model added
    items = sorted((i for i in items if not i.get('skip')), key=lambda i: bool(i.get('backlog')))
    for i in items:
        errors += check_item(i)
    if not items and not errors:
        errors.append('there is nothing to decide in this run')
    return {'title': str(mine.get('title') or ''), 'intro': str(mine.get('intro') or ''), 'items': items}, errors


def strings(x):
    return isinstance(x, list) and all(isinstance(s, str) for s in x)


def check_item(i):
    iid, errors = i.get('id'), []
    err = lambda what: errors.append(f'{iid}: {what}')
    i.setdefault('kind', 'question')
    if i['kind'] not in KINDS:
        err(f'kind {i["kind"]!r} is not one of ' + ', '.join(KINDS))
    if not str(i.get('question') or '').strip():
        err('no question')
    if not strings(i.get('refs') or []):
        err('refs must be a list of strings')
    options = i.get('options')
    if not isinstance(options, list) or not all(isinstance(o, dict) for o in options) or not 2 <= len(options) <= 6:
        err('needs 2 to 6 options')
        return errors
    for n, o in enumerate(options):
        o['key'] = str(o.get('key') or chr(97 + n)).lower()
        if not re.fullmatch(r'[a-z]', o['key']):
            err(f'option key {o["key"]!r} is not one letter')
        if not str(o.get('title') or '').strip():
            err(f'option {o["key"]} has no title')
        for k in ('pros', 'cons', 'flow'):
            if not strings(o.get(k) or []):
                err(f'option {o["key"]}: {k} must be a list of strings')
        facts = o.get('facts') or []
        if not isinstance(facts, list) or not all(isinstance(f, list) and len(f) == 2 for f in facts):
            err(f'option {o["key"]}: facts must be a list of [label, value]')
    keys = [o['key'] for o in options]
    if len(set(keys)) != len(keys):
        err('two options have the same key')
    if i.get('recommended') is not None:
        i['recommended'] = str(i['recommended']).lower()
        if i['recommended'] not in keys:
            err(f'recommended {i["recommended"]!r} is not an option')
    elif 'recommended' not in i:
        err('no recommended option (null when there honestly is none)')
    for what, img in [('image', i.get('image'))] + [(f'option {o["key"]}: image', o.get('image')) for o in options]:
        if img and (not str(img).lower().endswith(IMAGES) or not os.path.isfile(str(img))):
            err(f'{what} {img} is not an image file')
    return errors


# ---- what the ids on the page mean -----------------------------------------------------------------------

WORD = re.compile(r'[\w-]+')
TERM_TABS = {'AD': ('decisions',), 'R': ('requirements',), 'IN': ('inbox', 'map', 'inbox_archive'),
             'BA': ('business_analysis', 'inbox', 'map')}


def plain(md):
    """Markdown as readable plain text."""
    out = []
    for line in (md or '').split('\n'):
        if re.match(r'\s*\|?\s*:?-{3,}', line):
            continue
        if line.lstrip().startswith('|'):
            line = ' · '.join(c for c in line.strip().strip('|').split('|') if c.strip())
        line = re.sub(r'^\s*#{1,6}\s+', '', line)
        line = re.sub(r'^(\s*)[-*]\s+(?:\[( |x|X)\]\s+)?',
                      lambda m: m.group(1) + ('• ' if m.group(2) is None else '☐ ' if m.group(2) == ' ' else '☑ '), line)
        out.append(lib.clean(re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', line)))
    text = re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()
    return text if len(text) <= TERM_MAX else text[:TERM_MAX - 1] + '…'


class Terms:
    """The doc's own words about an id: {'title', 'facts': [[column, value]], 'text', 'where'}."""

    def __init__(self, repo, v):
        self.v, self.tabs = v, lib.snapshot_tabs(repo)
        self.files = bool(lib.markdown_dir(repo))
        self.md = {}
        for k in ('decisions', 'requirements', 'inbox', 'map', 'inbox_archive', 'business_analysis', 'protocol',
                  'tracker', 'tracker_archive', 'briefs'):
            self.md[k] = lib.read_tab_key(repo, v, k, self.tabs) or ''
        self.tables = {k: lib.tables(text) for k, text in self.md.items()}
        self.changes = {}
        for k in ('tracker', 'tracker_archive'):
            for t in self.tables[k]:
                if lib.col(t, v.col('change_id')) is not None and lib.col(t, v.col('state')) is not None:
                    for row in t['rows']:
                        self.changes.setdefault(lib.cell(t, row, v.col('change_id')), (k, t, row))

    def where(self, key):
        e = lib.tab_entry(self.v, key, self.tabs) or {}
        return str((e.get('id') if self.files else e.get('name')) or '')

    def row(self, t, row, skip):
        """(title, facts) of a table row: its text column, then every other cell that says something."""
        names = [lib.col(t, self.v.col(c)) for c in ('decision', 'requirement', 'text', 'what', 'capability')]
        at = next((n for n in names if n is not None and n < len(row)), 1 if skip == 0 and len(row) > 1 else None)
        facts = [[t['header'][n], lib.clean(c)] for n, c in enumerate(row)
                 if n not in (at, skip) and n < len(t['header']) and lib.clean(c) not in lib.NONE]
        return (lib.clean(row[at]) if at is not None else ''), facts

    def get(self, ref):
        if ref in self.changes:
            key, t, row = self.changes[ref]
            title, facts = self.row(t, row, lib.col(t, self.v.col('change_id')))
            return {'title': title, 'facts': facts, 'where': self.where(key),
                    'text': plain(pack_mod.brief_section(self.md['briefs'], ref))}
        if re.fullmatch(r'G\d+', ref):
            m = re.search(r'^\s*[-*]\s+\*\*' + ref + r'\b([^*]*)\*\*:?\s*(.*)$', self.md['protocol'], re.M)
            if m:
                return {'title': plain(m.group(1)).strip(' :.–—-'), 'facts': [], 'text': plain(m.group(2)),
                        'where': self.where('protocol')}
        elif not re.fullmatch(r'[A-Z]{1,5}-\d+', ref):
            return None
        for key in ('protocol',) if ref[0] == 'G' and '-' not in ref else TERM_TABS.get(ref.split('-')[0], ('map', 'requirements', 'decisions')):
            out = None
            for t in self.tables[key]:
                row = next((r for r in t['rows'] if r and lib.clean(r[0]) == ref), None)
                if row:
                    title, facts = self.row(t, row, 0)
                    out = {'title': title, 'facts': facts, 'text': '', 'where': self.where(key)}
                    break
            for _, title, start, end in lib.sections(self.md[key]):
                if re.match(re.escape(ref) + r'(?![\w-])', lib.clean(title)):
                    name = lib.clean(title)[len(ref):].strip(' :.–—-')
                    out = out or {'title': name, 'facts': [], 'where': self.where(key)}
                    out['title'] = out['title'] or name
                    out['text'] = plain(lib.section_text(self.md[key], start + 1, end))
                    break
            if out:
                return out
        return None


def terms(repo, v, page):
    """{id: detail} for every id the page mentions, also inside another detail."""
    index, out, seen = Terms(repo, v), {}, set()
    queue = [json.dumps([page['intro'], [{k: x for k, x in i.items() if k != 'about'} for i in page['items']]],
                        ensure_ascii=False).replace('\\n', ' ')]
    while queue:
        for word in WORD.findall(queue.pop()):
            if word in seen:
                continue
            seen.add(word)
            t = index.get(word)
            if t:
                out[word] = t
                queue.append(json.dumps(t, ensure_ascii=False).replace('\\n', ' '))
    return out


def page_data(page, v, draft):
    """What the page gets: no local paths (an image is a number) and nothing meant for the model only."""
    images, items = [], []

    def image(path):
        if not path:
            return None
        images.append(os.path.abspath(path))
        return len(images) - 1
    for i in page['items']:
        out = {k: i.get(k) for k in ('id', 'kind', 'question', 'context', 'recommended', 'why', 'blocks', 'then',
                                     'critical')}
        out['refs'] = [r for r in i.get('refs') or [] if r != i['id']]
        out.update(multi=bool(i.get('multi')), backlog=bool(i.get('backlog')), image=image(i.get('image')), options=[
            dict({k: o.get(k) for k in ('key', 'title', 'text', 'pros', 'cons', 'facts', 'flow')},
                 needs_note=bool(o.get('needs_note')), image=image(o.get('image'))) for o in i['options']])
        items.append(out)
    ui = {k[len('decide.'):]: (v.data.get('ui') or {}).get(k) or text
          for k, text in v.en.get('ui', {}).items() if k.startswith('decide.')}
    return {'lang': v.lang, 'title': page['title'], 'intro': page['intro'], 'items': items, 'ui': ui,
            'draft': draft or {}}, images


def clean_picks(page, raw):
    """{item id: {'choice': [...], 'later': bool, 'note': str}} with only what the page could have sent."""
    out = {}
    for i in page['items'] if isinstance(raw, dict) else []:
        p = raw.get(i['id'])
        if not isinstance(p, dict):
            continue
        picked = p.get('choice') if isinstance(p.get('choice'), list) else []
        choice = [o['key'] for o in i['options'] if o['key'] in picked]
        out[i['id']] = {'choice': choice if i.get('multi') else choice[:1], 'later': p.get('later') is True,
                        'note': str(p.get('note') or '')[:4000].strip()}
    return out


def answers(page, picks):
    rows = []
    for i in page['items']:
        p = picks.get(i['id']) or {'choice': [], 'later': False, 'note': ''}
        picked = [o for o in i['options'] if o['key'] in p['choice']]
        # "with changes" without the changes is not an answer; the recommended option carries its reason in `why`
        vague = not p['note'] and any(o.get('needs_note') and not (o['key'] == i.get('recommended') and i.get('why'))
                                      for o in picked)
        state = 'later' if p['later'] else 'answered' if (picked or p['note']) and not vague else 'open'
        row = {'id': i['id'], 'kind': i['kind'], 'state': state, 'question': i['question'], 'choice': p['choice'],
               'titles': [o['title'] for o in picked], 'note': p['note']}
        for k in ('ads', 'ba', 'change', 'blocks'):
            if i.get(k):
                row[k] = i[k]
        if state == 'answered' and i.get('recommended'):
            row['asRecommended'] = p['choice'] == [i['recommended']]
            if row['asRecommended'] and i.get('why'):
                row['why'] = i['why']
        rows.append(row)
    return {'at': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
            'counts': {s: sum(r['state'] == s for r in rows) for s in ('answered', 'later', 'open')}, 'answers': rows}


def record_gates(repo, result):
    """A gate's answer goes into its report.json too, so the wave finds it even from another session."""
    reports = gate_reports(repo)
    for row in result['answers']:
        if row['kind'] != 'gate' or row['state'] != 'answered' or row.get('change') not in reports:
            continue
        path, gate = reports[row['change']]
        if row['id'].split(' ')[0] != (gate.get('id') or 'G?'):
            continue        # the worker stopped at another gate meanwhile
        report = read_json(path)
        report['gate']['answer'] = ' — '.join(x for x in (', '.join(row['titles']), row['note']) if x)
        write_json(path, report)


# ---- serve -----------------------------------------------------------------------------------------------

def handler(repo, run, page, html, images, token, finished):
    base = f'/{token}/'
    lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 30

        def log_message(self, *args):
            pass

        def allowed(self):
            # The secret path keeps other local programs out, the Host check a web page that rebinds its name here.
            host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
            return host == '127.0.0.1' and hmac.compare_digest(self.path[:len(base)].encode(), base.encode())

        def reply(self, code, body=b'', kind='application/json'):
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy',
                             "default-src 'none'; img-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; "
                             "script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self.allowed():
                return self.reply(404)
            rest = self.path[len(base):]
            if rest == '':
                return self.reply(200, html().encode(), 'text/html; charset=utf-8')
            m = re.fullmatch(r'image/(\d+)', rest)
            if m and int(m.group(1)) < len(images):
                path = images[int(m.group(1))]
                try:
                    with open(path, 'rb') as f:
                        body = f.read()
                except OSError:
                    return self.reply(404)
                return self.reply(200, body, mimetypes.guess_type(path)[0] or 'application/octet-stream')
            return self.reply(404)

        def do_POST(self):
            if not self.allowed() or self.headers.get('Content-Type') != 'application/json':
                return self.reply(404)
            try:
                n = int(self.headers.get('Content-Length') or 0)
                if not 0 < n <= MAX_BODY:
                    return self.reply(413)
                picks = clean_picks(page, json.loads(self.rfile.read(n)))
            except ValueError:
                return self.reply(400)
            with lock:
                if finished.is_set():
                    return self.reply(409)
                if self.path == base + 'draft':
                    write_json(os.path.join(run, 'draft.json'), picks)
                    return self.reply(200, b'{}')
                if self.path != base + 'send':
                    return self.reply(404)
                result = dict(answers(page, picks), run=run)
                write_json(os.path.join(run, 'draft.json'), picks)
                write_json(os.path.join(run, 'answers.json'), result)
                record_gates(repo, result)
                try:
                    self.reply(200, b'{}')
                finally:
                    finished.set()
    return Handler


class Server(http.server.ThreadingHTTPServer):
    def server_bind(self):
        """Without HTTPServer's lookup of the host's name: nothing uses it, and it takes 30 s where DNS does not answer."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def open_browser(url):
    try:
        if sys.platform == 'darwin':
            return subprocess.run(['open', url], capture_output=True, timeout=20).returncode == 0
        return webbrowser.open(url)
    except (OSError, subprocess.TimeoutExpired, webbrowser.Error):
        return False


def serve(repo, run, show, minutes):
    if not os.path.isdir(run):
        return fail(f'no such run: {run}', 2)
    sent = read_json(os.path.join(run, 'answers.json'))
    if sent:
        print(json.dumps(sent, ensure_ascii=False, indent=1))
        return 0
    page, errors = load_items(run)
    if errors:
        for e in errors:
            print('error: ' + e)
        return 1
    env = os.environ.get
    if show and (env('SSH_CONNECTION') or env('CLAUDE_CODE_REMOTE') == 'true' or
                 env('CLAUDE_CODE_ENTRYPOINT', '').startswith('sdk')):
        return fail('nobody would see a page of this session (remote or headless): ask in the chat', 4)
    v = lib.vocab(repo)
    page['title'] = page['title'] or v.ui('decide.title')
    images = page_data(page, v, None)[1]
    details = terms(repo, v, page)
    link = lib.claude_md_links(repo).get('doc') or ''
    doc = link if link.startswith('https://') else None
    with open(PAGE, encoding='utf-8') as f:
        template = f.read()

    def html():
        data, _ = page_data(page, v, read_json(os.path.join(run, 'draft.json')))
        data.update(terms=details, doc=doc)
        # inside <script>: no `</script>`, no `<!--`
        return template.replace('/*DATA*/null', json.dumps(data, ensure_ascii=False).replace('<', '\\u003c'), 1)
    token, finished = secrets.token_urlsafe(24), threading.Event()
    try:
        server = Server(('127.0.0.1', 0), handler(repo, run, page, html, images, token, finished))
    except OSError as e:
        return fail(f'cannot listen on 127.0.0.1 ({e}): ask in the chat', 4)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_address[1]}/{token}/'
    waits = sum(bool(i.get('backlog')) for i in page['items'])
    print(f'page: {url} ({len(page["items"]) - waits} decisions, {waits} in the backlog; waiting for the user to send it)', flush=True)
    if show and not open_browser(url):
        print('browser: it did not open; give the user the address', flush=True)
    ok = finished.wait(minutes * 60)
    server.shutdown()
    server.server_close()
    if not ok:
        return fail(f'no answer in {minutes:g} minutes; the clicks so far are kept, serve the same run again', 3)
    print(json.dumps(read_json(os.path.join(run, 'answers.json')), ensure_ascii=False, indent=1))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('collect', 'serve', 'done'))
    ap.add_argument('args', nargs='*')
    ap.add_argument('--repo', default=os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    ap.add_argument('--empty', action='store_true')
    ap.add_argument('--no-open', action='store_true')
    ap.add_argument('--timeout', type=float, default=480, help='minutes (default 480)')
    a = ap.parse_args(argv)
    if a.command == 'collect':
        if not lib.common_dir(a.repo):
            return fail(f'{a.repo} is not a git repository', 2)
        data = {'lang': lib.project_lang(a.repo), 'items': []} if a.empty else collect(a.repo, a.args)
        if data is None:
            return fail('the snapshot has no Tracker (export the tabs, doc-sync › Snapshot)', 2)
        run = None
        if a.empty or a.args or data['items']:       # with ids: a lane may add its own items to none
            run = new_run(a.repo)
            write_json(os.path.join(run, 'collected.json'), data)
        shown = [i for i in data['items'] if not i.get('backlog')]
        print(json.dumps({'run': run, 'unprocessed': unprocessed(a.repo), 'lang': data['lang'], 'items': shown,
                          'backlog': [i['id'] for i in data['items'] if i.get('backlog')]}, ensure_ascii=False, indent=1))
        return 0
    if len(a.args) != 1:
        return fail(f'{a.command} needs the run folder', 2)
    run = os.path.abspath(a.args[0])
    if a.command == 'serve':
        return serve(a.repo, run, not a.no_open, a.timeout)
    if not os.path.exists(os.path.join(run, 'answers.json')):
        return fail(f'{run} has no answers', 2)
    with open(os.path.join(run, 'processed'), 'w', encoding='utf-8') as f:
        f.write(dt.datetime.now().astimezone().isoformat(timespec='seconds') + '\n')
    print('decisions: done')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
