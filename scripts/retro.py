#!/usr/bin/env python3
"""Delivery retrospective metrics for one project: Claude Code sessions + git.

Reads ~/.claude/projects/<slug>/*.jsonl and the repo's git history; prints one
JSON document to stdout. Writes nothing. Standard library only.

usage: retro.py [--repo DIR] [--since YYYY-MM-DD] [--sessions DIR] [--samples N]
"""
import argparse
import collections
import glob
import json
import os
import re
import statistics
import subprocess
from datetime import datetime

# What the user's prompts say, in English and Slovak (the languages with a plugin locale). A project in
# another language gets these counts only for prompts in English.
PATTERNS = {
    "freeze_complaint": r"zamrz|mrzn|freez|why did you stop|stuck again",
    "skip_tests": r"test\w* nep[uú]š|nerob test|testy nerob|nepúšťaj|nepustaj|nerob testy|preskoč|"
                  r"skip (the )?tests|don'?t run (the )?tests|no tests",
    "no_spec": r"netreba (spec|ticket|celý openspec|samostatný spec)|nerob spec|nezakladal|bez ticket|"
               r"no spec|skip (the )?spec|without a spec|no ticket",
    "deploy": r"\bdeploy\b",
    "variants": r"\d\s*(-|–|až|to)?\s*\d?\s*(varian|návrh|dizajn|design|option)",
    "status_question": r"čo ďalej|čo treba urobiť|čo ostáva|sme hotov|ako sme na tom|v čom je problém|"
                       r"what'?s next|what now|where are we|are we done|what'?s left",
    "design_mismatch": r"podľa (toho )?dizajnu|nie ako je v dizajn|nesedí|zarovnanie nie je|"
                       r"(doesn'?t|does not) match the design|not like the design|misaligned",
}


def session_dir(repo, projects_dir):
    """The project's transcript folder: named after its path as given or resolved (a symlink); the one that exists."""
    names = [re.sub(r"[^A-Za-z0-9]", "-", p) for p in (os.path.abspath(repo), os.path.realpath(repo))]
    for name in names:
        if os.path.isdir(os.path.join(projects_dir, name)):
            return os.path.join(projects_dir, name)
    return os.path.join(projects_dir, names[0])


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True).stdout


