#!/usr/bin/env python3
"""PreToolUse (Edit, Write, MultiEdit, NotebookEdit, Bash): a ship-worker stays in its worktree.

The worker's boundaries (agents/ship-worker.md) were a prompt only; this makes the
ones that matter a refusal. It acts only when the hook input names the agent
(`agent_type` ending in `ship-worker`); the integrator, other agents and other
sessions are never touched, and when the field is missing it lets everything
through.

Allowed places: <project>/.claude/worktrees/ and <project>/.claude/ship/ (the
worktrees and the context packs). Refused:
- Edit/Write/MultiEdit/NotebookEdit of a file anywhere else (the main checkout above all), and inside a
  worktree of its copy of CLAUDE.md or of the Markdown product doc's folder (only the integrator writes them);
- in Bash, `cd <absolute path>` or `git -C <path>` outside them, and `git` without
  `-C` when no allowed `cd` came before it in the same call (it would run in the
  main checkout).
Anything it cannot parse or resolve (relative paths, variables) is let through. It does not tell one
worker's worktree from another's, and git subcommands (switch, merge, rebase, push) and `openspec archive`
inside the worktree are left to the worker's prompt.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
heavy_gate = None


def load_parser():
    """heavy-gate.py's shell parser, loaded only for a worker's Bash call (the hook runs on every call)."""
    global heavy_gate
    if heavy_gate is None:
        spec = importlib.util.spec_from_file_location('heavy_gate', os.path.join(HERE, 'heavy-gate.py'))
        heavy_gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(heavy_gate)
    return heavy_gate

FILE_TOOLS = {'Edit': 'file_path', 'Write': 'file_path', 'MultiEdit': 'file_path', 'NotebookEdit': 'notebook_path'}


def inside(path, roots):
    p = os.path.realpath(path)
    return any(p == r or p.startswith(r + os.sep) for r in roots)


def bash_problem(command, roots, depth=0):
    load_parser()
    segs = heavy_gate.segments(command)
    if segs is None:
        return None
    in_place = False
    for seg in segs:
        words = heavy_gate.strip_prefix(seg)
        if not words:
            continue
        if words[0] in ('bash', 'sh', 'zsh') and len(words) >= 3 and words[1] == '-c' and depth < 3:
            hit = bash_problem(words[2], roots, depth + 1)
            if hit:
                return hit
            continue
        if words[0] == 'cd' and len(words) > 1:
            target = words[1]
            if not os.path.isabs(target) or '$' in target:
                in_place = True          # cannot resolve: let it through
            elif inside(target, roots):
                in_place = True
            else:
                return f'cd {target}'
        elif words[0] == 'git':
            if '-C' in words:
                i = words.index('-C')
                target = words[i + 1] if i + 1 < len(words) else ''
                if os.path.isabs(target) and '$' not in target and not inside(target, roots):
                    return f'git -C {target}'
            elif not in_place:
                return ' '.join(words[:3])
    return None


def doc_folder(project):
    """A Markdown product doc's folder (`Product doc: product/`), relative to the checkout, or None."""
    try:
        with open(os.path.join(project, 'CLAUDE.md'), encoding='utf-8') as f:
            for line in f:
                if line.startswith('Product doc:'):
                    doc = line.split(':', 1)[1].strip()
                    return None if '://' in doc or not doc else os.path.normpath(doc)
    except OSError:
        pass
    return None


def reserved(path, worktrees, project):
    """Inside a worktree, the copies of what only the integrator writes: CLAUDE.md and a Markdown doc."""
    p = os.path.realpath(path)
    if not p.startswith(worktrees + os.sep):
        return None
    rel = p[len(worktrees) + 1:].split(os.sep, 1)  # <id>, path inside the worktree
    if len(rel) < 2:
        return None
    inner, folder = rel[1], doc_folder(project)
    if inner == 'CLAUDE.md' or (folder and (inner == folder or inner.startswith(folder + os.sep))):
        return f'{inner} (only the integrator writes CLAUDE.md and the product doc)'
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not str(data.get('agent_type') or '').endswith('ship-worker'):
        return 0
    project = os.path.realpath(os.environ.get('CLAUDE_PROJECT_DIR') or data.get('cwd') or os.getcwd())
    roots = [os.path.join(project, '.claude', 'worktrees'), os.path.join(project, '.claude', 'ship')]
    tool = data.get('tool_name') or ''
    ti = data.get('tool_input') or {}
    problem = None
    if tool in FILE_TOOLS:
        path = ti.get(FILE_TOOLS[tool]) or ''
        if path and os.path.isabs(path) and not inside(path, roots):
            problem = f'{tool} {path}'
        elif path and os.path.isabs(path):
            problem = reserved(path, roots[0], project)
    elif tool == 'Bash':
        problem = bash_problem(ti.get('command') or '', roots)
    if not problem:
        return 0
    reason = (
        f'A wave worker works only in its worktree and pack ({problem[:120]} is outside). '
        'Files: an absolute path under .claude/worktrees/<id>/ or .claude/ship/<id>/. '
        'Shell: `cd <worktree> && …`; git always as `git -C <worktree> …`. '
        'If the task really needs something outside, that is a gate for the integrator, not a workaround.'
    )
    json.dump({'hookSpecificOutput': {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': reason,
    }}, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
