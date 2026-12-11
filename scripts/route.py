#!/usr/bin/env python3
"""Router for groovio-delivery: what can ship now, what waits on what.

Reads the mirror `<git common dir>/groovio/tracker.json` (doc-sync, Mirror) and the repo's
`openspec/changes/archive/` (the proof that a change is archived). Writes
nothing. Standard library only.

usage: route.py [--repo DIR] [--mirror FILE] [--parallel N] [--json] [--change ID]
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groovio_lib as lib  # noqa: E402

DONE = {"archived", "rejected"}
# Only a proposed change may be started. Any other state that is not done, in progress
# or at a gate (paused, deferred, …) is "paused": the user parked it, the router never
# offers it.
STARTABLE = {"proposed"}
PRIO = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def mirror_lang(mirror):
    """Schema 2 says its language; a schema 1 mirror was written before 1.0, always from a Slovak doc."""
    return mirror.get("lang") or (lib.LEGACY_LANG if mirror.get("schema", 1) < 2 else None)


def normalise(mirror, v):
    """Schema 1 mirrors (before 1.0) hold the doc's labels; schema 2 holds keys. Same shape out."""
    if mirror.get("schema", 1) >= 2:
        return mirror
    changes = []
    for c in mirror.get("changes", []):
        label = c.get("state", "")
        changes.append(dict(c, state=v.key("tracker_state", label) or ("proposed" if not label else "other"),
                            stateLabel=label))
    inbox = [dict(row, type=v.key("inbox_kind", row.get("type", "")) or row.get("type", ""),
                  state=v.key("inbox_state", row.get("state", "")) or row.get("state", ""))
             for row in mirror.get("inbox", [])]
    return dict(mirror, changes=changes, inbox=inbox)


def archived_ids(repo):
    root = os.path.join(repo, "openspec", "changes", "archive")
    out = set()
    if os.path.isdir(root):
        for name in os.listdir(root):
            m = re.match(r"\d{4}-\d{2}-\d{2}-(.+)$", name)
            out.add(m.group(1) if m else name)
    return out


