"""Fetch the signed-in Codex account's quota, at most once every five minutes."""
from datetime import datetime, timezone
import math
import re
import time
from codex_source import CodexClient, DATA_DIR, load_json, save_json

OUT_FILE = DATA_DIR / "quota.json"
LOG_FILE = DATA_DIR / "quota-errors.log"
INTERVAL = 300


def normalize(result):
    buckets = result.get("rateLimitsByLimitId")
    if not isinstance(buckets, dict) or not buckets:
        single = result.get("rateLimits")
        buckets = {single.get("limitId") or "codex": single} if isinstance(single, dict) else {}
    limits = []
    for key, bucket in buckets.items():
        if not isinstance(bucket, dict):
            continue
        name = bucket.get("limitName") or ("Codex" if key == "codex" else key)
        for slot in ("primary", "secondary"):
            window = bucket.get(slot)
            if not isinstance(window, dict):
                continue
            percent = window.get("usedPercent")
            if isinstance(percent, bool) or not isinstance(percent, (int, float)) or not math.isfinite(percent):
                percent = None
            reset = window.get("resetsAt")
            try:
                reset_iso = datetime.fromtimestamp(reset, timezone.utc).isoformat() if reset is not None else None
            except (TypeError, ValueError, OverflowError, OSError):
                reset_iso = None
            limits.append({"bucket": key, "name": name, "slot": slot,
                           "percent": percent, "window_minutes": window.get("windowDurationMins"),
                           "resets_at": reset_iso})
    return {"provider": "codex", "limits": limits}


def error_code(exc):
    # Never persist arbitrary server/OS messages: they may contain credentials.
    message = str(exc)
    if re.fullmatch(r"codex_rpc_-?\d+", message) or message in {
        "codex_not_found", "codex_disconnected", "codex_network_error", "codex_no_usable_limits", "codex_timeout",
    }:
        return message
    return type(exc).__name__


def refresh_quota(force=False):
    old = load_json(OUT_FILE)
    if old.get("provider") != "codex":
        old = {}
    if not force and time.time() < old.get("next_attempt_at", 0):
        return 0
    timestamp = datetime.now(timezone.utc).isoformat()
    attempts = 0
    try:
        started = time.monotonic()
        with CodexClient() as client:
            try:
                attempts += 1
                result = client.call("account/rateLimits/read")
            except RuntimeError as exc:
                # Retry a quick network failure once before backing off.
                if str(exc) != "codex_network_error" or time.monotonic() - started >= 10:
                    raise
                attempts += 1
                result = client.call("account/rateLimits/read")
        payload = normalize(result)
        if not any(window["percent"] is not None for window in payload["limits"]):
            raise RuntimeError("codex_no_usable_limits")
        payload.update(ok=True, fetched_at=datetime.now(timezone.utc).isoformat(),
                       last_attempt_status="ok", next_attempt_at=time.time() + INTERVAL)
    except Exception as exc:
        payload = old  # Keep only the previous GPT snapshot on a transient failure.
        failures = payload.get("failures", 0) + 1
        code = error_code(exc)
        delay = min(1800, INTERVAL * 2 ** min(failures - 1, 3))
        payload.update(provider="codex", ok=False, failures=failures,
                       last_error_code=code, last_attempt_status="sync_failed",
                       next_attempt_at=time.time() + delay)
        LOG_FILE.parent.mkdir(exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as log:
            retry_at = datetime.fromtimestamp(payload["next_attempt_at"], timezone.utc).isoformat()
            log.write(f"{timestamp} GPT sync failed: {payload['last_error_code']} retry_at={retry_at}\n")
    payload.update(last_attempt_at=timestamp, last_attempt_rpc_count=attempts)
    save_json(OUT_FILE, payload)
    print(f"Codex {payload['last_attempt_status']} · {len(payload.get('limits', []))} 个额度窗口")
    return 0 if payload["ok"] else 1
