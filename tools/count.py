#!/usr/bin/env python3
"""Count your AI coding-agent tokens per month from the logs on this machine.

Reads, when present (nothing leaves your machine):
  claude-code    ~/.claude/projects/**/*.jsonl          ($CLAUDE_CONFIG_DIR)
  claude-cowork  Claude app local-agent-mode-sessions/**/*.jsonl
  codex          ~/.codex/sessions/**/*.jsonl           ($CODEX_HOME)
  cursor         Cursor User/globalStorage/state.vscdb (read-only)
  gemini-cli     ~/.gemini/tmp/*/chats/*.json
  agy            ~/.gemini/antigravity{-cli,}/brain/*/.system_generated/logs/**/*.jsonl
  opencode       ~/.local/share/opencode/opencode.db and storage/message/**/*.json
  amp            ~/.local/share/amp/threads/*.json
  droid          ~/.factory/sessions/**/*.settings.json
  cline          VS Code globalStorage saoudrizwan.claude-dev/tasks/*/ui_messages.json
  roo-code       VS Code globalStorage rooveterinaryinc.roo-cline/tasks/*/ui_messages.json
  kilo-code      VS Code globalStorage kilocode.kilo-code/tasks/*/ui_messages.json
  copilot-cli    ~/.copilot/session-store.db and session-state/*/events.jsonl
  qwen-code      ~/.qwen/projects/*/chats/*.jsonl

Every tool's numbers are mapped to the same four fields: fresh input,
output (reasoning included), cache writes and cache reads.

    python3 tools/count.py            # table of every month
    python3 tools/count.py --json     # same, as JSON
"""
import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

FIELDS = ("input_tokens", "output_tokens",
          "cache_creation_input_tokens", "cache_read_input_tokens")
ROO_GROSS_FROM_MS = 1_762_041_600_000  # 2025-11-02T00:00:00Z
_MODEL_TAG_RE = re.compile(r"<model>([^<]+)</model>")


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def _jsonl(path):
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def _ms_to_iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat()


def _to_iso(v):
    if isinstance(v, str) and len(v) >= 7 and v[4] == "-":
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if v >= 1_000_000_000_000:
            return _ms_to_iso(v)
        if v >= 1_000_000_000:
            return _ms_to_iso(v * 1000)
    return ""