def mirror_path(repo):
    """The mirror lives in the git common dir: never tracked, shared by every worktree."""
    try:
        common = subprocess.run(["git", "-C", repo, "rev-parse", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit(f"route: {repo} is not a git repository")
    return os.path.join(os.path.abspath(os.path.join(repo, common)), "groovio", "tracker.json")


def load(args):
    path = args.mirror or mirror_path(args.repo)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), path
    except FileNotFoundError:
        sys.exit(f"route: {path} is missing — run /doc-pull (or /route builds it from the doc)")


def wave_key(w):
    try:
        return float(w)
    except (TypeError, ValueError):
        return 1e9


def route(mirror, archived, parallel, v=None):
    v = v or lib.vocab(lang=mirror_lang(mirror))
    mirror = normalise(mirror, v)
    no_board = {"", "–", "-"} | set(v.forms("terms", "no_board"))
    changes = mirror.get("changes", [])
    by_id = {c["id"]: c for c in changes}
    prios = mirror.get("priorities", {})
    boards = set(mirror.get("boards", []))
    inbox = mirror.get("inbox", [])
    done = set(archived) | {c["id"] for c in changes if c.get("state") in DONE}

    def prio(c):
        ps = [PRIO.get(prios.get(r, "P1"), 1) for r in c.get("r", [])]
        return min(ps) if ps else 1

    decisions = {}
    for row in inbox:
        if row.get("type") == "decision" and row.get("state") == "new":
            for cid in row.get("changeIds", []):
                decisions.setdefault(cid, []).append(row["id"])

    open_changes = [c for c in changes if c["id"] not in done]
    order = {c["id"]: i for i, c in enumerate(changes)}

    level = {}

    def lvl(cid, seen=()):
        if cid in level:
            return level[cid]
        if cid in seen:  # cycle: report as its own level, do not recurse forever
            return 1
        c = by_id.get(cid)
        deps = [d for d in (c or {}).get("dependsOn", []) if d not in done]
        level[cid] = 1 + max([lvl(d, seen + (cid,)) for d in deps if d in by_id] or [0])
        return level[cid]

    for c in open_changes:
        lvl(c["id"])

    rows = {"ready": [], "brief": [], "decision": [], "design": [], "deps": [], "in_progress": [], "gate": [],
            "paused": [], "missing": []}
    for c in open_changes:
        cid, state = c["id"], c.get("state", "")
        if state == "in_progress":
            rows["in_progress"].append(c)
            continue
        if state == "at_gate":
            rows["gate"].append(c)
            continue
        if state not in STARTABLE:
            rows["paused"].append(c)
            continue
        unknown = [d for d in c.get("dependsOn", []) if d not in done and d not in by_id]
        waiting = [d for d in c.get("dependsOn", []) if d not in done and d in by_id]
        if unknown:
            c = dict(c, _unknown=unknown)
            rows["missing"].append(c)
        missing_boards = [b for b in c.get("boards", []) if b not in no_board and b not in boards]
        if waiting or unknown:
            rows["deps"].append(dict(c, _waiting=waiting + unknown, _boards=missing_boards))
            continue
        if c.get("brief") is False:
            # No brief in Delivery › Zadania: the building agent would write its own task and stop at a
            # scope gate with nothing built. Mirrors built before 0.8.0 have no `brief` key: unknown, not missing.
            rows["brief"].append(dict(c, _boards=missing_boards))
        elif cid in decisions:
            rows["decision"].append(dict(c, _rows=decisions[cid], _boards=missing_boards))
        elif missing_boards:
            rows["design"].append(dict(c, _boards=missing_boards))
        else:
            rows["ready"].append(c)

    key = lambda c: (prio(c), wave_key(c.get("wave")), order[c["id"]])
    for k in rows:
        rows[k].sort(key=key)

    # A wave: ready changes that share no capability, R or board, up to `parallel`.
    wave, used = [], {"cap": set(), "r": set(), "b": set()}
    for c in rows["ready"]:
        cap = {x.strip() for x in c.get("capability", "").split(",") if x.strip()}
        rs, bs = set(c.get("r", [])), set(c.get("boards", [])) - no_board
        if len(wave) < parallel and not (cap & used["cap"] or rs & used["r"] or bs & used["b"]):
            wave.append(c["id"])
            used["cap"] |= cap
            used["r"] |= rs
            used["b"] |= bs

    # Critical path over open changes.
    longest = {}

    def chain(cid, seen=()):
        if cid in longest:
            return longest[cid]
        if cid in seen:
            return [cid]
        nxt = [d for d in by_id.get(cid, {}).get("dependsOn", []) if d not in done and d in by_id]
        best = max((chain(d, seen + (cid,)) for d in nxt), key=len, default=[])
        longest[cid] = best + [cid]
        return longest[cid]

    path = max((chain(c["id"]) for c in open_changes), key=len, default=[])

    tracker_ids = set(by_id)
    orphans = []
    for row in inbox:
        if row.get("type") == "change" and row.get("state") in ("new", "taken"):
            for cid in row.get("changeIds", []):
                if cid not in tracker_ids and cid not in done:
                    orphans.append((row["id"], cid))
                elif cid in done:
                    orphans.append((row["id"], v.ui("route.drift_archived", id=cid)))

    levels = {}
    for c in open_changes:
        if c.get("state", "") not in STARTABLE:
            continue
        levels.setdefault(level[c["id"]], []).append(c["id"])

    verify = [(row["id"], row.get("changeIds", [])) for row in inbox
              if row.get("type") == "verify" and row.get("state") not in ("done", "rejected")]

    return {"rows": rows, "wave": wave, "path": path, "orphans": orphans, "levels": levels, "verify": verify,
            "decisions": decisions, "prio": {c["id"]: "P%d" % prio(c) for c in changes}, "vocab": v}


def text(r, mirror_path, written_at):
    rows, p, v = r["rows"], r["prio"], r["vocab"]
    ui = v.ui
    label = lambda c: c.get("stateLabel") or v.value("tracker_state", c.get("state", ""))
    out = [ui("route.title", at=written_at or "?")]
    ready = rows["ready"]
    out.append(ui("route.ready", n=len(ready),
                  items=" · ".join(f"{c['id']} ({p[c['id']]})" for c in ready) or ui("route.nothing")))
    if len(r["wave"]) > 1:
        out.append(ui("route.parallel", items=" ∥ ".join(r["wave"])))
    # the Tracker's Forecast column (1.1), when the ready changes have one: their sum at API price
    priced = [float(m.group(1)) for c in ready for m in [re.search(r"\$\s*([\d.]+)", c.get("forecast") or "")] if m]
    if priced:
        out.append(ui("route.forecast", usd=f"${sum(priced):.2f}", n=len(priced), total=len(ready)))
    where = f"{v.tab('delivery')} › {v.tab('briefs')}"
    for c in rows["brief"]:
        out.append(ui("route.no_brief", id=c["id"], where=where))
    for c in rows["decision"]:
        extra = ui("route.decision_board", boards=", ".join(c["_boards"])) if c["_boards"] else ""
        out.append(ui("route.decision", id=c["id"], rows=", ".join(c["_rows"]), extra=extra))
    for c in rows["design"]:
        out.append(ui("route.design", id=c["id"], boards=", ".join(c["_boards"])))
    for c in rows["in_progress"]:
        out.append(ui("route.in_progress", id=c["id"]))
    for c in rows["gate"]:
        out.append(ui("route.gate", id=c["id"], state=label(c)))
    for c in rows["paused"]:
        out.append(ui("route.paused", id=c["id"], state=label(c)))
    deps = rows["deps"]
    ahead = [c for c in deps if c.get("_boards")]
    if ahead:
        out.append(ui("route.design_ahead", items="; ".join(f"{c['id']} → {', '.join(c['_boards'])}" for c in ahead)))
    if deps:
        out.append(ui("route.deps", n=len(deps), steps=len(r["path"]), path=" → ".join(r["path"])))
    if r["levels"]:
        out.append(ui("route.levels", items="; ".join(f"{k}: {len(x)}" for k, x in sorted(r["levels"].items()))))
    for c in rows["missing"]:
        out.append(ui("route.graph_error", id=c["id"], deps=", ".join(c["_unknown"])))
    if r["verify"]:
        out.append(ui("route.verify", items="; ".join(f"{i} → {', '.join(c) or '–'}" for i, c in r["verify"])))
    for row_id, cid in r["orphans"]:
        out.append(ui("route.drift", row=row_id, id=cid))
    if ready:
        out.append(ui("route.next_ship", id=ready[0]["id"])
                   + (ui("route.next_wave", n=len(r["wave"])) if len(r["wave"]) > 1 else ""))
    elif rows["decision"]:
        out.append(ui("route.next_decide", items=", ".join(c["id"] for c in rows["decision"])))
    elif rows["design"]:
        out.append(ui("route.next_design"))
    elif rows["brief"]:
        out.append(ui("route.next_briefs", items=", ".join(c["id"] for c in rows["brief"])))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("CLAUDE_PROJECT_DIR", "."))
    ap.add_argument("--mirror")
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--change")
    args = ap.parse_args()
    mirror, path = load(args)
    v = lib.vocab(args.repo, lang=mirror_lang(mirror))
    r = route(mirror, archived_ids(args.repo), max(1, args.parallel), v)
    if args.change:
        for k, lst in r["rows"].items():
            for c in lst:
                if c["id"] == args.change:
                    print(json.dumps({"bucket": k, **{x: y for x, y in c.items()}}, ensure_ascii=False))
                    return
        print(json.dumps({"bucket": "archived-or-unknown", "id": args.change}, ensure_ascii=False))
        return
    if args.json:
        slim = {k: [c["id"] for c in v] for k, v in r["rows"].items()}
        ahead = {c["id"]: c["_boards"] for k in ("deps", "design", "decision", "brief") for c in r["rows"][k]
                 if c.get("_boards")}
        print(json.dumps({"buckets": slim, "wave": r["wave"], "criticalPath": r["path"], "designAhead": ahead,
                          "levels": r["levels"], "orphans": r["orphans"], "decisions": r["decisions"],
                          "verify": r["verify"]},
                         ensure_ascii=False, indent=1))
    else:
        print(text(r, path, mirror.get("writtenAt")))


if __name__ == "__main__":
    main()
