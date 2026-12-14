"""Generate a Kindle dashboard, refresh local data, or serve a single frame."""
import argparse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import time
from urllib.request import urlopen

from codex_source import DATA_DIR, load_json, save_json
from codex_usage_stats import TZ, aggregate, collect, tokens
from fetch_gpt_limits import OUT_FILE as QUOTA_FILE, normalize, refresh_quota
from fonts import install_fonts
from render_gpt import render

DEFAULT_IMAGE = DATA_DIR / "dashboard.png"
DEFAULT_POEM = {"content": "空山新雨后，天气晚来秋。", "author": "王维", "origin": "山居秋暝"}
POEM_URL = "https://v1.jinrishici.com/all.json"


def demo(output_dir):
    now = datetime(2026, 1, 2, 9, 41, tzinfo=TZ)
    quota = normalize({"rateLimits": {
        "primary": {"usedPercent": 37, "windowDurationMins": 300,
                    "resetsAt": int((now + timedelta(hours=2, minutes=14)).timestamp())},
        "secondary": {"usedPercent": 58, "windowDurationMins": 10080,
                      "resetsAt": int((now + timedelta(days=3, hours=6)).timestamp())},
    }})
    quota["fetched_at"] = (now - timedelta(minutes=2)).isoformat()
    events = []
    for ago, inputs, outputs, cached in (
        (timedelta(hours=1), 310_000, 21_000, 249_000),
        (timedelta(hours=7), 2_010_000, 59_000, 1_581_000),
        (timedelta(days=3), 11_800_000, 400_000, 9_000_000),
        (timedelta(days=21), 86_000_000, 2_000_000, 62_000_000),
    ):
        events.append((now - ago, "example", tokens({
            "input_tokens": inputs, "output_tokens": outputs, "cached_input_tokens": cached,
        })))
    usage = aggregate(events, now)
    render(quota, usage, DEFAULT_POEM, now, output_dir / "preview.png", rotate=False, demo=True)
    render(quota, usage, DEFAULT_POEM, now, output_dir / "dashboard.png", demo=True)


def online_poem(cache_path):
    previous = load_json(cache_path, DEFAULT_POEM)
    if cache_path.exists() and time.time() - cache_path.stat().st_mtime < 300:
        return previous
    try:
        with urlopen(POEM_URL, timeout=10) as response:
            data = json.loads(response.read(65_536))
        if isinstance(data, dict):
            fields = (data.get(key) for key in ("content", "author", "origin"))
            content, author, origin = (value.strip() if isinstance(value, str) else "" for value in fields)
            if content:
                poem = dict(content=content, author=author, origin=origin)
                save_json(cache_path, poem)
                return poem
    except (OSError, ValueError):
        pass
    return previous


def refresh(args):
    quota_failed = refresh_quota() if args.quota else 0
    quota = load_json(QUOTA_FILE) if args.quota else {}
    events = collect(args.sessions, cache_path=DATA_DIR / "session-cache.json")[0] if args.sessions else None
    now = datetime.now(TZ)
    usage = aggregate(events, now) if events is not None else {}
    poem = online_poem(DATA_DIR / "poem.json") if args.online_poem else DEFAULT_POEM
    path = render(quota, usage, poem, now, DEFAULT_IMAGE, rotate=not args.upright)
    print(f"已生成 {path}", flush=True)
    return quota_failed


class FrameRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_frame()

    def do_HEAD(self):
        self.send_frame(send_body=False)

    def send_frame(self, send_body=True):
        if self.path.split("?", 1)[0] != "/dashboard.png":
            self.send_error(404)
            return
        try:
            frame = self.server.image_path.read_bytes()
        except OSError:
            self.send_error(503, "Dashboard image unavailable")
            return
        if not frame.startswith(b"\x89PNG\r\n\x1a\n"):
            self.send_error(503, "Dashboard image unavailable")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(frame)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self.wfile.write(frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fonts", help="从官方仓库下载并校验中文字体")
    demo_parser = commands.add_parser("demo", help="仅用合成数据生成两张图片")
    demo_parser.add_argument("--output-dir", type=Path, default=DATA_DIR / "demo")
    refresh_parser = commands.add_parser("refresh", help="更新主机端看板")
    refresh_parser.add_argument("--quota", action="store_true", help="通过 Codex CLI 读取已登录账户的额度")
    refresh_parser.add_argument("--sessions", type=Path, help="显式指定本机 Codex 会话目录")
    refresh_parser.add_argument("--online-poem", action="store_true", help="从今日诗词旧版接口拉取诗句")
    refresh_parser.add_argument("--upright", action="store_true", help="输出正向图片")
    refresh_parser.add_argument("--watch", action="store_true", help="每分钟刷新一次，直至 Ctrl+C")
    serve_parser = commands.add_parser("serve", help="仅通过 HTTP 提供一张 PNG")
    serve_parser.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    serve_parser.add_argument("--bind", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    if args.command == "fonts":
        install_fonts()
    elif args.command == "demo":
        demo(args.output_dir)
        print(f"已生成 {args.output_dir / 'preview.png'} 和 {args.output_dir / 'dashboard.png'}")
    elif args.command == "refresh":
        if args.sessions is not None and not args.sessions.is_dir():
            parser.error("--sessions 必须指向已存在的会话目录")
        while True:
            started = time.monotonic()
            status = refresh(args)
            if not args.watch:
                return status
            time.sleep(max(0, 60 - (time.monotonic() - started)))
    else:
        with ThreadingHTTPServer((args.bind, args.port), FrameRequestHandler) as server:
            server.image_path = args.image
            print(f"监听 {args.bind}:{server.server_port}  /dashboard.png", flush=True)
            server.serve_forever()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"{exc}", file=sys.stderr)
        raise SystemExit(1) from None
    except KeyboardInterrupt:
        raise SystemExit(0) from None