def _to_ms(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if v >= 1_000_000_000_000:
            return int(v)
        if v >= 1_000_000_000:
            return int(v * 1000)
        return None
    if isinstance(v, str) and len(v) >= 10 and v[4] == "-":
        try:
            s = v[:-1] + "+00:00" if v.endswith("Z") else v
            d = dt.datetime.fromisoformat(s)
            if d.tzinfo is None:
                d = d.replace(tzinfo=dt.timezone.utc)
            return int(d.timestamp() * 1000)
        except ValueError:
            return None
    return None


def _file_mtime_iso(path):
    try:
        return _ms_to_iso(path.stat().st_mtime * 1000)
    except OSError:
        return ""


def _ro_sqlite(db, immutable=False):
    uri = db.resolve().as_uri() + ("?mode=ro&immutable=1" if immutable else "?mode=ro")
    return sqlite3.connect(uri, uri=True)


def _app_paths(home, *parts):
    """Return unique existing cross-platform app data paths under macOS, Linux, and Windows."""
    bases = [home / "Library" / "Application Support"]
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        bases.append(Path(xdg))
    bases.append(home / ".config")
    appdata = os.environ.get("APPDATA")
    if appdata:
        bases.append(Path(appdata))
    bases.append(home / "AppData" / "Roaming")
    out, seen = [], set()
    for b in bases:
        p = b.joinpath(*parts)
        if not p.exists():
            continue
        try:
            key = p.resolve()
        except OSError:
            key = p
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


# Each reader yields (timestamp, model, input, output, cache_write, cache_read).

def claude_code(home):
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "projects"
    seen = set()
    for path in base.rglob("*.jsonl"):
        for d in _jsonl(path):
            msg = d.get("message") if isinstance(d, dict) else None
            usage = msg.get("usage") if isinstance(msg, dict) else None
            if not isinstance(usage, dict):
                continue
            # One API message is logged once per content block: count it once.
            key = (msg.get("id"), d.get("requestId"))
            if key != (None, None):
                if key in seen:
                    continue
                seen.add(key)
            yield (d.get("timestamp") or "", msg.get("model"),
                   _int(usage.get("input_tokens")), _int(usage.get("output_tokens")),
                   _int(usage.get("cache_creation_input_tokens")), _int(usage.get("cache_read_input_tokens")))


def claude_cowork(home):
    """Claude desktop app Cowork / local agent sessions.

    Sessions write both audit.jsonl (no requestId, _audit_timestamp, early output_tokens)
    and .claude/projects/.../*.jsonl (with requestId, timestamp, final output_tokens).
    Dedupe by message.id (falling back to requestId) and keep the largest usage so each
    API message counts once with its settled output tokens.
    """
    best = {}
    unkeyed = []
    for base in _app_paths(home, "Claude", "local-agent-mode-sessions"):
        for path in base.rglob("*.jsonl"):
            for d in _jsonl(path):
                msg = d.get("message") if isinstance(d, dict) else None
                usage = msg.get("usage") if isinstance(msg, dict) else None
                if not isinstance(usage, dict):
                    continue
                ts = _to_iso(d.get("timestamp")) or _to_iso(d.get("_audit_timestamp"))
                has_ts = bool(_to_iso(d.get("timestamp")))
                inp = _int(usage.get("input_tokens"))
                out = _int(usage.get("output_tokens"))
                cw = _int(usage.get("cache_creation_input_tokens"))
                cr = _int(usage.get("cache_read_input_tokens"))
                row = (ts, msg.get("model"), inp, out, cw, cr)
                mid, rid = msg.get("id"), d.get("requestId")
                key = ("id", mid) if mid else (("req", rid) if rid else None)
                if key is None:
                    unkeyed.append(row)
                    continue
                score = (inp + out + cw + cr, out, 1 if has_ts else 0)
                prev = best.get(key)
                if prev is None or score > prev[0]:
                    # Keep a valid timestamp if the previous row had one and this row lacked it.
                    if prev is not None and not ts:
                        row = (prev[1][0],) + row[1:]
                    best[key] = (score, row)
    for _, row in best.values():
        yield row
    for row in unkeyed:
        yield row


def codex(home):
    base = Path(os.environ.get("CODEX_HOME") or home / ".codex")
    for sub in ("sessions", "archived_sessions"):
        for path in (base / sub).rglob("*.jsonl"):
            prev = {}
            model = None
            for d in _jsonl(path):
                if not isinstance(d, dict):
                    continue
                p = d.get("payload") if isinstance(d.get("payload"), dict) else {}
                if d.get("type") == "turn_context" and p.get("model"):
                    model = p["model"]
                if p.get("type") != "token_count" or not isinstance(p.get("info"), dict):
                    continue
                tot = p["info"].get("total_token_usage")
                if not isinstance(tot, dict):
                    continue
                # Codex repeats token_count events; count only growth of the running total.
                if _int(tot.get("total_tokens")) <= _int(prev.get("total_tokens")):
                    continue
                delta = {k: max(0, _int(tot.get(k)) - _int(prev.get(k)))
                         for k in ("input_tokens", "cached_input_tokens", "output_tokens")}
                prev = tot
                cached = min(delta["cached_input_tokens"], delta["input_tokens"])
                # OpenAI input_tokens includes the cached part; output includes reasoning.
                yield (d.get("timestamp") or "", model,
                       delta["input_tokens"] - cached, delta["output_tokens"], 0, cached)


def cursor(home):
    """Cursor IDE local state.vscdb (read-only, immutable=1; macOS, Linux, Windows)."""
    seen = set()
    for db in _app_paths(home, "Cursor", "User", "globalStorage", "state.vscdb"):
        con = None
        try:
            con = _ro_sqlite(db, immutable=True)
            cur = con.cursor()
            if not cur.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='cursorDiskKV'"
            ).fetchone():
                continue
            composers = {}
            for k, raw in cur.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'"):
                if not raw:
                    continue
                try:
                    d = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                cid = k.split(":", 2)[1] if ":" in k else ""
                c_ts = _to_iso(d.get("createdAt")) or _to_iso(d.get("lastUpdatedAt"))
                mc = d.get("modelConfig")
                c_model = mc.get("modelName") if isinstance(mc, dict) else None
                composers[cid] = (c_ts, c_model)

            for k, raw in cur.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%'"):
                if not raw or k in seen:
                    continue
                seen.add(k)
                try:
                    d = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                tc = d.get("tokenCount")
                if not isinstance(tc, dict):
                    continue
                inp = _int(tc.get("inputTokens"))
                out = _int(tc.get("outputTokens"))
                if inp == 0 and out == 0:
                    continue
                cid = k.split(":", 2)[1] if ":" in k else ""
                ts = _to_iso(d.get("createdAt"))
                if not ts and isinstance(d.get("timingInfo"), dict):
                    ti = d["timingInfo"]
                    for tf in ("clientRpcSendTime", "clientEndTime", "clientSettleTime", "clientStartTime"):
                        ts = _to_iso(ti.get(tf))
                        if ts:
                            break
                c_ts, c_model = composers.get(cid, ("", None))
                if not ts:
                    ts = c_ts
                mi = d.get("modelInfo")
                model = (mi.get("modelName") if isinstance(mi, dict) else None) or c_model
                yield (ts, model, inp, out, 0, 0)
        except sqlite3.Error as e:
            print(f"cursor: could not read {db}: {e}", file=sys.stderr)
        finally:
            if con is not None:
                con.close()


