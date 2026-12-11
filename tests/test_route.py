"""Tests for scripts/route.py. Run: python3 -I tests/test_route.py"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import route  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "notes-app-2026-11-04")


def notes_app():
    with open(os.path.join(FIX, "tracker.json"), encoding="utf-8") as f:
        mirror = json.load(f)
    return route.route(mirror, route.archived_ids(os.path.join(FIX, "repo")), parallel=2)


def ids(r, bucket):
    return [c["id"] for c in r["rows"][bucket]]


class NotesAppSnapshot(unittest.TestCase):
    """A real project's Tracker of 2026-11-04, anonymised as a notes app."""

    def setUp(self):
        self.r = notes_app()

    def test_nothing_truly_ready(self):
        self.assertEqual(ids(self.r, "ready"), [])
        self.assertEqual(self.r["wave"], [])

    def test_ready_by_graph_but_blocked_by_decisions(self):
        self.assertEqual(ids(self.r, "decision"), ["add-share-list", "add-ai-context"])
        self.assertEqual(self.r["decisions"]["add-ai-context"], ["IN-113"])
        self.assertEqual(self.r["decisions"]["add-share-list"], ["IN-109"])

    def test_in_progress(self):
        self.assertEqual(ids(self.r, "in_progress"), ["add-licensing"])

    def test_waiting_and_levels(self):
        self.assertEqual(len(ids(self.r, "deps")), 12)
        self.assertEqual({k: len(v) for k, v in self.r["levels"].items()}, {1: 2, 2: 2, 3: 3, 4: 3, 5: 3, 6: 1})
        self.assertEqual(len(self.r["path"]), 6)
        self.assertEqual(self.r["path"][-1], "add-large-note-mode")

    def test_design_ahead(self):
        boards = {c["id"]: c["_boards"] for c in self.r["rows"]["deps"] if c.get("_boards")}
        self.assertEqual(boards, {"add-comment-drafts": ["Share.Submit"], "add-large-note-mode": ["Share.Review.Large"]})

    def test_inbox_drift(self):
        rows = [row for row, _ in self.r["orphans"]]
        self.assertEqual(rows, ["IN-027", "IN-028", "IN-029", "IN-076"])

    def test_text_mentions_decide(self):
        out = route.text(self.r, "x", "t")
        self.assertIn("/decide", out)
        self.assertIn("Share.Submit", out)


def mirror(changes, inbox=(), boards=(), priorities=None):
    return {"changes": changes, "inbox": list(inbox), "boards": list(boards), "priorities": priorities or {}}


def ch(cid, deps=(), state="návrh", cap=None, r=(), boards=(), wave="1"):
    return {"id": cid, "dependsOn": list(deps), "state": state, "capability": cap or cid, "r": list(r),
            "boards": list(boards), "wave": wave}


class Waves(unittest.TestCase):
    def test_two_independent_changes_form_a_wave(self):
        m = mirror([ch("base", state="archivované"), ch("a", ["base"], r=["R-1"]), ch("b", ["base"], r=["R-2"])])
        r = route.route(m, set(), parallel=2)
        self.assertEqual(r["wave"], ["a", "b"])

    def test_forecast_line_sums_the_ready_changes(self):
        a, b = ch("a", r=["R-1"]), ch("b", r=["R-2"])
        a["forecast"] = "$3.00"
        b["forecast"] = "M · $2.50"
        out = route.text(route.route(mirror([a, b, ch("c", r=["R-3"])]), set(), parallel=2), "x", "t")
        self.assertIn("pripravené ≈ $5.50 (2 z 3 s odhadom)", out)      # a mirror without `lang` is Slovak
        self.assertNotIn("≈", route.text(route.route(mirror([ch("d")]), set(), parallel=2), "x", "t"))

    def test_shared_requirement_serialises(self):
        m = mirror([ch("a", r=["R-1"]), ch("b", r=["R-1"])])
        self.assertEqual(route.route(m, set(), parallel=2)["wave"], ["a"])

    def test_shared_board_or_capability_serialises(self):
        m = mirror([ch("a", cap="ui", boards=["X"]), ch("b", cap="core", boards=["X"]), ch("c", cap="ui")], boards=["X"])
        self.assertEqual(route.route(m, set(), parallel=3)["wave"], ["a"])

    def test_priority_orders_the_wave(self):
        m = mirror([ch("low", r=["R-2"]), ch("high", r=["R-1"])], priorities={"R-1": "P0", "R-2": "P2"})
        self.assertEqual(route.route(m, set(), parallel=1)["wave"], ["high"])

    def test_dependency_archived_only_in_repo(self):
        m = mirror([ch("a", ["gone"])])
        r = route.route(m, {"gone"}, parallel=1)
        self.assertEqual(ids(r, "ready"), ["a"])

    def test_unknown_dependency_is_reported(self):
        m = mirror([ch("a", ["nowhere"])])
        r = route.route(m, set(), parallel=1)
        self.assertEqual(ids(r, "missing"), ["a"])
        self.assertEqual(ids(r, "ready"), [])

    def test_missing_board_blocks_on_design(self):
        m = mirror([ch("a", boards=["New.Screen", "bez boardu"])], boards=["Old"])
        r = route.route(m, set(), parallel=1)
        self.assertEqual(ids(r, "design"), ["a"])

    def test_decided_row_does_not_block(self):
        inbox = [{"id": "IN-1", "type": "rozhodnutie", "state": "hotové", "changeIds": ["a"]}]
        self.assertEqual(ids(route.route(mirror([ch("a")], inbox), set(), 1), "ready"), ["a"])

    def test_paused_change_is_never_offered(self):
        # 2026-11-05: a `pozastavené` row was listed as ready and nearly started.
        m = mirror([ch("a", state="pozastavené", r=["R-1"]), ch("b", r=["R-2"])], priorities={"R-1": "P0"})
        r = route.route(m, set(), parallel=2)
        self.assertEqual(ids(r, "paused"), ["a"])
        self.assertEqual(r["wave"], ["b"])
        self.assertIn("Pozastavené:  a (pozastavené)", route.text(r, "x", "t"))

    def test_any_unknown_state_counts_as_paused(self):
        r = route.route(mirror([ch("a", state="odložené")]), set(), parallel=1)
        self.assertEqual(ids(r, "paused"), ["a"])
        self.assertEqual(ids(r, "ready"), [])

    def test_change_waiting_on_a_paused_one_waits(self):
        m = mirror([ch("a", state="pozastavené"), ch("b", ["a"])])
        self.assertEqual(ids(route.route(m, set(), parallel=1), "deps"), ["b"])

    def test_cycle_does_not_hang(self):
        m = mirror([ch("a", ["b"]), ch("b", ["a"])])
        r = route.route(m, set(), parallel=1)
        self.assertEqual(sorted(ids(r, "deps")), ["a", "b"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
