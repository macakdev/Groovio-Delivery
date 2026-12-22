"""Shared parts of the groovio-delivery scripts: git paths, the `ship:` block, the doc snapshot, Markdown tables.

Standard library only. Imported by the scripts next to it; they run with `python3 -I`, which keeps the
script's directory off sys.path, so each of them adds it first:

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
"""
import json
import os
import re
import subprocess
from datetime import datetime, timezone

NONE = {'', '–', '-', '—'}


# ---- git --------------------------------------------------------------------------------------------

def git(repo, *args):
    r = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def top(repo):
    return git(repo, 'rev-parse', '--show-toplevel') or os.path.abspath(repo)


def common_dir(repo):
    """The git common dir: never tracked, shared by every worktree of the repo."""
    common = git(repo, 'rev-parse', '--git-common-dir')
    if not common:
        return None
    if not os.path.isabs(common):
        common = os.path.join(repo, common)
    return os.path.abspath(common)


def groovio_dir(repo, *parts):
    c = common_dir(repo)
    return os.path.join(c, 'groovio', *parts) if c else None


# ---- the ship: block of openspec/config.yaml ---------------------------------------------------------

def ship_text(repo, root=None):
    """The raw lines under `ship:` (without that line), or None when the block is missing.

    `root` is the project folder itself: no git call to find the top level, for hooks that run on every tool call."""
    try:
        with open(os.path.join(root or top(repo), 'openspec', 'config.yaml'), encoding='utf-8') as f:
            lines = f.read().split('\n')
    except OSError:
        return None
    out, inside = [], False
    for line in lines:
        if re.match(r'ship:\s*(#.*)?$', line):
            inside = True
            continue
        if inside and line and not line.startswith((' ', '\t', '#')):
            break
        if inside:
            out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return '\n'.join(out) if inside else None


def _strip_comment(s):
    out, quote = [], None
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = None
        elif ch in '\'"':
            quote = ch
        elif ch == '#' and (i == 0 or s[i - 1] in ' \t'):
            break
        out.append(ch)
    return ''.join(out).rstrip()


def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in '\'"':
        inner = v[1:-1]
        return inner.replace("''", "'") if v[0] == "'" else inner.replace('\\\\', '\\').replace('\\"', '"')
    if len(v) >= 2 and v[0] == '[' and v[-1] == ']':  # a flow list: [a, 'b c', d]
        items = re.findall(r'''\s*('[^']*'|"[^"]*"|[^,]+)\s*(?:,|$)''', v[1:-1])
        return [_scalar(i) for i in items if i.strip()]
    if v in ('true', 'false'):
        return v == 'true'
    if re.fullmatch(r'-?\d+', v):
        return int(v)
    return v


_KEY = re.compile(r'([A-Za-z_][\w.-]*):(?:\s+(.*)|\s*)$')


def _block(lines, i, indent):
    """Parse the block starting at lines[i], whose entries sit at `indent`. Returns (value, next index)."""
    if lines[i][1].startswith('- '):
        out = []
        while i < len(lines) and lines[i][0] == indent and lines[i][1].startswith('- '):
            ind, text = lines[i]
            body = text[2:]
            rest = body.strip()
            inner = ind + 2 + (len(body) - len(body.lstrip()))
            if _KEY.match(rest):
                sub = [(inner, rest)]
                i += 1
                while i < len(lines) and lines[i][0] > ind:
                    sub.append(lines[i])
                    i += 1
                out.append(_block(sub, 0, inner)[0])
            else:
                out.append(_scalar(rest))
                i += 1
        return out, i
    out = {}
    while i < len(lines) and lines[i][0] >= indent:
        ind, text = lines[i]
        m = _KEY.match(text)
        if ind > indent or not m:
            i += 1
            continue
        key, val = m.group(1), (m.group(2) or '').strip()
        if val in ('|', '>', '|-', '>-'):
            j, parts = i + 1, []
            while j < len(lines) and lines[j][0] > indent:
                parts.append(lines[j][1])
                j += 1
            out[key], i = '\n'.join(parts), j
        elif val == '':
            nxt = lines[i + 1] if i + 1 < len(lines) else None
            if nxt and (nxt[0] > indent or (nxt[0] == indent and nxt[1].startswith('- '))):
                out[key], i = _block(lines, i + 1, nxt[0])
            else:
                out[key], i = None, i + 1
        else:
            out[key], i = _scalar(val), i + 1
    return out, i


