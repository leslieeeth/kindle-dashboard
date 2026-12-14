"""Regression tests for quota semantics and local token accounting."""
from datetime import datetime, timedelta
from compression import zstd
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, ImageChops
from codex_usage_stats import collect, aggregate, tokens, TZ
from fetch_gpt_limits import normalize
import fetch_gpt_limits
from render_gpt import render, freshness, window_label, countdown


class DashboardTests(unittest.TestCase):
    def test_weekly_primary_is_not_five_hour(self):
        result = normalize({"rateLimits": {"primary": {"usedPercent": 2, "windowDurationMins": 10080, "resetsAt": 1792591142}, "secondary": None}})
        self.assertEqual(len(result["limits"]), 1)
        self.assertEqual(window_label(result["limits"][0]["window_minutes"]), "周额度")
        self.assertEqual(result["limits"][0]["percent"], 2)

    def test_missing_percentage_remains_unknown(self):
        result = normalize({"rateLimitsByLimitId": {"codex": {"primary": {"windowDurationMins": 300}}, "other": {"primary": {"usedPercent": 7}}}, "rateLimits": {"primary": {"usedPercent": 99}}})
        self.assertEqual(len(result["limits"]), 2)
        self.assertIsNone(result["limits"][0]["percent"])
        self.assertEqual(result["limits"][1]["percent"], 7)

    def test_cache_and_reasoning_are_not_double_counted(self):
        result = tokens({"input_tokens": 100, "cached_input_tokens": 80, "output_tokens": 20, "reasoning_output_tokens": 10, "total_tokens": 120})
        self.assertEqual(result["tokens"], 120)

    def test_deduplication_and_migration_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            timestamp = "2026-10-14T14:00:00Z"
            record = {"timestamp": timestamp, "type": "token_usage_record", "payload": {"response_id": "same-response", "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}}}
            event = {"timestamp": timestamp, "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"total_tokens": 120}, "last_token_usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}}}}
            context = {"type": "turn_context", "payload": {"model": "gpt-example"}}
            for name in ("original", "fork"):
                Path(tmp, name+".jsonl").write_text("\n".join(json.dumps(x) for x in (context, record, record, event, event))+"\n{", encoding="utf-8")
            fake = {"timestamp": timestamp, "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"total_tokens": 90000}, "last_token_usage": {"total_tokens": 90000}}}}
            Path(tmp, "import.jsonl").write_text(json.dumps(fake), encoding="utf-8")
            events, _ = collect(Path(tmp))
            self.assertEqual(len(events), 1)
            self.assertEqual(sum(item[2]["tokens"] for item in events), 120)

    def test_legacy_repeated_notifications(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [{"type": "turn_context", "payload": {"model": "gpt-example"}}]
            for timestamp, total, last in (("2026-10-14T14:00:00Z", 120, 120), ("2026-10-14T14:01:00Z", 120, 120), ("2026-10-14T14:02:00Z", 150, 30)):
                rows.append({"timestamp": timestamp, "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"total_tokens": total}, "last_token_usage": {"input_tokens": last, "total_tokens": last}}}})
            Path(tmp, "legacy.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            events, _ = collect(Path(tmp))
            self.assertEqual(sum(event[2]["tokens"] for event in events), 150)

    def test_mixed_compressed_rollouts_dedup_and_exclude_claude(self):
        with tempfile.TemporaryDirectory() as tmp:
            stamp = "2026-10-14T14:00:00Z"
            context = {"type": "turn_context", "payload": {"model": "gpt-example"}}
            def record(identity, usage):
                return {"timestamp": stamp, "type": "token_usage_record",
                        "payload": {"response_id": identity, "usage": usage}}
            common = record("same", {"input_tokens": 100, "cached_input_tokens": 80,
                                     "output_tokens": 20, "total_tokens": 120})
            extra = record("compressed-only", {"input_tokens": 20, "output_tokens": 10,
                                                "total_tokens": 30})
            def lines(rows):
                return "\n".join(map(json.dumps, rows)) + "\n"
            Path(tmp, "plain.jsonl").write_text(lines([context, common]), encoding="utf-8")
            with zstd.open(Path(tmp, "fork.jsonl.zst"), "wt", encoding="utf-8") as stream:
                stream.write(lines([context, common, extra]))
            with zstd.open(Path(tmp, "import.jsonl.zst"), "wt", encoding="utf-8") as stream:
                stream.write(lines([{"type": "session_meta", "payload": {
                    "id": "claude-import", "originator": "Claude migration"}},
                    context, record("not-codex", {"total_tokens": 999})]))
            events, meta = collect(Path(tmp))
            self.assertEqual(meta, {"session_files": 3, "excluded_imports": 1})
            self.assertEqual(len(events), 2)
            self.assertEqual(sum(event[2]["tokens"] for event in events), 150)
            self.assertEqual(sum(event[2]["cached_input_tokens"] for event in events), 80)

    def test_shanghai_midnight(self):
        now = datetime(2026, 10, 15, 0, 5, tzinfo=TZ)
        events = [(now-timedelta(minutes=10), "gpt", tokens({"total_tokens": 7})), (now, "gpt", tokens({"total_tokens": 3}))]
        result = aggregate(events, now)
        self.assertEqual(result["today"]["tokens"], 3)
        self.assertEqual(result["current_5h"]["tokens"], 10)

    def test_stale_and_expired_reset(self):
        now = datetime(2026, 10, 15, tzinfo=TZ)
        self.assertFalse(freshness({"fetched_at": (now-timedelta(minutes=16)).isoformat()}, now))
        self.assertEqual(countdown((now-timedelta(seconds=1)).isoformat(), now), "等待额度同步")

    def test_sync_failure_preserves_last_success_and_backs_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "limits.json")
            stamp = "2026-10-14T14:00:00+00:00"
            saved = {"provider": "codex", "fetched_at": stamp, "limits": [{"percent": 2}]}
            path.write_text(json.dumps(saved), encoding="utf-8")
            with patch.object(fetch_gpt_limits, "OUT_FILE", path), patch.object(fetch_gpt_limits, "LOG_FILE", Path(tmp, "logs/limits.log")), patch.object(fetch_gpt_limits, "CodexClient", side_effect=RuntimeError("offline")):
                self.assertEqual(fetch_gpt_limits.refresh_quota(), 1)
            result = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(result["ok"])
            self.assertEqual(result["last_attempt_rpc_count"], 0)
            self.assertEqual(result["fetched_at"], stamp)
            self.assertEqual(result["limits"], saved["limits"])
            self.assertGreater(result["next_attempt_at"], 0)

    def test_rotation_pagination_and_failure_render(self):
        now = datetime(2026, 10, 15, tzinfo=TZ)
        with tempfile.TemporaryDirectory() as tmp:
            quota = {"provider": "codex", "fetched_at": now.isoformat(), "limits": [{"bucket": "codex", "window_minutes": 10080, "percent": 2}]*5}
            upright, rotated = Path(tmp, "upright.png"), Path(tmp, "rotated.png")
            render(quota, {}, {}, now, upright, rotate=False)
            render(quota, {}, {}, now, rotated)
            with Image.open(upright) as a, Image.open(rotated) as b:
                self.assertEqual(a.size, (1072, 1448))
                self.assertEqual(a.mode, "L")
                self.assertIsNone(ImageChops.difference(a.rotate(180), b).getbbox())
            render({}, {}, {}, now, upright)

    def test_force_recovers_during_backoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "limits.json")
            path.write_text(json.dumps({"provider": "codex", "ok": False,
                                        "failures": 4, "last_error_code": "codex_rpc_-32603",
                                        "next_attempt_at": 9999999999}), encoding="utf-8")
            with (
                patch.object(fetch_gpt_limits, "OUT_FILE", path),
                patch.object(fetch_gpt_limits, "LOG_FILE", Path(tmp, "limits.log")),
                patch.object(fetch_gpt_limits, "CodexClient") as client,
            ):
                rpc = client.return_value.__enter__.return_value.call
                rpc.return_value = {"rateLimits": {"primary": {"usedPercent": 0, "windowDurationMins": 10080}}}
                before = path.read_bytes()
                self.assertEqual(fetch_gpt_limits.refresh_quota(), 0)
                client.assert_not_called()
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(fetch_gpt_limits.refresh_quota(force=True), 0)
                client.assert_called_once()
                rpc.assert_called_once_with("account/rateLimits/read")
            result = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(result["ok"])
            self.assertEqual(result["limits"][0]["percent"], 0)
            self.assertEqual(result["last_attempt_rpc_count"], 1)
            self.assertNotIn("failures", result)
            self.assertNotIn("last_error_code", result)
            self.assertLess(result["next_attempt_at"], 9999999999)

    def test_error_logging_keeps_only_safe_codes(self):
        self.assertEqual(fetch_gpt_limits.error_code(RuntimeError("codex_rpc_-32603")), "codex_rpc_-32603")
        self.assertEqual(fetch_gpt_limits.error_code(RuntimeError("codex_disconnected")), "codex_disconnected")
        self.assertEqual(fetch_gpt_limits.error_code(RuntimeError("Bearer private-value")), "RuntimeError")
        with tempfile.TemporaryDirectory() as tmp:
            path, log = Path(tmp, "limits.json"), Path(tmp, "logs/limits.log")
            with patch.object(fetch_gpt_limits, "OUT_FILE", path), patch.object(fetch_gpt_limits, "LOG_FILE", log), patch.object(fetch_gpt_limits, "CodexClient", side_effect=RuntimeError("codex_rpc_-32603")):
                fetch_gpt_limits.refresh_quota()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["last_error_code"], "codex_rpc_-32603")
            self.assertIn("codex_rpc_-32603 retry_at=", log.read_text(encoding="utf-8"))

    def test_non_network_rpc_failure_keeps_exponential_backoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "limits.json")
            with (
                patch.object(fetch_gpt_limits, "OUT_FILE", path),
                patch.object(fetch_gpt_limits, "LOG_FILE", Path(tmp, "limits.log")),
                patch.object(fetch_gpt_limits, "CodexClient") as client,
                patch.object(fetch_gpt_limits.time, "time", return_value=1000) as clock,
            ):
                rpc = client.return_value.__enter__.return_value.call
                rpc.side_effect = RuntimeError("codex_rpc_-32603")
                for failures, delay in enumerate((300, 600, 1200, 1800, 1800), start=1):
                    self.assertEqual(fetch_gpt_limits.refresh_quota(), 1)
                    result = json.loads(path.read_text(encoding="utf-8"))
                    self.assertEqual(result["last_attempt_rpc_count"], 1)
                    self.assertEqual(result["failures"], failures)
                    self.assertEqual(result["last_error_code"], "codex_rpc_-32603")
                    self.assertEqual(result["next_attempt_at"], clock.return_value + delay)
                    self.assertEqual(rpc.call_count, failures)
                    clock.return_value = result["next_attempt_at"]

    def test_transient_network_failure_retries_before_backoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "limits.json")
            with (
                patch.object(fetch_gpt_limits, "OUT_FILE", path),
                patch.object(fetch_gpt_limits, "LOG_FILE", Path(tmp, "limits.log")),
                patch.object(fetch_gpt_limits, "CodexClient") as client,
            ):
                rpc = client.return_value.__enter__.return_value.call
                rpc.side_effect = [RuntimeError("codex_network_error"), {"rateLimits": {"primary": {"usedPercent": 66}}}]
                self.assertEqual(fetch_gpt_limits.refresh_quota(), 0)
            self.assertEqual(rpc.call_count, 2)
            result = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(result["ok"])
            self.assertEqual(result["last_attempt_rpc_count"], 2)

    def test_consecutive_network_failures_back_off_with_cached_quota(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, log = Path(tmp, "limits.json"), Path(tmp, "logs/limits.log")
            stamp = "2026-10-14T14:00:00+00:00"
            limits = [{"bucket": "codex", "percent": 23, "window_minutes": 10080}]
            path.write_text(json.dumps({"provider": "codex", "fetched_at": stamp, "limits": limits}))
            with (
                patch.object(fetch_gpt_limits, "OUT_FILE", path),
                patch.object(fetch_gpt_limits, "LOG_FILE", log),
                patch.object(fetch_gpt_limits, "CodexClient") as client,
                patch.object(fetch_gpt_limits.time, "time", return_value=1000) as clock,
            ):
                rpc = client.return_value.__enter__.return_value.call
                rpc.side_effect = RuntimeError("codex_network_error")
                for failures, delay in enumerate((300, 600, 1200, 1800, 1800), start=1):
                    self.assertEqual(fetch_gpt_limits.refresh_quota(), 1)
                    snapshot = path.read_bytes()
                    result = json.loads(snapshot)
                    self.assertFalse(result["ok"])
                    self.assertEqual(result["last_error_code"], "codex_network_error")
                    self.assertEqual(result["failures"], failures)
                    self.assertEqual(result["fetched_at"], stamp)
                    self.assertEqual(result["limits"], limits)
                    self.assertEqual(result["last_attempt_rpc_count"], 2)
                    self.assertEqual(result["next_attempt_at"], clock.return_value + delay)
                    clock.return_value = result["next_attempt_at"] - 1
                    self.assertEqual(fetch_gpt_limits.refresh_quota(), 0)
                    self.assertEqual(path.read_bytes(), snapshot)
                    self.assertEqual(rpc.call_count, failures * 2)
                    clock.return_value = result["next_attempt_at"]

    def test_unusable_quota_response_preserves_last_good_snapshot(self):
        for bucket in (None, {"primary": {"windowDurationMins": 10080}}):
            with self.subTest(bucket=bucket), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp, "limits.json")
                saved = {"provider": "codex", "fetched_at": "2026-10-14T14:00:00+00:00",
                         "limits": [{"percent": 5, "window_minutes": 10080}]}
                path.write_text(json.dumps(saved), encoding="utf-8")
                with (
                    patch.object(fetch_gpt_limits, "OUT_FILE", path),
                    patch.object(fetch_gpt_limits, "LOG_FILE", Path(tmp, "limits.log")),
                    patch.object(fetch_gpt_limits, "CodexClient") as client,
                ):
                    rpc = client.return_value.__enter__.return_value.call
                    rpc.return_value = {"rateLimits": bucket}
                    self.assertEqual(fetch_gpt_limits.refresh_quota(), 1)
                    rpc.assert_called_once_with("account/rateLimits/read")
                result = json.loads(path.read_text(encoding="utf-8"))
                self.assertFalse(result["ok"])
                self.assertEqual(result["last_error_code"], "codex_no_usable_limits")
                self.assertEqual(result["last_attempt_rpc_count"], 1)
                self.assertEqual(result["limits"], saved["limits"])
                self.assertEqual(result["fetched_at"], saved["fetched_at"])


if __name__ == "__main__":
    unittest.main()