def sessions(src, since, samples):
    out = dict(sessions=0, prompts=0, cost=0.0, turn_minutes=0, compactions=0, interrupts=0,
               commands=collections.Counter(), models=collections.Counter(), tools=collections.Counter(),
               tool_chars=collections.Counter(), refusals=collections.Counter(), gates=collections.Counter(),
               patterns=collections.Counter(), samples=collections.defaultdict(list), freezes=[], ctx=[])
    for path in sorted(glob.glob(os.path.join(src, "*.jsonl")), key=os.path.getmtime):
        names, last_ctx, cost, seen = {}, None, 0.0, False
        for line in open(path, errors="replace"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            ts = o.get("timestamp") or ""
            if since and ts and ts[:10] < since:
                continue
            if o.get("isSidechain"):
                continue
            t = o.get("type")
            if t == "cost-state":
                cost = max(cost, o.get("totalCostUSD") or 0)
            elif t == "system":
                st = o.get("subtype")
                if st == "compact_boundary":
                    out["compactions"] += 1
                elif st == "turn_duration":
                    out["turn_minutes"] += (o.get("durationMs") or 0) / 60000
            elif t == "assistant":
                seen = True
                m = o.get("message") or {}
                u = m.get("usage") or {}
                body = "".join(b.get("text", "") for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "text")
                if m.get("model") == "<synthetic>" and "No response requested" in body:
                    out["freezes"].append({"session": os.path.basename(path)[:8], "at": ts[:16], "context": last_ctx})
                    continue
                out["models"][m.get("model", "?")] += 1
                ctx = sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                if ctx:
                    last_ctx = ctx
                    out["ctx"].append(ctx)
                for g in re.findall(r"^## (?:Gate|Brána) (G\d+)", body, re.M):
                    out["gates"][g] += 1
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        names[b.get("id")] = b.get("name", "?")
                        out["tools"][b.get("name", "?")] += 1
            elif t == "user":
                c = (o.get("message") or {}).get("content")
                if isinstance(c, list):
                    results = [b for b in c if isinstance(b, dict) and b.get("type") == "tool_result"]
                    for b in results:
                        n = names.get(b.get("tool_use_id"), "?")
                        body = b.get("content")
                        body = body if isinstance(body, str) else text_of(body)
                        out["tool_chars"][n] += len(body)
                        if b.get("is_error"):
                            r = re.search(r'"reason":"([a-z_-]+)"', body)
                            key = r.group(1) if r else ("stale-artifact" if "latest version" in body else "other")
                            out["refusals"][f"{n.split('__')[-1]}:{key}"] += 1
                    if results:
                        continue
                tx = text_of(c)
                if "[Request interrupted" in tx:
                    out["interrupts"] += 1
                if o.get("isMeta") or not tx.strip() or tx.startswith(("<local-command", "<task-notification", "Caveat:")):
                    continue
                cm = re.search(r"<command-name>(.*?)</command-name>", tx)
                if cm:
                    out["commands"][cm.group(1)] += 1
                    continue
                if "continued from a previous conversation" in tx:
                    continue
                out["prompts"] += 1
                for k, pat in PATTERNS.items():
                    if re.search(pat, tx, re.I):
                        out["patterns"][k] += 1
                        if len(out["samples"][k]) < samples:
                            out["samples"][k].append(tx.replace("\n", " ")[:160])
        if seen:
            out["sessions"] += 1
            out["cost"] += cost
    total = sum(out["tool_chars"].values()) or 1
    docs = sum(v for k, v in out["tool_chars"].items() if "Claude_Docs" in k or k == "Artifact")
    fz = [f["context"] for f in out["freezes"] if f["context"]]
    return {
        "sessions": out["sessions"], "prompts": out["prompts"], "costUSD": round(out["cost"], 1),
        "agentHours": round(out["turn_minutes"] / 60, 1), "compactions": out["compactions"], "interrupts": out["interrupts"],
        "commands": dict(out["commands"].most_common()), "models": dict(out["models"].most_common(4)),
        "docAndCanvasShareOfToolOutput": round(docs / total, 3),
        "toolOutputShare": {k: round(v / total, 3) for k, v in out["tool_chars"].most_common(8)},
        "guideCalls": out["tools"].get("mcp__claude_ai_Claude_Docs__guide", 0),
        "refusals": dict(out["refusals"].most_common(15)), "gates": dict(out["gates"]),
        "streamFailures": {"count": len(out["freezes"]), "medianContext": statistics.median(fz) if fz else None,
                            "medianContextOverall": statistics.median(out["ctx"]) if out["ctx"] else None,
                            "list": out["freezes"]},
        "promptPatterns": dict(out["patterns"]), "promptSamples": dict(out["samples"]),
    }


def history(repo, since):
    # The body is searched for the trailer line itself: %(trailers) only sees the last paragraph, and an
    # attribution line after a blank line makes `Delivery: fix` invisible to it (28 fixes counted as 0).
    args = ["log", "--reverse", "--format=%x1e%at%x1f%s%x1f%B"]
    if since:
        args.append(f"--since={since}")
    kinds = collections.Counter()
    ev = collections.defaultdict(dict)
    last_pull = None  # a pull without change-ids (`chore: doc-pull`) counts for the next propose of any change
    for record in git(repo, *args).split("\x1e"):
        parts = record.strip("\n").split("\x1f", 2)
        if len(parts) < 2 or not parts[0].strip().isdigit():
            continue
        t, s = int(parts[0]), parts[1]
        body = parts[2] if len(parts) > 2 else ""
        if re.search(r"^Delivery:\s*fix\b", body, re.M):
            kinds["quick-fix (Delivery: fix)"] += 1
        elif m := re.match(r"chore: doc-(pull|push)\b(.*)", s):
            kinds[f"doc-{m.group(1)}"] += 1
            if m.group(1) == "pull":
                last_pull = t
            for cid in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)+", m.group(2)):
                ev[cid].setdefault(m.group(1), t)
        elif s.startswith("chore:"):
            kinds["chore"] += 1
        elif s.startswith("WIP "):
            kinds["wip-gate"] += 1
        elif m := re.match(r"([a-z0-9-]+): (propose|archive)$", s):
            kinds[m.group(2)] += 1
            if m.group(2) == "propose" and last_pull is not None:
                ev[m.group(1)].setdefault("pull", last_pull)
            ev[m.group(1)][m.group(2)] = t if m.group(2) == "archive" else ev[m.group(1)].get("propose", t)
        elif re.match(r"[a-z0-9]+(-[a-z0-9]+)+: ", s):
            kinds["change task"] += 1
        else:
            kinds["outside the pipeline"] += 1
    cyc = [(v["archive"] - v["propose"]) / 60 for v in ev.values() if "propose" in v and "archive" in v and v["archive"] >= v["propose"]]
    pre = [(v["propose"] - v["pull"]) / 60 for v in ev.values() if "propose" in v and "pull" in v and v["propose"] >= v["pull"]]
    archived = len(glob.glob(os.path.join(repo, "openspec", "changes", "archive", "*")))
    claude_md = os.path.join(repo, "CLAUDE.md")
    return {
        "commits": sum(kinds.values()), "kinds": dict(kinds.most_common()), "archivedChanges": archived,
        "archivedInRange": kinds.get("archive", 0),
        "minutesProposeToArchive": {"median": round(statistics.median(cyc)) if cyc else None, "n": len(cyc)},
        "minutesPullToPropose": {"median": round(statistics.median(pre)) if pre else None},
        "claudeMdBytes": os.path.getsize(claude_md) if os.path.exists(claude_md) else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("CLAUDE_PROJECT_DIR", "."))
    ap.add_argument("--since")
    ap.add_argument("--sessions")
    ap.add_argument("--samples", type=int, default=3)
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)
    src = a.sessions or session_dir(repo, os.path.expanduser("~/.claude/projects"))
    print(json.dumps({"repo": repo, "since": a.since, "generatedAt": datetime.now().isoformat(timespec="seconds"),
                      "git": history(repo, a.since), "sessions": sessions(src, a.since, a.samples)},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