def parse_block(text):
    """The YAML subset the `ship:` block uses: nested maps, lists of maps or scalars, quoted strings, comments."""
    lines = []
    for raw in (text or '').split('\n'):
        s = _strip_comment(raw.replace('\t', '  '))
        if s.strip():
            lines.append((len(s) - len(s.lstrip()), s.strip()))
    if not lines:
        return {}
    return _block(lines, 0, lines[0][0])[0]


def ship(repo, root=None):
    text = ship_text(repo, root)
    return None if text is None else parse_block(text)


def doc_state_path(repo):
    """The sync state file: `ship.doc_state`, else `.claude/doc-state.json`, relative to the top level."""
    rel = (ship(repo) or {}).get('doc_state')
    return os.path.join(top(repo), rel if isinstance(rel, str) and rel else os.path.join('.claude', 'doc-state.json'))


def claude_md_links(repo):
    """{'doc': url, 'canvas': url} from the `Product doc:` and `Design canvas:` lines of CLAUDE.md."""
    out = {}
    try:
        with open(os.path.join(top(repo), 'CLAUDE.md'), encoding='utf-8') as f:
            for line in f:
                m = re.match(r'(Product doc|Design canvas):\s*(\S+)', line)
                if m:
                    out.setdefault('doc' if m.group(1) == 'Product doc' else 'canvas', m.group(2))
    except OSError:
        pass
    return out


def doc_id(url):
    """The id a claude.ai artifact link ends with: a UUID, or its last 22 characters."""
    url = (url or '').strip().rstrip('/')
    m = re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', url)
    if m:
        return m.group(0)
    tail = url.rsplit('/', 1)[-1]
    return tail[-22:] if len(tail) >= 22 else tail


def backend(doc):
    """Where the product doc lives: `claude-docs` for a claude.ai link, `markdown` for a folder in the repo."""
    doc = (doc or '').strip()
    if not doc:
        return None
    return 'claude-docs' if re.match(r'https?://', doc) else 'markdown'


# ---- the doc snapshot (written by doc-snapshot.py) ---------------------------------------------------

TITLE_SEP = ' – '  # the connector names an export `<doc title> – <tab name>.md` (since 2026-12-22; before: `<tab name>.md`)


def state_tabs(repo):
    """{tab id: {'name', 'rev', …}} as the sync state file has them; {} without one."""
    try:
        with open(doc_state_path(repo), encoding='utf-8') as f:
            return json.load(f).get('tabs') or {}
    except (OSError, ValueError, AttributeError):
        return {}


def strip_title(raw, state, labels):
    """{tab id: tab name} from names that may carry the doc's title in front.

    `raw`: {tab id: name as exported}; `state`: {tab id: name in the state file}; `labels`: the known tab labels.
    An export does not say what the title is, and a tab's own name may contain the separator, so nothing is cut
    blindly: a title is what stands before a tab's known name, or before a label no other tab goes by. Once
    known, it is cut from every tab, also from a renamed one. The title most tabs agree on goes first, then the
    shortest. Without such evidence a name stays as it came."""
    names = dict(state, **raw)
    votes = {}
    for key, name in names.items():
        known = [state[key]] if state.get(key) and name.endswith(TITLE_SEP + state[key]) else [
            x for x in labels if name.endswith(TITLE_SEP + x)
            and not any(k != key and x in (names[k], state.get(k)) for k in names)]
        if known:
            title = name[:-len(TITLE_SEP + max(known, key=len))]
            votes[title] = votes.get(title, 0) + 1
    titles = sorted(votes, key=lambda t: (-votes[t], len(t)))
    return {key: next((name[len(t + TITLE_SEP):] for t in titles if name.startswith(t + TITLE_SEP)), name)
            for key, name in names.items()}


