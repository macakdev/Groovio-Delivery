#!/usr/bin/env python3
"""The wiki covers the plugin: a page for every skill, agent and script, every hook and `ship:` key named,
every relative link resolving, and no script flag documented that the script does not have.

    python3 -I tests/test_wiki.py

The inventory comes from the files, so a new skill, agent, script, hook or key fails here until it has
its page or its line.
"""
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = os.path.join(ROOT, "wiki")
LINK = re.compile(r"\]\(([^)\s]+)\)")
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")
FENCE = re.compile(r"^```.*?^```", re.M | re.S)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def skills():
    return sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md")))


def agents():
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(ROOT, "agents", "*.md")))


def scripts():
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "scripts", "*.py")) + glob.glob(os.path.join(ROOT, "scripts", "*.sh"))):
        out.append((os.path.splitext(os.path.basename(p))[0], p))
    return out


def ship_keys():
    """Keys of the README `ship:` example: top level as `key`, mapping children as `parent.child`."""
    text = read(os.path.join(ROOT, "README.md"))
    m = re.search(r"```yaml\nship:\n(.*?)```", text, re.S)
    keys, parent = [], None
    for line in m.group(1).splitlines():
        k = re.match(r"^( +)([a-z_]+):", line)
        if not k:
            continue
        indent, name = len(k.group(1)), k.group(2)
        if indent == 2:
            keys.append(name)
            parent = name
        elif indent == 4 and parent:
            keys.append(f"{parent}.{name}")
    return keys


def pages():
    return sorted(glob.glob(os.path.join(WIKI, "**", "*.md"), recursive=True))


class Coverage(unittest.TestCase):
    def test_index_pages(self):
        for rel in ("README.md", "skills/README.md", "agents/README.md", "scripts/README.md"):
            self.assertTrue(os.path.exists(os.path.join(WIKI, rel)), f"wiki/{rel} is missing")

    def test_every_skill_has_a_page(self):
        index = read(os.path.join(WIKI, "skills", "README.md"))
        for name in skills():
            self.assertTrue(os.path.exists(os.path.join(WIKI, "skills", f"{name}.md")), f"wiki/skills/{name}.md is missing")
            self.assertIn(f"({name}.md)", index, f"wiki/skills/README.md does not link {name}.md")

    def test_every_agent_has_a_page(self):
        index = read(os.path.join(WIKI, "agents", "README.md"))
        for name in agents():
            self.assertTrue(os.path.exists(os.path.join(WIKI, "agents", f"{name}.md")), f"wiki/agents/{name}.md is missing")
            self.assertIn(f"({name}.md)", index, f"wiki/agents/README.md does not link {name}.md")

    def test_every_script_has_a_page(self):
        index = read(os.path.join(WIKI, "scripts", "README.md"))
        for stem, _ in scripts():
            self.assertTrue(os.path.exists(os.path.join(WIKI, "scripts", f"{stem}.md")), f"wiki/scripts/{stem}.md is missing")
            self.assertIn(f"({stem}.md)", index, f"wiki/scripts/README.md does not link {stem}.md")

    def test_no_page_without_its_source(self):
        known = {"skills": set(skills()) | {"README"}, "agents": set(agents()) | {"README"},
                 "scripts": {s for s, _ in scripts()} | {"README"}}
        for section, names in known.items():
            for p in glob.glob(os.path.join(WIKI, section, "*.md")):
                stem = os.path.splitext(os.path.basename(p))[0]
                self.assertIn(stem, names, f"wiki/{section}/{stem}.md describes something the plugin does not have")

    def test_every_hook_script_is_described(self):
        hooks = json.load(open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8"))["hooks"]
        page = read(os.path.join(WIKI, "hooks.md"))
        for event, entries in hooks.items():
            self.assertIn(event, page, f"wiki/hooks.md does not name the {event} event")
            for entry in entries:
                for h in entry["hooks"]:
                    script = re.search(r"scripts/([\w.-]+)", h["command"]).group(1)
                    self.assertIn(script, page, f"wiki/hooks.md does not name {script}")

    def test_every_ship_key_is_documented(self):
        page = read(os.path.join(WIKI, "configuration.md"))
        for key in ship_keys():
            self.assertIn(f"`{key}`", page, f"wiki/configuration.md does not document `{key}`")


class Pages(unittest.TestCase):
    def test_titles_and_names(self):
        for p in pages():
            self.assertNotEqual(os.path.basename(p), "SKILL.md", f"{p}: a wiki page must not be called SKILL.md")
            self.assertTrue(read(p).startswith("# "), f"{os.path.relpath(p, ROOT)} must start with a '# ' title")

    def test_relative_links_resolve(self):
        for p in pages():
            for target in LINK.findall(read(p)):
                if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                    continue
                path = target.split("#", 1)[0]
                full = os.path.normpath(os.path.join(os.path.dirname(p), path))
                self.assertTrue(os.path.exists(full), f"{os.path.relpath(p, ROOT)}: link {target} does not resolve")

    def test_documented_flags_exist(self):
        """Every --flag on a code line that names a script must appear in that script's source."""
        sources = {os.path.basename(path): read(path) for _, path in scripts()}
        for p in pages():
            for block in FENCE.findall(read(p)):
                for line in block.splitlines():
                    for name, src in sources.items():
                        if name not in line:
                            continue
                        args = re.split(r"\||&&|;|#", line.split(name, 1)[1])[0]
                        for flag in FLAG.findall(args):
                            self.assertIn(flag, src, f"{os.path.relpath(p, ROOT)}: {name} has no {flag} ({line.strip()})")


if __name__ == "__main__":
    unittest.main()
