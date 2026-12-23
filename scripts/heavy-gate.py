#!/usr/bin/env python3
"""PreToolUse (Bash): a heavy command runs only inside a check slot.

A project opts in with `heavy:` in the `ship:` block of openspec/config.yaml: a
regular expression for the commands that load the machine (full test suites,
builds, browsers), matched at the start of each simple command of a Bash call:

    heavy: 'npm run (ci|smoke|bench|build)|(npx )?playwright test'

A matching command that is not run through ship-lock.sh or ship-check.sh is
refused with the form that works, so every worker, the integrator, /fix and
any other session of the repo share the same slots (`ship.slots`). Without the
key the hook does nothing. When the command cannot be parsed it is let through.

    heavy-gate.py                  the hook (stdin: hook JSON)
    heavy-gate.py --test CMD ...   how the project's `heavy` treats each command: `refused` / `allowed`
    heavy-gate.py --pattern        the project's `heavy` regex on stdout; exit 1 when there is none
    heavy-gate.py --archives       the changes a shell line on stdin archives, one per line (`?`: cannot be told);
                                   for mark-archive.sh, which shares the parser
"""
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

SEPARATORS = set(';|&()\n')
PREFIX_WORDS = {'env', 'time', 'nohup', 'command', 'exec', 'nice'}
LOCKS = ('ship-lock.sh', 'ship-check.sh')


def heavy_pattern(project):
    """`ship.heavy` compiled, or None. Read with the shared `ship:` parser: only the block's own key (never
    `models.heavy`), quotes and a trailing comment handled as YAML does. No git call: it runs on every Bash call."""
    try:
        v = (lib.ship(project, root=project) or {}).get('heavy')
        return re.compile(v) if isinstance(v, str) and v else None
    except re.error:
        return None


def segments(command):
    """Simple commands of a shell line, as word lists. None when unparsable."""
    lex = shlex.shlex(command, posix=True, punctuation_chars=';|&()<>\n')
    lex.whitespace = ' \t\r'
    lex.whitespace_split = True
    out, cur = [], []
    try:
        for tok in lex:
            if tok.startswith('<<'):
                # A here-document: its body is data, not commands.
                break
            if tok and set(tok) <= SEPARATORS:
                if cur:
                    out.append(cur)
                cur = []
            else:
                cur.append(tok)
    except ValueError:
        return None
    if cur:
        out.append(cur)
    return out


def strip_prefix(words):
    i = 0
    while i < len(words):
        w = words[i]
        if re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', w) or w in PREFIX_WORDS:
            i += 1
        elif w == 'timeout' and i + 1 < len(words):
            i += 2
        else:
            break
    return words[i:]


def offending(command, pattern, depth=0):
    segs = segments(command)
    if segs is None:
        return None
    for seg in segs:
        words = strip_prefix(seg)
        if not words:
            continue
        if os.path.basename(words[0]) in LOCKS:
            continue
        if words[0] in ('bash', 'sh', 'zsh') and len(words) >= 3 and words[1] == '-c' and depth < 3:
            hit = offending(words[2], pattern, depth + 1)
            if hit:
                return hit
            continue
        text = ' '.join(words)
        if pattern.match(text):
            return text
    return None


SHELL_WORDS = {'do', 'then', 'else', 'elif', 'if', 'while', 'until', '!', '{'}
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$", re.S | re.M)


def archive_target(words):
    """What `openspec archive` in one simple command archives: a change-id, `?` when it cannot be told
    (a variable, no name), None when the command is something else."""
    words = strip_prefix(words)
    while words and words[0] in SHELL_WORDS:
        words = strip_prefix(words[1:])
    if words and words[0] in ('npx', 'bunx', 'pnpx'):
        words = words[1:]
        while words and words[0].startswith('-'):
            words = words[1:]
    if len(words) < 2 or os.path.basename(words[0]) != 'openspec' or words[1] != 'archive':
        return None
    if '--help' in words or '-h' in words:
        return None
    for w in words[2:]:
        if w and set(w) <= set('<>&0123456789') and set(w) & set('<>'):
            break
        if not w.startswith('-'):
            return w if re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', w) else '?'
    return '?'


def archives(command, depth=0):
    """Every `openspec archive` a shell line runs, as archive_target() names them. A command that cannot be
    parsed counts as one (`?`)."""
    segs = segments(HEREDOC.sub(r' \3', command))
    if segs is None:
        return ['?']
    out = []
    for words in segs:
        target = archive_target(words)
        if target:
            out.append(target)
        for i, w in enumerate(words[:-2]):
            if os.path.basename(w) in ('bash', 'sh', 'zsh') and words[i + 1] == '-c' and depth < 3:
                out += archives(words[i + 2], depth + 1)
    return out


def test(commands):
    """`heavy-gate.py --test CMD …`: how the project's `heavy` treats each command (for /init and /upgrade)."""
    pattern = heavy_pattern(os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
    if not pattern:
        print('no ship.heavy in openspec/config.yaml')
        return 1
    for c in commands:
        hit = offending(c, pattern)
        print(f"{'refused' if hit else 'allowed'}\t{c}")
    return 0


def main():
    if len(sys.argv) > 2 and sys.argv[1] == '--test':
        return test(sys.argv[2:])
    if sys.argv[1:] == ['--archives']:
        print('\n'.join(archives(sys.stdin.read())))
        return 0
    if len(sys.argv) == 2 and sys.argv[1] == '--pattern':
        pattern = heavy_pattern(os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
        if not pattern:
            return 1
        print(pattern.pattern)
        return 0
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (data.get('tool_input') or {}).get('command') or ''
    project = os.environ.get('CLAUDE_PROJECT_DIR') or data.get('cwd') or os.getcwd()
    pattern = heavy_pattern(project)
    if not pattern or not command:
        return 0
    hit = offending(command, pattern)
    if not hit:
        return 0
    lock = os.path.join(os.environ.get('CLAUDE_PLUGIN_ROOT', '<plugin>'), 'scripts', 'ship-lock.sh')
    reason = (
        f'A heavy command ({hit[:80]}) runs only in a check slot (ship.slots, shared by every worktree and session of the repo). '
        f'Run it as: "{lock}" run --shared -- bash -c {shlex.quote(command)} '
        f'— or the full check through ship-check.sh. Waiting for a slot is normal; for a wait over 10 min use run_in_background and Monitor.'
    )
    json.dump({'hookSpecificOutput': {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': reason,
    }}, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
