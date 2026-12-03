import json
import sys
import tempfile
import unittest
import datetime as dt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build  # noqa: E402
from count import count  # noqa: E402
from levels import level  # noqa: E402


def entry(handle="octocat", month="2026-12", **kw):
    e = {"handle": handle, "month": month, "input_tokens": 10, "output_tokens": 20,
         "cache_creation_input_tokens": 30, "cache_read_input_tokens": 40, "messages": 3}
    e.update(kw)
    e.setdefault("total_tokens", 100)
    return e


class Board(unittest.TestCase):
    def write(self, root, e, name=None):
        p = root / e["handle"] / f"{name or e['month']}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(e))
        return p

    def test_good_entry(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(Path(d), entry())
            _, errs = build.check_entry(p, dt.date(2027, 1, 2))
            self.assertEqual(errs, [])

    def test_bad_sum_handle_month(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = self.write(root, entry(total_tokens=999))
            _, errs = build.check_entry(p, dt.date(2027, 1, 2))
            self.assertTrue(any("sum" in e for e in errs))
            p = root / "someone" / "2026-12.json"
            p.parent.mkdir()
            p.write_text(json.dumps(entry()))
            _, errs = build.check_entry(p, dt.date(2027, 1, 2))
            self.assertTrue(any("handle" in e for e in errs))
            p = self.write(root, entry(month="2027-02"))
            _, errs = build.check_entry(p, dt.date(2027, 1, 2))
            self.assertTrue(any("future" in e for e in errs))
            p = self.write(root, entry(month="2026-11"))
            _, errs = build.check_entry(p, dt.date(2027, 1, 2))
            self.assertTrue(any("starts" in e for e in errs))
            p = self.write(root, entry(output_tokens="20"))
            _, errs = build.check_entry(p, dt.date(2027, 1, 2))
            self.assertTrue(errs)

    def test_ranking(self):
        es = [entry("a", "2026-12", input_tokens=0, output_tokens=0, cache_creation_input_tokens=0,
                    cache_read_input_tokens=5, total_tokens=5),
              entry("b", "2026-12"), entry("c", "2027-01", cache_read_input_tokens=1000, total_tokens=1060)]
        month, board, _ = build.boards(es)
        self.assertEqual(month, "2026-12")
        self.assertEqual([e["handle"] for e in board], ["b", "a"])
        self.assertIn("December 2026", build.page_html(es))

    def test_html_escapes_note(self):
        html = build.page_html([entry(note="<script>x</script>")])
        self.assertNotIn("<script>x", html)

    def test_levels(self):
        self.assertEqual(level(10_000_000_000), "Swarm Rider")
        self.assertEqual(level(9_999_999_999), "Squad Rider")
        self.assertEqual(level(100_000_000), "Rider")
        self.assertEqual(level(0), "Walker")


class PullRequest(unittest.TestCase):
    def test_own_folder_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root / "entries" / "octocat" / "2026-12.json"
            f.parent.mkdir(parents=True)
            f.write_text(json.dumps(entry()))
            day = dt.date(2027, 1, 2)
            self.assertEqual(build.check_pr("octocat", ["entries/octocat/2026-12.json"], root, day), [])
            self.assertEqual(build.check_pr("OctoCat", ["entries/octocat/2026-12.json"], root, day), [])
            self.assertTrue(build.check_pr("mallory", ["entries/octocat/2026-12.json"], root, day))
            self.assertTrue(build.check_pr("octocat", ["README.md"], root, day))
            self.assertTrue(build.check_pr("octocat", ["entries/octocat/x/2026-11.json"], root, day))
            self.assertTrue(build.check_pr("octocat", [], root, day))
            f.write_text(json.dumps(entry(total_tokens=5)))
            self.assertTrue(build.check_pr("octocat", ["entries/octocat/2026-12.json"], root, day))


class Count(unittest.TestCase):
    def test_dedup_and_months(self):
        rows = [
            {"timestamp": "2026-11-05T00:00:00Z", "requestId": "r1",
             "message": {"id": "m1", "model": "claude-x", "usage": {"input_tokens": 1, "output_tokens": 2}}},
            {"timestamp": "2026-11-05T00:00:01Z", "requestId": "r1",
             "message": {"id": "m1", "model": "claude-x", "usage": {"input_tokens": 1, "output_tokens": 2}}},
            {"timestamp": "2026-12-01T00:00:00Z", "requestId": "r2",
             "message": {"id": "m2", "model": "<synthetic>", "usage": {"cache_read_input_tokens": 7}}},
        ]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj" / "sess" / "subagents" / "a.jsonl"
            p.parent.mkdir(parents=True)
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json with \"usage\"\n")
            out = count(Path(d))
        self.assertEqual(out["2026-11"]["total_tokens"], 3)
        self.assertEqual(out["2026-11"]["messages"], 1)
        self.assertEqual(out["2026-11"]["models"], ["claude-x"])
        self.assertEqual(out["2026-12"]["total_tokens"], 7)
        self.assertEqual(out["2026-12"]["models"], [])


if __name__ == "__main__":
    unittest.main()