def gemini_cli(home):
    seen = set()
    for path in (home / ".gemini" / "tmp").glob("*/chats/*.json"):
        try:
            chat = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(chat, dict):
            continue
        sid = chat.get("sessionId") or str(path)
        for m in chat.get("messages") or []:
            t = m.get("tokens") if isinstance(m, dict) else None
            if not isinstance(t, dict):
                continue
            key = (sid, m.get("id"))
            if key in seen:
                continue
            seen.add(key)
            cached = min(_int(t.get("cached")), _int(t.get("input")))
            yield (m.get("timestamp") or "", m.get("model"),
                   _int(t.get("input")) - cached, _int(t.get("output")) + _int(t.get("thoughts")), 0, cached)


def agy(home):
    """Antigravity CLI (agy) and the Antigravity app."""
    seen = set()
    for app in ("antigravity-cli", "antigravity"):
        brain = home / ".gemini" / app / "brain"
        for path in brain.glob("*/.system_generated/logs/**/*.jsonl"):
            conversation = path.relative_to(brain).parts[0]
            for d in _jsonl(path):
                if not isinstance(d, dict) or "input_tokens" not in d:
                    continue
                # One step is logged in transcript, transcript_full and their chunks: count it once.
                key = (conversation, d.get("step_index"), d.get("created_at"))
                if key in seen:
                    continue
                seen.add(key)
                # input_tokens does not include the cached part.
                yield (d.get("created_at") or "", d.get("model"),
                       _int(d.get("input_tokens")), _int(d.get("output_tokens")),
                       0, _int(d.get("cache_read_tokens")))