def tab_names(repo, exported=None):
    """{tab id: tab name} for every tab in the snapshot and the state file, without the doc's title.
    `exported`: {tab id: name} of an export that is not stored yet."""
    state = {k: t['name'] for k, t in state_tabs(repo).items() if t.get('name')}
    raw = {k: e.get('export') or e.get('name') or k for k, e in _stored_tabs(repo)['tabs'].items()}
    raw.update(exported or {})
    names = dict(state, **raw)
    if markdown_dir(repo) or not any(TITLE_SEP in n for n in names.values()):
        return names
    v = vocab(repo)
    labels = {f for k in {**(v.en.get('tabs') or {}), **(v.data.get('tabs') or {})} for f in v.forms('tabs', k)}
    return strip_title(raw, state, labels)


def snapshot_index(repo):
    """{'doc': id, 'tabs': {tab id: entry}} of the stored exports, each under its tab's own name (tab_names),
    also when its meta file was written with the doc's title in it."""
    out = _stored_tabs(repo)
    if out['tabs']:
        names = tab_names(repo)
        for key, e in out['tabs'].items():
            e['name'] = names[key]
    return out


def _stored_tabs(repo):
    """The per-tab `<tab id>.meta.json` files as written.

    One meta file per tab and no shared index: the tabs are exported in parallel, so several hooks write at
    the same moment, and a shared file would lose entries."""
    d = groovio_dir(repo, 'doc')
    out = {'tabs': {}}
    try:
        names = sorted(os.listdir(d))
    except (OSError, TypeError):
        return out
    for n in names:
        if not n.endswith('.meta.json'):
            continue
        try:
            with open(os.path.join(d, n), encoding='utf-8') as f:
                e = json.load(f)
        except (OSError, ValueError):
            continue
        if not os.path.exists(os.path.join(d, e.get('file', ''))):
            continue
        out['doc'] = e.pop('doc', out.get('doc'))
        out['tabs'][e.pop('id', n[:-len('.meta.json')])] = e
    return out


def markdown_dir(repo):
    """The folder of a Markdown product doc (`Product doc: product/`), or None for a Claude Doc."""
    doc = claude_md_links(repo).get('doc')
    if backend(doc) != 'markdown':
        return None
    return os.path.normpath(os.path.join(top(repo) or repo, doc))


TAB_FILE = re.compile(r'^(?:[0-9][0-9.]*[-_ ]+)?(.+)\.md$')


def tab_name(filename):
    """`03-Requirements.md` → `Requirements`: a leading number only orders the files."""
    m = TAB_FILE.match(filename)
    return m.group(1) if m else None


def markdown_tabs(repo, d):
    """The tabs of a Markdown doc: one file per tab, named by its label. Same entries as the snapshot's."""
    out = {}
    root = top(repo) or repo
    for dirpath, _, files in os.walk(d):
        for f in sorted(files):
            name = tab_name(f)
            if not name or f.lower() == 'readme.md':
                continue
            path = os.path.join(dirpath, f)
            st = os.stat(path)
            rel = os.path.relpath(path, root)
            at = datetime.fromtimestamp(st.st_mtime, timezone.utc).astimezone().isoformat(timespec='seconds')
            out[name] = {'id': rel, 'name': name, 'path': path, 'file': rel.replace(os.sep, '__'),
                         'rev': int(st.st_mtime), 'bytes': st.st_size, 'at': at}
    return out


def snapshot_tabs(repo):
    """Tab name → index entry (with `id` and `path`); the newest revision when a name is stored twice.
    For a Markdown doc the files in the repo are the snapshot."""
    md_dir = markdown_dir(repo)
    if md_dir:
        return markdown_tabs(repo, md_dir)
    d = groovio_dir(repo, 'doc')
    out = {}
    for key, e in (snapshot_index(repo).get('tabs') or {}).items():
        cur = out.get(e.get('name'))
        if cur is None or (e.get('rev') or 0) >= (cur.get('rev') or 0):
            out[e.get('name')] = dict(e, id=key, path=os.path.join(d, e['file']))
    return out


