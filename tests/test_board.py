import json
import os
import sqlite3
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
        self.assertEqual(level(100_000_000_000), "Swarm Rider")
        self.assertEqual(level(99_999_999_999), "Squad Rider")
        self.assertEqual(level(10_000_000_000), "Squad Rider")
        self.assertEqual(level(9_999_999_999), "Tadpole Rider")

    def test_level_goes_by_pace(self):
        from levels import pace
        e = {"month": "2026-12", "total_tokens": 9_000_000_000, "updated": "2026-12-09"}
        self.assertEqual(pace(e), 31_000_000_000)           # 9B in 9 days -> 31 days
        self.assertEqual(level(pace(e)), "Squad Rider")
        self.assertEqual(pace({**e, "updated": "2027-01-02"}), 9_000_000_000)   # month over: real total
        self.assertEqual(pace({**e, "updated": ""}), 9_000_000_000)
        self.assertEqual(level(0), "Tadpole Rider")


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
    def setUp(self):
        self.env = {k: os.environ.pop(k) for k in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_DATA_HOME",
                                                   "XDG_CONFIG_HOME", "APPDATA", "COPILOT_HOME")
                    if k in os.environ}

    def tearDown(self):
        os.environ.update(self.env)

    def test_claude_code_dedup_and_months(self):
        rows = [
            {"timestamp": "2026-11-05T00:00:00Z", "requestId": "r1",
             "message": {"id": "m1", "model": "claude-x", "usage": {"input_tokens": 1, "output_tokens": 2}}},
            {"timestamp": "2026-11-05T00:00:01Z", "requestId": "r1",
             "message": {"id": "m1", "model": "claude-x", "usage": {"input_tokens": 1, "output_tokens": 2}}},
            {"timestamp": "2026-12-01T00:00:00Z", "requestId": "r2",
             "message": {"id": "m2", "model": "<synthetic>", "usage": {"cache_read_input_tokens": 7}}},
        ]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".claude" / "projects" / "proj" / "sess" / "subagents" / "a.jsonl"
            p.parent.mkdir(parents=True)
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json with \"usage\"\n")
            out = count(Path(d))
        self.assertEqual(out["2026-11"]["total_tokens"], 3)
        self.assertEqual(out["2026-11"]["messages"], 1)
        self.assertEqual(out["2026-11"]["models"], ["claude-x"])
        self.assertEqual(out["2026-11"]["sources"], {"claude-code": 3})
        self.assertEqual(out["2026-12"]["total_tokens"], 7)
        self.assertEqual(out["2026-12"]["models"], [])

    def test_codex_counts_growth_only(self):
        def tc(ts, inp, cached, outp):
            return {"timestamp": ts, "type": "event_msg", "payload": {"type": "token_count", "info": {
                "total_token_usage": {"input_tokens": inp, "cached_input_tokens": cached,
                                      "output_tokens": outp, "total_tokens": inp + outp}}}}
        rows = [{"type": "turn_context", "payload": {"model": "gpt-x"}},
                tc("2026-12-01T00:00:00Z", 100, 40, 10),
                tc("2026-12-01T00:00:01Z", 100, 40, 10),          # repeat: ignored
                {"type": "event_msg", "payload": {"type": "token_count", "info": None}},
                tc("2026-12-01T00:00:02Z", 300, 140, 30)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".codex" / "sessions" / "2026" / "12" / "01" / "rollout-1.jsonl"
            p.parent.mkdir(parents=True)
            p.write_text("\n".join(json.dumps(r) for r in rows))
            m = count(Path(d))["2026-12"]
        self.assertEqual(m["cache_read_input_tokens"], 140)
        self.assertEqual(m["input_tokens"], 160)
        self.assertEqual(m["output_tokens"], 30)
        self.assertEqual(m["sources"], {"codex": 330})
        self.assertEqual(m["models"], ["gpt-x"])

    def test_gemini_cli(self):
        chat = {"sessionId": "s", "messages": [
            {"id": "1", "type": "user", "timestamp": "2026-12-02T00:00:00Z"},
            {"id": "2", "type": "gemini", "timestamp": "2026-12-02T00:00:01Z", "model": "gemini-x",
             "tokens": {"input": 100, "output": 5, "cached": 60, "thoughts": 7, "tool": 0, "total": 112}}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".gemini" / "tmp" / "abc" / "chats" / "session-1.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps(chat))
            m = count(Path(d))["2026-12"]
        self.assertEqual((m["input_tokens"], m["output_tokens"], m["cache_read_input_tokens"]), (40, 12, 60))
        self.assertEqual(m["sources"], {"gemini-cli": 112})

    def test_agy_counts_each_step_once(self):
        step = {"step_index": 1, "created_at": "2026-12-02T00:00:00Z", "model": "gemini-x",
                "input_tokens": 100, "cache_read_tokens": 600, "output_tokens": 5}
        rows = [{"step_index": 0, "created_at": "2026-12-02T00:00:00Z", "type": "USER_INPUT"},
                step, {**step, "step_index": 2, "created_at": "2026-12-02T00:00:01Z"}]
        with tempfile.TemporaryDirectory() as d:
            logs = Path(d) / ".gemini" / "antigravity-cli" / "brain" / "conv" / ".system_generated" / "logs"
            for name in ("transcript.jsonl", "transcript_full.jsonl", "chunks/transcript/00000000.jsonl"):
                p = logs / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("\n".join(json.dumps(r) for r in rows))
            m = count(Path(d))["2026-12"]
        self.assertEqual((m["input_tokens"], m["output_tokens"], m["cache_read_input_tokens"]), (200, 10, 1200))
        self.assertEqual(m["messages"], 2)
        self.assertEqual(m["sources"], {"agy": 1410})

    def test_opencode_db_and_files(self):
        ms = int(dt.datetime(2026, 12, 3, tzinfo=dt.timezone.utc).timestamp() * 1000)
        msg = {"role": "assistant", "modelID": "oc-x", "time": {"created": ms},
               "tokens": {"input": 10, "output": 3, "reasoning": 2, "cache": {"read": 50, "write": 5}}}
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / ".local" / "share" / "opencode"
            (base / "storage" / "message" / "ses").mkdir(parents=True)
            con = sqlite3.connect(base / "opencode.db")
            con.execute("create table message (id text, session_id text, time_created int, time_updated int, data text)")
            con.execute("insert into message values ('a','s',?,?,?)", (ms, ms, json.dumps(msg)))
            con.execute("insert into message values ('u','s',?,?,?)", (ms, ms, json.dumps({"role": "user"})))
            con.commit()
            con.close()
            (base / "storage" / "message" / "ses" / "a.json").write_text(json.dumps({**msg, "id": "a"}))  # same: skip
            (base / "storage" / "message" / "ses" / "b.json").write_text(json.dumps({**msg, "id": "b"}))
            m = count(Path(d))["2026-12"]
        self.assertEqual(m["total_tokens"], 140)
        self.assertEqual(m["output_tokens"], 10)
        self.assertEqual(m["sources"], {"opencode": 140})

    def test_claude_cowork_dedup_audit_and_separate_from_claude_code(self):
        # Cowork writes both audit.jsonl (no requestId, _audit_timestamp, early output_tokens)
        # and .claude/projects/.../*.jsonl (with requestId, timestamp, final output_tokens).
        audit_rows = [
            {"_audit_timestamp": "2026-12-04T10:00:00Z", "message": {
                "id": "m_shared", "model": "claude-opus-4-6",
                "usage": {"input_tokens": 5, "output_tokens": 8,
                          "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000}}},
            {"_audit_timestamp": "2026-12-04T10:05:00Z", "message": {
                "id": "m_audit_only", "model": "claude-opus-4-6",
                "usage": {"input_tokens": 2, "output_tokens": 10, "cache_read_input_tokens": 50}}},
        ]
        proj_rows = [
            {"timestamp": "2026-12-04T10:00:01Z", "requestId": "req_1", "message": {
                "id": "m_shared", "model": "claude-opus-4-6",
                "usage": {"input_tokens": 5, "output_tokens": 8,
                          "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000}}},
            {"timestamp": "2026-12-04T10:00:03Z", "requestId": "req_1", "message": {
                "id": "m_shared", "model": "claude-opus-4-6",
                "usage": {"input_tokens": 5, "output_tokens": 40,
                          "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000}}},
        ]
        cc_row = {"timestamp": "2026-12-04T11:00:00Z", "requestId": "req_cc", "message": {
            "id": "m_cc", "model": "claude-opus-4-6", "usage": {"input_tokens": 20, "output_tokens": 30}}}
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            sess = home / "Library" / "Application Support" / "Claude" / "local-agent-mode-sessions" / "o" / "w" / "local_1"
            (sess / ".claude" / "projects" / "p").mkdir(parents=True)
            (sess / "audit.jsonl").write_text("\n".join(json.dumps(r) for r in audit_rows))
            (sess / ".claude" / "projects" / "p" / "s.jsonl").write_text("\n".join(json.dumps(r) for r in proj_rows))
            cc = home / ".claude" / "projects" / "proj" / "c.jsonl"
            cc.parent.mkdir(parents=True)
            cc.write_text(json.dumps(cc_row))
            m = count(home)["2026-12"]
        # m_shared counted once with final output=40 (1145), m_audit_only (62) -> cowork=1207; cc=50.
        self.assertEqual(m["sources"], {"claude-code": 50, "claude-cowork": 1207})
        self.assertEqual(m["output_tokens"], 80)
        self.assertEqual(m["cache_creation_input_tokens"], 100)
        self.assertEqual(m["cache_read_input_tokens"], 1050)
        self.assertEqual(m["messages"], 3)

    def test_cursor_vscdb_readonly_timestamps_and_cross_platform(self):
        ms_nov = int(dt.datetime(2026, 11, 15, tzinfo=dt.timezone.utc).timestamp() * 1000)
        ms_dec = int(dt.datetime(2026, 12, 2, tzinfo=dt.timezone.utc).timestamp() * 1000)
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            # macOS path (read-only file)
            mac_db = home / "Library" / "Application Support" / "Cursor" / "User" / "globalStorage" / "state.vscdb"
            mac_db.parent.mkdir(parents=True)
            con = sqlite3.connect(mac_db)
            con.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value TEXT)")
            con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (
                "composerData:c1", json.dumps({"createdAt": ms_nov, "modelConfig": {"modelName": "claude-4-sonnet"}})))
            # Bubble 1: createdAt ISO + bubble modelInfo
            con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (
                "bubbleId:c1:b1", json.dumps({
                    "createdAt": "2026-12-01T12:00:00.000Z",
                    "modelInfo": {"modelName": "gpt-5"},
                    "tokenCount": {"inputTokens": 100, "outputTokens": 25}})))
            # Bubble 2: timingInfo.clientRpcSendTime (clientStartTime is low performance.now(), must be ignored)
            con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (
                "bubbleId:c1:b2", json.dumps({
                    "timingInfo": {"clientStartTime": 255811.2, "clientRpcSendTime": ms_dec},
                    "tokenCount": {"inputTokens": 200, "outputTokens": 50}})))
            # Bubble 3: falls back to composerData.createdAt (Nov) and composerData.modelConfig
            con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (
                "bubbleId:c1:b3", json.dumps({"tokenCount": {"inputTokens": 300, "outputTokens": 10}})))
            # Bubble 4: zero tokens -> skipped
            con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (
                "bubbleId:c1:b4", json.dumps({"createdAt": "2026-12-01T12:00:00Z",
                                              "tokenCount": {"inputTokens": 0, "outputTokens": 0}})))
            con.commit()
            con.close()
            mac_db.chmod(0o444)

            # Linux path too
            lin_db = home / ".config" / "Cursor" / "User" / "globalStorage" / "state.vscdb"
            lin_db.parent.mkdir(parents=True)
            con2 = sqlite3.connect(lin_db)
            con2.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value TEXT)")
            con2.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", (
                "bubbleId:c2:b1", json.dumps({"createdAt": "2026-12-05T00:00:00Z",
                                              "tokenCount": {"inputTokens": 40, "outputTokens": 5}})))
            con2.commit()
            con2.close()
            try:
                out = count(home)
            finally:
                mac_db.chmod(0o644)
        self.assertEqual(out["2026-11"]["sources"], {"cursor": 310})
        self.assertEqual(out["2026-11"]["models"], ["claude-4-sonnet"])
        self.assertEqual(out["2026-12"]["input_tokens"], 340)
        self.assertEqual(out["2026-12"]["output_tokens"], 80)
        self.assertEqual(out["2026-12"]["sources"], {"cursor": 420})
        self.assertEqual(out["2026-12"]["messages"], 3)
        self.assertEqual(out["2026-12"]["models"], ["claude-4-sonnet", "gpt-5"])

    def test_amp_threads(self):
        ms = int(dt.datetime(2026, 12, 3, tzinfo=dt.timezone.utc).timestamp() * 1000)
        # Thread 1 has both usageLedger and messages[].usage for the same turn -> must not double count.
        t1 = {
            "id": "T-1", "created": ms,
            "usageLedger": {"events": [
                {"timestamp": "2026-12-03T10:00:00Z", "model": "claude-sonnet-4-5", "toMessageId": 2,
                 "tokens": {"input": 100, "output": 20, "cacheCreationInputTokens": 30, "cacheReadInputTokens": 400}}
            ]},
            "messages": [
                {"role": "assistant", "messageId": 2,
                 "usage": {"model": "claude-sonnet-4-5", "inputTokens": 100, "outputTokens": 20,
                           "cacheCreationInputTokens": 30, "cacheReadInputTokens": 400}},
            ],
        }
        # Thread 2 has only messages[].usage and falls back to thread.created for timestamp.
        t2 = {
            "id": "T-2", "created": ms,
            "messages": [
                {"role": "user", "messageId": 1},
                {"role": "assistant", "messageId": 2,
                 "usage": {"model": "gpt-5", "inputTokens": 50, "outputTokens": 10,
                           "cacheCreationInputTokens": 0, "cacheReadInputTokens": 90}},
            ],
        }
        with tempfile.TemporaryDirectory() as d:
            threads = Path(d) / ".local" / "share" / "amp" / "threads"
            threads.mkdir(parents=True)
            (threads / "T-1.json").write_text(json.dumps(t1))
            (threads / "T-2.json").write_text(json.dumps(t2))
            m = count(Path(d))["2026-12"]
        self.assertEqual((m["input_tokens"], m["output_tokens"],
                          m["cache_creation_input_tokens"], m["cache_read_input_tokens"]), (150, 30, 30, 490))
        self.assertEqual(m["sources"], {"amp": 700})
        self.assertEqual(m["models"], ["claude-sonnet-4-5", "gpt-5"])

    def test_factory_droid_sessions(self):
        s1 = {
            "model": "claude-opus-4-5",
            "providerLockTimestamp": "2026-11-28T00:00:00Z",
            "tokenUsage": {"inputTokens": 100, "outputTokens": 40, "cacheCreationTokens": 50,
                           "cacheReadTokens": 500, "thinkingTokens": 15},
        }
        s2 = {
            "model": "auto",
            "effectiveFactoryRouterModel": {"modelId": "gpt-5"},
            "providerLockTimestamp": "2026-12-04T09:00:00Z",
            "tokenUsage": {"inputTokens": 20, "outputTokens": 10, "cacheCreationTokens": 0,
                           "cacheReadTokens": 0, "thinkingTokens": 0},
        }
        with tempfile.TemporaryDirectory() as d:
            sess = Path(d) / ".factory" / "sessions" / "proj"
            sess.mkdir(parents=True)
            (sess / "a.settings.json").write_text(json.dumps(s1))
            # Sibling transcript gives the real turn timestamp (Dec) rather than older providerLockTimestamp (Nov).
            (sess / "a.jsonl").write_text(json.dumps({
                "type": "message", "timestamp": "2026-12-02T12:00:00Z", "message": {"role": "assistant"}}))
            (sess / "b.settings.json").write_text(json.dumps(s2))
            m = count(Path(d))["2026-12"]
        self.assertEqual((m["input_tokens"], m["output_tokens"],
                          m["cache_creation_input_tokens"], m["cache_read_input_tokens"]), (120, 65, 50, 500))
        self.assertEqual(m["sources"], {"droid": 735})
        self.assertEqual(m["models"], ["claude-opus-4-5", "gpt-5"])

    def test_cline_roo_kilo_vscode_tasks(self):
        ms_dec = int(dt.datetime(2026, 12, 4, tzinfo=dt.timezone.utc).timestamp() * 1000)
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            # Cline (macOS VS Code): tokensIn is disjoint from cacheReads/cacheWrites
            cline_task = (home / "Library" / "Application Support" / "Code" / "User" / "globalStorage"
                          / "saoudrizwan.claude-dev" / "tasks" / "t1")
            cline_task.mkdir(parents=True)
            (cline_task / "ui_messages.json").write_text(json.dumps([
                {"type": "say", "say": "text", "ts": ms_dec, "text": json.dumps({"tokensIn": 999})},
                {"type": "say", "say": "api_req_started", "ts": ms_dec,
                 "modelInfo": {"modelId": "claude-sonnet-4"},
                 "text": json.dumps({"tokensIn": 100, "tokensOut": 20, "cacheReads": 300, "cacheWrites": 40})},
            ]))
            # Roo Code (Linux VS Code): tokensIn (440) is gross of cacheReads (300) + cacheWrites (40) -> net input 100
            roo_task = (home / ".config" / "Code" / "User" / "globalStorage"
                        / "rooveterinaryinc.roo-cline" / "tasks" / "t2")
            roo_task.mkdir(parents=True)
            (roo_task / "ui_messages.json").write_text(json.dumps([
                {"type": "say", "say": "api_req_started", "ts": "2026-12-04T10:00:00Z",
                 "text": json.dumps({"tokensIn": 440, "tokensOut": 25, "cacheReads": 300, "cacheWrites": 40})},
            ]))
            (roo_task / "api_conversation_history.json").write_text(
                "<environment_details>\n<model>gpt-5-codex</model>\n</environment_details>")
            # Kilo Code (Windows VS Code): tokensIn (50) is gross of cacheReads (30) -> net input 20
            kilo_task = (home / "AppData" / "Roaming" / "Code" / "User" / "globalStorage"
                         / "kilocode.kilo-code" / "tasks" / "t3")
            kilo_task.mkdir(parents=True)
            (kilo_task / "ui_messages.json").write_text(json.dumps([
                {"type": "say", "say": "api_req_started", "ts": ms_dec,
                 "text": json.dumps({"tokensIn": 50, "tokensOut": 10, "cacheReads": 30, "cacheWrites": 0})},
            ]))
            m = count(home)["2026-12"]
        self.assertEqual(m["sources"], {"cline": 460, "kilo-code": 60, "roo-code": 465})
        self.assertEqual(m["input_tokens"], 220)
        self.assertEqual(m["output_tokens"], 55)
        self.assertEqual(m["cache_creation_input_tokens"], 80)
        self.assertEqual(m["cache_read_input_tokens"], 630)
        self.assertEqual(m["models"], ["claude-sonnet-4", "gpt-5-codex"])

    def test_copilot_cli_session_store_and_events(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            cop = home / ".copilot"
            cop.mkdir(parents=True)
            db = cop / "session-store.db"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE sessions (id TEXT PRIMARY KEY, created_at TEXT)")
            con.execute("""CREATE TABLE assistant_usage_events (
                id INTEGER PRIMARY KEY, session_id TEXT, model TEXT, copilot_usage_model TEXT,
                input_tokens INT, output_tokens INT, cache_read_tokens INT, cache_write_tokens INT,
                reasoning_tokens INT, created_at TEXT)""")
            con.execute("INSERT INTO sessions VALUES ('s1', '2026-12-01T00:00:00Z')")
            # input_tokens (1000) includes cache_read (600) + cache_write (100) -> net input 300; out 50 + reasoning 20 = 70
            con.execute("""INSERT INTO assistant_usage_events VALUES
                (1, 's1', 'auto', 'claude-sonnet-4.5', 1000, 50, 600, 100, 20, '2026-12-01T10:00:00Z')""")
            con.commit()
            con.close()
            # Overlapping s1 in session-state must NOT double count
            s1_dir = cop / "session-state" / "s1"
            s1_dir.mkdir(parents=True)
            (s1_dir / "events.jsonl").write_text(json.dumps({
                "type": "session.usage_record", "id": "e1", "timestamp": "2026-12-01T10:00:00Z",
                "data": {"usage": {"model": "claude-sonnet-4.5", "inputTokens": 1000, "outputTokens": 50}}}))
            # s2: per-request usage_record
            s2_dir = cop / "session-state" / "s2"
            s2_dir.mkdir(parents=True)
            (s2_dir / "events.jsonl").write_text("\n".join(json.dumps(x) for x in [
                {"type": "session.start", "data": {"sessionId": "s2"}, "timestamp": "2026-12-02T00:00:00Z"},
                {"type": "session.usage_record", "id": "u1", "timestamp": "2026-12-02T00:01:00Z",
                 "data": {"usage": {"model": "gpt-5", "inputTokens": 200, "outputTokens": 30,
                                    "cacheReadTokens": 150, "cacheWriteTokens": 0, "reasoningTokens": 10}}},
            ]))
            # s3: legacy session.shutdown only
            s3_dir = cop / "session-state" / "s3"
            s3_dir.mkdir(parents=True)
            (s3_dir / "events.jsonl").write_text(json.dumps({
                "type": "session.shutdown", "id": "sh1", "timestamp": "2026-12-03T00:00:00Z",
                "data": {"modelMetrics": {"gpt-5-mini": {"usage": {
                    "inputTokens": 100, "outputTokens": 15, "cacheReadTokens": 40,
                    "cacheWriteTokens": 0, "reasoningTokens": 5}}}}}))
            m = count(home)["2026-12"]
        # s1: 300+70+100+600=1070; s2: 50+40+0+150=240; s3: 60+20+0+40=120 -> 1430
        self.assertEqual((m["input_tokens"], m["output_tokens"],
                          m["cache_creation_input_tokens"], m["cache_read_input_tokens"]), (410, 130, 100, 790))
        self.assertEqual(m["sources"], {"copilot-cli": 1430})
        self.assertEqual(m["models"], ["claude-sonnet-4.5", "gpt-5", "gpt-5-mini"])

    def test_qwen_code_jsonl(self):
        rows = [
            {"type": "user", "timestamp": "2026-12-05T00:00:00Z"},
            # OpenAI-compatible: totalTokenCount == prompt + candidates -> thoughts already inside candidates
            {"type": "assistant", "model": "qwen3-coder", "timestamp": "2026-12-05T00:01:00Z",
             "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 300,
                               "thoughtsTokenCount": 120, "cachedContentTokenCount": 800, "totalTokenCount": 1300}},
            # Gemini-style: totalTokenCount > prompt + candidates -> thoughts are extra
            {"type": "assistant", "model": "gemini-2.5-pro", "timestamp": "2026-12-05T00:02:00Z",
             "usageMetadata": {"promptTokenCount": 500, "candidatesTokenCount": 100,
                               "thoughtsTokenCount": 40, "cachedContentTokenCount": 200, "totalTokenCount": 640}},
        ]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".qwen" / "projects" / "myproj" / "chats" / "s1.jsonl"
            p.parent.mkdir(parents=True)
            p.write_text("\n".join(json.dumps(r) for r in rows))
            m = count(Path(d))["2026-12"]
        # row1: in=200, out=300, cr=800 (1300); row2: in=300, out=140, cr=200 (640) -> 1940
        self.assertEqual((m["input_tokens"], m["output_tokens"], m["cache_read_input_tokens"]), (500, 440, 1000))
        self.assertEqual(m["sources"], {"qwen-code": 1940})
        self.assertEqual(m["models"], ["gemini-2.5-pro", "qwen3-coder"])

    def test_page_lists_new_tools_untested_note_and_excluded_apps(self):
        html = build.page_html([])
        md = build.page_md([])
        readme = (Path(__file__).resolve().parent.parent / "README.md").read_text()
        for text in (html, md, readme):
            for term in ("Claude Cowork", "Cursor", "Amp", "Factory Droid", "Cline",
                         "Roo Code", "Kilo Code", "Copilot CLI", "Qwen Code",
                         "ChatGPT", "claude.ai"):
                self.assertIn(term, text, f"missing {term!r}")
            self.assertIn("untested on real logs", text.lower())


if __name__ == "__main__":
    unittest.main()
