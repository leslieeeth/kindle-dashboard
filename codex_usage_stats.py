"""Local Codex token activity; imported Claude sessions are excluded.

Canonical token_usage_record entries are counted once per response, including
forks. Older versions use token_count events; unchanged notifications are skipped.
Cached input and reasoning output are subsets, never added twice. These local
statistics are independent of account quota and monetary billing.
"""
from collections import Counter
from compression import zstd
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
from codex_source import load_json, save_json

TZ = timezone(timedelta(hours=8))


def tokens(usage):
    def num(key):
        value = usage.get(key)
        if type(value) is int or (type(value) is float and math.isfinite(value)):
            return max(0, int(value))
        return 0
    inp, out = num("input_tokens"), num("output_tokens")
    return {"tokens": num("total_tokens") or inp + out,
            "input_tokens": inp, "output_tokens": out,
            "cached_input_tokens": num("cached_input_tokens")}


def parse_session(path):
    """Return normalized records only, never cache conversation text."""
    canonical, fallback = [], []
    excluded = 0
    previous = 0
    model = "unknown"
    session_id = str(path)
    # Stream compressed rollouts in place; don't materialize or change
    # source histories. Both formats share the same response dedup set.
    opener = zstd.open if path.name.endswith(".jsonl.zst") else Path.open
    with opener(path, "rt", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            kind, payload = row.get("type"), row.get("payload")
            if not isinstance(payload, dict):
                continue
            if kind == "session_meta":
                session_id = payload.get("id") or session_id
                if "claude" in str(payload.get("originator", "")).lower():
                    excluded = 1
                    canonical, fallback = [], []
                    break
            elif kind == "turn_context":
                model = payload.get("model") or model
            elif kind == "token_usage_record":
                identity = payload.get("response_id")
                key = ("response", identity) if identity else ("record", session_id, row.get("ordinal"), row.get("timestamp"))
                canonical.append((key, row.get("timestamp"), model, tokens(payload.get("usage") or {})))
            elif kind == "event_msg" and payload.get("type") == "token_count":
                info = payload.get("info") or {}
                total = tokens(info.get("total_token_usage") or {})["tokens"]
                if total <= previous:
                    if total < previous:
                        previous = total
                    continue
                delta = total - previous
                previous = total
                usage = tokens(info.get("last_token_usage") or {})
                # Imported conversation snapshots can report a synthetic
                # context size with input=output=0. They aren't GPT usage.
                if model == "unknown" or not (usage["input_tokens"] + usage["output_tokens"]):
                    continue
                if not usage["tokens"]:
                    usage["tokens"] = delta
                key = ("legacy", row.get("timestamp"), total, usage["tokens"])
                fallback.append((key, row.get("timestamp"), model, usage))
    return canonical or fallback, excluded


def file_signature(path):
    stat = path.stat()
    return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


def cached_records(entry, signature):
    if not isinstance(entry, dict) or entry.get("signature") != signature:
        return None
    rows, excluded = entry.get("rows"), entry.get("excluded")
    if not isinstance(rows, list) or type(excluded) is not int or excluded not in (0, 1):
        return None
    for row in rows:
        if not isinstance(row, list) or len(row) != 4:
            return None
        key, stamp, model, usage = row
        if (not isinstance(key, list) or not all(isinstance(x, (str, int, type(None))) for x in key)
                or not isinstance(stamp, (str, type(None))) or not isinstance(model, str)
                or not isinstance(usage, dict) or set(usage) != set(tokens({}))
                or not all(type(value) is int and value >= 0 for value in usage.values())):
            return None
    return rows, excluded


def collect(root, cache_path=None):
    events, seen, skipped = [], set(), 0
    files = list(Path(root).rglob("*.jsonl")) + list(Path(root).rglob("*.jsonl.zst"))
    cached, updated = {}, {}
    if cache_path is not None:
        loaded = load_json(cache_path)
        if loaded.get("version") == 1 and isinstance(loaded.get("files"), dict):
            cached = loaded["files"]
    for path in sorted(files):
        try:
            signature = file_signature(path)
            identity = str(path.resolve())
            hit = cached_records(cached.get(identity), signature)
            rows, excluded = hit if hit is not None else parse_session(path)
            skipped += excluded
            # If the session grew during reading, reparse it next time.
            if cache_path is not None and file_signature(path) == signature:
                updated[identity] = dict(signature=signature, rows=rows, excluded=excluded)
            for key, timestamp, model_name, usage in rows:
                key = tuple(key)
                if key in seen or not timestamp or not usage["tokens"]:
                    continue
                try:
                    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(TZ)
                except (ValueError, TypeError):
                    continue
                seen.add(key)
                events.append((dt, model_name, usage))
        except (OSError, zstd.ZstdError):
            continue
    if cache_path is not None:
        try:
            # Only currently existing files survive; deletions cannot leave stale totals.
            Path(cache_path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            save_json(cache_path, {"version": 1, "files": updated})
        except OSError:
            pass  # Cache is an optimization, not the accounting source of truth.
    return events, {"session_files": len(files), "excluded_imports": skipped}


def aggregate(events, now):
    sums = {name: Counter() for name in ("totals", "today", "current_5h", "current_week")}
    for dt, _, usage in events:
        if dt > now:
            continue
        sums["totals"].update(usage)
        if dt.date() == now.date():
            sums["today"].update(usage)
        if dt >= now - timedelta(hours=5):
            sums["current_5h"].update(usage)
        if dt >= now - timedelta(days=7):
            sums["current_week"].update(usage)
    empty = dict(tokens=0, input_tokens=0, output_tokens=0, cached_input_tokens=0)
    return {"provider": "codex", "source": "local_sessions", "generated_at": now.isoformat(),
            **{name: {**empty, **value} for name, value in sums.items()}}