def read_tab(repo, name, tabs=None):
    e = (tabs if tabs is not None else snapshot_tabs(repo)).get(name)
    if not e:
        return None
    try:
        with open(e['path'], encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


# ---- Markdown as the connector exports it -----------------------------------------------------------

def clean(cell):
    """A cell or heading as plain text: no code ticks, no bold, no escapes."""
    s = re.sub(r'\\([\\|<>*_`\[\]#~-])', r'\1', cell or '')
    s = s.replace('`', '').replace('**', '')
    return s.strip()


def _cells(line):
    parts = re.split(r'(?<!\\)\|', line.strip())
    if parts and parts[0].strip() == '':
        parts = parts[1:]
    if parts and parts[-1].strip() == '':
        parts = parts[:-1]
    return [p.strip() for p in parts]


def tables(md):
    """Every pipe table: {'header': [...], 'rows': [[...]], 'line': index of the header line}. Cells are raw."""
    out, lines, i = [], (md or '').split('\n'), 0
    while i < len(lines) - 1:
        if lines[i].lstrip().startswith('|') and re.match(r'\s*\|?\s*:?-{3,}', lines[i + 1]):
            t = {'header': [clean(c) for c in _cells(lines[i])], 'rows': [], 'line': i}
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith('|'):
                t['rows'].append(_cells(lines[i]))
                i += 1
            out.append(t)
        else:
            i += 1
    return out


def _names(name):
    """A column name, or a list of names it may go by (a label in the project's language and its aliases)."""
    return [n.lower() for n in ([name] if isinstance(name, str) else name)]


def find_table(md, *columns):
    """The first table whose header has all of `columns` (case-insensitive; a column may be a list of names)."""
    for t in tables(md):
        have = [h.lower() for h in t['header']]
        if all(any(n in have for n in _names(c)) for c in columns):
            return t
    return None


def col(table, name):
    low = [h.lower() for h in table['header']]
    for n in _names(name):
        if n in low:
            return low.index(n)
    return None


def cell(table, row, name, default=''):
    i = col(table, name)
    return clean(row[i]) if i is not None and i < len(row) else default


def sections(md):
    """Headings as (level, title, first line, line after the section's last)."""
    lines = (md or '').split('\n')
    heads = []
    fence = False
    for n, line in enumerate(lines):
        if line.startswith('```'):
            fence = not fence
        m = None if fence else re.match(r'(#{1,6})\s+(.*)$', line)
        if m:
            heads.append((len(m.group(1)), m.group(2).strip(), n))
    out = []
    for k, (level, title, start) in enumerate(heads):
        end = len(lines)
        for lv, _, st in heads[k + 1:]:
            if lv <= level:
                end = st
                break
        out.append((level, title, start, end))
    return out


def section_text(md, start, end):
    return '\n'.join((md or '').split('\n')[start:end]).strip()


def ids_in(text, pattern):
    """All ids matching `pattern` (e.g. r'R-\\d+'), ranges such as „R-020 až R-024“ expanded, in order, unique."""
    out = []
    text = text or ''
    for m in re.finditer(r'\b([A-Z]+)-(\d+)\s*(?:až|–|—|-|to|bis|à)\s*\1-(\d+)\b', text):
        a, b, width = int(m.group(2)), int(m.group(3)), len(m.group(2))
        if re.fullmatch(pattern, f'{m.group(1)}-{m.group(2)}') and 0 < b - a < 200:
            for n in range(a, b + 1):
                out.append(f'{m.group(1)}-{n:0{width}d}')
    for m in re.finditer(r'\b' + pattern + r'\b', text):
        out.append(m.group(0))
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return sorted(uniq, key=lambda x: (x.split('-')[0], int(x.split('-')[1]))) if uniq else []


def split_list(text):
    """A cell holding a comma-separated list; what follows a ';' is a note. Dashes mean empty."""
    head = clean(text).split(';')[0]
    return [p.strip() for p in head.split(',') if p.strip() and p.strip() not in NONE]


# ---- the project's language (locale/<lang>.json) ---------------------------------------------------

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALE_DIR = os.path.join(PLUGIN_ROOT, 'locale')
DEFAULT_LANG = 'en'
# Before 1.0 every label was Slovak and there was no `ship.lang`: a project whose `ship.plugin` is older
# than 1.0 and has no `ship.lang` keeps reading its doc in Slovak until /upgrade writes the key.
LEGACY_LANG = 'sk'


def _version(text):
    return tuple(int(x) for x in re.findall(r'\d+', str(text or ''))[:3]) or None
PROJECT_LOCALE = os.path.join('.claude', 'groovio-locale.json')


def _forms(v):
    return [v] if isinstance(v, str) else list(v or [])


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def load_locale(lang):
    try:
        with open(os.path.join(LOCALE_DIR, f'{lang}.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


class Vocab:
    """The labels a project's doc uses, in its language. Code speaks in keys (`tracker`, `depends_on`,
    `archived`); the doc speaks in labels (`Tracker`, `Závisí od`, `archivované`). Reading accepts the
    language's forms and the English ones; writing uses the language's first form."""

    def __init__(self, lang, data, en):
        self.lang, self.data, self.en = lang, data, en

    def _get(self, src, group, key):
        node = src
        for part in group.split('.'):
            node = (node or {}).get(part)
        return (node or {}).get(key)

    def label(self, group, key):
        forms = _forms(self._get(self.data, group, key)) or _forms(self._get(self.en, group, key))
        return forms[0] if forms else key

    def forms(self, group, key):
        """Every name `key` may go by when reading: the language's forms first, then the English ones."""
        out = _forms(self._get(self.data, group, key)) + _forms(self._get(self.en, group, key))
        return list(dict.fromkeys(out)) or [key]

    def tab(self, key):
        return self.label('tabs', key)

    def col(self, key):
        """A column for find_table/col/cell: every name it may have."""
        return self.forms('columns', key)

    def key(self, group, label):
        """The key of a value label (`archivované` → `archived`); a label that starts with a known form
        (`čaká na bránu G3`) matches it. None when nothing matches."""
        low = clean(label or '').lower()
        if not low:
            return None
        node = self.data.get('values', {}).get(group, {})
        en = self.en.get('values', {}).get(group, {})
        for k in list(node) + [k for k in en if k not in node]:
            for f in self.forms('values.' + group, k):
                f = f.lower()
                if low == f or (low.startswith(f + ' ') and k == 'at_gate'):
                    return k
        return None

    def value(self, group, key):
        return self.label('values.' + group, key)

    def ui(self, key, **kw):
        text = self.data.get('ui', {}).get(key) or self.en.get('ui', {}).get(key) or key
        return text.format(**kw)


def project_lang(repo):
    conf = (ship(repo) if repo else None) or {}
    if conf.get('lang'):
        return str(conf['lang']).strip()
    v = _version(conf.get('plugin'))
    return LEGACY_LANG if v and v < (1, 0, 0) else DEFAULT_LANG


def vocab(repo=None, lang=None):
    """The project's vocabulary: `ship.lang` (see project_lang), the plugin's locale for it, then the project's
    own `.claude/groovio-locale.json` (written by /init for a language the plugin has no file for).
    Missing keys fall back to English."""
    lang = lang or project_lang(repo)
    en = load_locale('en') or {}
    data = load_locale(lang) or {}
    if repo:
        try:
            with open(os.path.join(top(repo) or repo, PROJECT_LOCALE), encoding='utf-8') as f:
                own = json.load(f)
            if own.get('lang', lang) == lang:
                data = _merge(data, own)
        except (OSError, ValueError, TypeError):
            pass
    return Vocab(lang, data or en, en)


def read_tab_key(repo, v, key, tabs=None):
    """A tab of the snapshot by its key, under any name it may go by."""
    tabs = tabs if tabs is not None else snapshot_tabs(repo)
    for name in v.forms('tabs', key):
        if name in tabs:
            return read_tab(repo, name, tabs)
    return None


def tab_entry(v, key, tabs):
    for name in v.forms('tabs', key):
        if name in tabs:
            return tabs[name]
    return None