def _opencode_row(data, created):
    if not isinstance(data, dict) or data.get("role") != "assistant":
        return None
    t = data.get("tokens")
    if not isinstance(t, dict):
        return None
    cache = t.get("cache") if isinstance(t.get("cache"), dict) else {}
    ms = (data.get("time") or {}).get("created") or created
    if not isinstance(ms, (int, float)):
        return None
    return (_ms_to_iso(ms), data.get("modelID"),
            _int(t.get("input")), _int(t.get("output")) + _int(t.get("reasoning")),
            _int(cache.get("write")), _int(cache.get("read")))


def opencode(home):
    base = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share") / "opencode"
    seen = set()
    db = base / "opencode.db"
    if db.exists():
        con = None
        try:
            con = _ro_sqlite(db)
            for mid, created, raw in con.execute("select id, time_created, data from message"):
                try:
                    row = _opencode_row(json.loads(raw), created)
                except ValueError:
                    continue
                if row:
                    seen.add(mid)
                    yield row
        except sqlite3.Error as e:
            print(f"opencode: could not read {db}: {e}", file=sys.stderr)
        finally:
            if con is not None:
                con.close()
    for path in (base / "storage" / "message").glob("*/*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("id", path.stem) in seen:
            continue
        seen.add(data.get("id", path.stem))
        row = _opencode_row(data, None)
        if row:
            yield row


def amp(home):
    """Amp / AmpCode threads in ~/.local/share/amp/threads (untested on real logs)."""
    base = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share") / "amp" / "threads"
    for path in base.rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        fallback_ts = _to_iso(data.get("created")) or _file_mtime_iso(path)
        ledger = data.get("usageLedger")
        events = ledger.get("events") if isinstance(ledger, dict) and isinstance(ledger.get("events"), list) else []
        ledger_rows = []
        matched_msg_ids = set()
        matched_sigs = defaultdict(int)
        for ev in events:
            if not isinstance(ev, dict):
                continue
            tok = ev.get("tokens") if isinstance(ev.get("tokens"), dict) else {}
            inp = _int(tok.get("input"))
            out = _int(tok.get("output"))
            cw = _int(tok.get("cacheCreationInputTokens"))
            cr = _int(tok.get("cacheReadInputTokens"))
            if inp + out + cw + cr == 0:
                continue
            model = ev.get("model")
            ts = _to_iso(ev.get("timestamp")) or fallback_ts
            ledger_rows.append((ts, model, inp, out, cw, cr))
            to_mid = ev.get("toMessageId")
            if isinstance(to_mid, int) and to_mid > 0:
                matched_msg_ids.add(to_mid)
            matched_sigs[(model, inp, out, cw, cr)] += 1
        for row in ledger_rows:
            yield row
        for m in data.get("messages") or []:
            if not isinstance(m, dict) or m.get("role") != "assistant":
                continue
            u = m.get("usage")
            if not isinstance(u, dict):
                continue
            inp = _int(u.get("inputTokens"))
            out = _int(u.get("outputTokens"))
            cw = _int(u.get("cacheCreationInputTokens"))
            cr = _int(u.get("cacheReadInputTokens"))
            if inp + out + cw + cr == 0:
                continue
            model = u.get("model")
            mid = m.get("messageId")
            sig = (model, inp, out, cw, cr)
            if isinstance(mid, int) and mid in matched_msg_ids:
                matched_msg_ids.discard(mid)
                if matched_sigs[sig] > 0:
                    matched_sigs[sig] -= 1
                continue
            if matched_sigs[sig] > 0:
                matched_sigs[sig] -= 1
                continue
            ts = _to_iso(u.get("timestamp")) or fallback_ts
            yield (ts, model, inp, out, cw, cr)


def droid(home):
    """Factory Droid sessions in ~/.factory/sessions (untested on real logs)."""
    base = home / ".factory" / "sessions"
    for path in base.rglob("*.settings.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        u = data.get("tokenUsage")
        if not isinstance(u, dict):
            continue
        inp = _int(u.get("inputTokens"))
        out = _int(u.get("outputTokens")) + _int(u.get("thinkingTokens"))
        cw = _int(u.get("cacheCreationTokens"))
        cr = _int(u.get("cacheReadTokens"))
        if inp + out + cw + cr == 0:
            continue
        model = data.get("model")
        if not isinstance(model, str) or not model or model == "auto":
            rm = data.get("effectiveFactoryRouterModel")
            model = rm.get("modelId") if isinstance(rm, dict) else model
        ts = ""
        jsonl = path.with_name(path.name[:-len(".settings.json")] + ".jsonl")
        if jsonl.exists():
            for rec in _jsonl(jsonl):
                if isinstance(rec, dict):
                    rts = _to_iso(rec.get("timestamp"))
                    if rts:
                        ts = rts
        if not ts:
            ts = _to_iso(data.get("providerLockTimestamp")) or _file_mtime_iso(path)
        yield (ts, model, inp, out, cw, cr)


def _vscode_task_history_model(ui_path):
    hist = ui_path.parent / "api_conversation_history.json"
    try:
        text = hist.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    matches = _MODEL_TAG_RE.findall(text)
    return matches[-1].strip() if matches else None


def _vscode_tasks(home, ext_id, gross_from_ms=None):
    """Shared reader for Cline, Roo Code, and Kilo Code VS Code globalStorage task folders."""
    roots = []
    for editor in ("Code", "Code - Insiders", "Cursor", "VSCodium"):
        roots.extend(_app_paths(home, editor, "User", "globalStorage", ext_id, "tasks"))
    server = home / ".vscode-server" / "data" / "User" / "globalStorage" / ext_id / "tasks"
    if server.exists():
        roots.append(server)
    seen_files = set()
    for root in roots:
        for ui_path in root.glob("*/ui_messages.json"):
            try:
                key = ui_path.resolve()
            except OSError:
                key = ui_path
            if key in seen_files:
                continue
            seen_files.add(key)
            try:
                entries = json.loads(ui_path.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                continue
            if not isinstance(entries, list):
                continue
            fallback_model = None
            loaded_fallback = False
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                if entry.get("type") != "say" or entry.get("say") != "api_req_started":
                    continue
                text = entry.get("text")
                if not isinstance(text, str):
                    continue
                try:
                    p = json.loads(text)
                except ValueError:
                    continue
                if not isinstance(p, dict):
                    continue
                ti = _int(p.get("tokensIn"))
                to = _int(p.get("tokensOut"))
                cr = _int(p.get("cacheReads"))
                cw = _int(p.get("cacheWrites"))
                ts_raw = entry.get("ts")
                ts = _to_iso(ts_raw)
                if gross_from_ms is not None:
                    ts_ms = _to_ms(ts_raw)
                    proto = str(p.get("apiProtocol") or "").split("/")[-1].strip().lower()
                    is_gross = (ts_ms is not None and ts_ms >= gross_from_ms) or proto == "openai"
                    inp = max(0, ti - cr - cw) if is_gross else ti
                else:
                    inp = ti
                if inp + to + cw + cr == 0:
                    continue
                mi = entry.get("modelInfo")
                model = mi.get("modelId") if isinstance(mi, dict) else None
                if not isinstance(model, str) or not model.strip():
                    if not loaded_fallback:
                        fallback_model = _vscode_task_history_model(ui_path)
                        loaded_fallback = True
                    model = fallback_model
                yield (ts, model, inp, to, cw, cr)


def cline(home):
    """Cline VS Code task logs (untested on real logs)."""
    yield from _vscode_tasks(home, "saoudrizwan.claude-dev", gross_from_ms=None)


def roo_code(home):
    """Roo Code VS Code task logs (untested on real logs)."""
    yield from _vscode_tasks(home, "rooveterinaryinc.roo-cline", gross_from_ms=ROO_GROSS_FROM_MS)


def kilo_code(home):
    """Kilo Code VS Code task logs (untested on real logs)."""
    yield from _vscode_tasks(home, "kilocode.kilo-code", gross_from_ms=ROO_GROSS_FROM_MS)


def copilot_cli(home):
    """GitHub Copilot CLI local session-store.db and session-state events (untested on real logs)."""
    base = Path(os.environ.get("COPILOT_HOME") or home / ".copilot")
    seen_sessions = set()
    db = base / "session-store.db"
    if db.exists():
        con = None
        try:
            con = _ro_sqlite(db, immutable=True)
            cur = con.cursor()
            if cur.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='assistant_usage_events'"
            ).fetchone():
                has_sessions = bool(cur.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'"
                ).fetchone())
                q = (
                    "SELECT e.session_id, e.model, e.copilot_usage_model, e.input_tokens, e.output_tokens, "
                    "e.cache_read_tokens, e.cache_write_tokens, e.reasoning_tokens, e.created_at, s.created_at "
                    "FROM assistant_usage_events e LEFT JOIN sessions s ON s.id = e.session_id"
                    if has_sessions else
                    "SELECT session_id, model, copilot_usage_model, input_tokens, output_tokens, "
                    "cache_read_tokens, cache_write_tokens, reasoning_tokens, created_at, NULL "
                    "FROM assistant_usage_events"
                )
                for sid, mod, cmod, raw_in, raw_out, raw_cr, raw_cw, raw_reas, cat, scat in cur.execute(q):
                    if isinstance(sid, str) and sid:
                        seen_sessions.add(sid)
                    cr, cw = _int(raw_cr), _int(raw_cw)
                    inp = max(0, _int(raw_in) - cr - cw)
                    out = _int(raw_out) + _int(raw_reas)
                    if inp + out + cw + cr == 0:
                        continue
                    model = cmod if isinstance(cmod, str) and cmod and cmod != "auto" else mod
                    ts = _to_iso(cat) or _to_iso(scat)
                    yield (ts, model, inp, out, cw, cr)
        except sqlite3.Error as e:
            print(f"copilot-cli: could not read {db}: {e}", file=sys.stderr)
        finally:
            if con is not None:
                con.close()

    for path in (base / "session-state").glob("*/events.jsonl"):
        sid = path.parent.name
        current_model = None
        usage_rows = []
        shutdown_models = {}
        fallback_ts = _file_mtime_iso(path)
        for ev in _jsonl(path):
            if not isinstance(ev, dict):
                continue
            etype = ev.get("type")
            data = ev.get("data") if isinstance(ev.get("data"), dict) else {}
            if etype == "session.start" and isinstance(data.get("sessionId"), str) and data["sessionId"]:
                sid = data["sessionId"]
            elif etype == "session.model_change":
                nm = data.get("newModel")
                if isinstance(nm, str) and nm and nm != "auto":
                    current_model = nm
            elif etype == "session.usage_record":
                u = data.get("usage") if isinstance(data.get("usage"), dict) else ev
                cr, cw = _int(u.get("cacheReadTokens")), _int(u.get("cacheWriteTokens"))
                inp = max(0, _int(u.get("inputTokens")) - cr - cw)
                out = _int(u.get("outputTokens")) + _int(u.get("reasoningTokens"))
                if inp + out + cw + cr == 0:
                    continue
                model = u.get("model") or u.get("copilot_usage_model") or u.get("modelDisplayName") or current_model
                ts = _to_iso(ev.get("timestamp")) or fallback_ts
                usage_rows.append((ts, model, inp, out, cw, cr))
            elif etype == "session.shutdown":
                mm = data.get("modelMetrics")
                ts = _to_iso(ev.get("timestamp")) or fallback_ts
                if isinstance(mm, dict):
                    for mname, info in mm.items():
                        u = info.get("usage") if isinstance(info, dict) and isinstance(info.get("usage"), dict) else None
                        if not u:
                            continue
                        cr, cw = _int(u.get("cacheReadTokens")), _int(u.get("cacheWriteTokens"))
                        inp = max(0, _int(u.get("inputTokens")) - cr - cw)
                        out = _int(u.get("outputTokens")) + _int(u.get("reasoningTokens"))
                        if inp + out + cw + cr > 0:
                            shutdown_models[mname] = (ts, mname, inp, out, cw, cr)
        if sid in seen_sessions:
            continue
        seen_sessions.add(sid)
        if usage_rows:
            yield from usage_rows
        else:
            yield from shutdown_models.values()


def qwen_code(home):
    """Qwen Code CLI sessions in ~/.qwen/projects/*/chats/*.jsonl (untested on real logs)."""
    for path in (home / ".qwen" / "projects").glob("*/chats/*.jsonl"):
        fallback_ts = _file_mtime_iso(path)
        for d in _jsonl(path):
            if not isinstance(d, dict) or d.get("type") != "assistant":
                continue
            u = d.get("usageMetadata")
            if not isinstance(u, dict):
                continue
            prompt = _int(u.get("promptTokenCount"))
            cand = _int(u.get("candidatesTokenCount"))
            thoughts = _int(u.get("thoughtsTokenCount"))
            cr = _int(u.get("cachedContentTokenCount"))
            inp = prompt - cr if cr <= prompt else prompt
            tot = u.get("totalTokenCount")
            thoughts_in_cand = thoughts > 0 and (
                (tot == 0 and cand > 0) or (isinstance(tot, int) and not isinstance(tot, bool) and tot > 0 and tot == prompt + cand)
            )
            out = cand if thoughts_in_cand else cand + thoughts
            if inp + out + cr == 0:
                continue
            ts = _to_iso(d.get("timestamp")) or fallback_ts
            yield (ts, d.get("model"), inp, out, 0, cr)


READERS = {
    "claude-code": claude_code,
    "claude-cowork": claude_cowork,
    "codex": codex,
    "cursor": cursor,
    "gemini-cli": gemini_cli,
    "agy": agy,
    "opencode": opencode,
    "amp": amp,
    "droid": droid,
    "cline": cline,
    "roo-code": roo_code,
    "kilo-code": kilo_code,
    "copilot-cli": copilot_cli,
    "qwen-code": qwen_code,
}
SOURCES = tuple(READERS)


def count(home=None):
    home = Path(home) if home else Path.home()
    months = defaultdict(lambda: {**{f: 0 for f in FIELDS}, "messages": 0,
                                  "models": set(), "sources": defaultdict(int)})
    for name, reader in READERS.items():
        for ts, model, inp, out, cw, cr in reader(home):
            if not isinstance(ts, str) or len(ts) < 7 or ts[4] != "-":
                continue
            m = months[ts[:7]]
            for f, v in zip(FIELDS, (inp, out, cw, cr)):
                m[f] += v
            m["messages"] += 1
            m["sources"][name] += inp + out + cw + cr
            if isinstance(model, str) and model and not model.startswith("<"):
                m["models"].add(model)
    result = {}
    for month in sorted(months):
        m = months[month]
        m["total_tokens"] = sum(m[f] for f in FIELDS)
        m["models"] = sorted(m["models"])
        m["sources"] = {k: v for k, v in sorted(m["sources"].items()) if v}
        result[month] = m
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    a = ap.parse_args()
    data = count(a.home)
    if a.json:
        json.dump(data, sys.stdout, indent=2)
        print()
        return
    if not data:
        sys.exit("No usage found. Looked for logs from: " + ", ".join(SOURCES) + ".")
    print(f"{'month':8} {'total':>16} {'output':>14} {'messages':>9}  sources")
    for month, m in data.items():
        src = ", ".join(m["sources"])
        print(f"{month:8} {m['total_tokens']:>16,} {m['output_tokens']:>14,} {m['messages']:>9,}  {src}")


if __name__ == "__main__":
    main()
