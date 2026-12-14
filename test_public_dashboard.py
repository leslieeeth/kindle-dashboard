from datetime import datetime
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PIL import Image

import dashboard


class PublicDashboardTests(unittest.TestCase):
    def test_demo_uses_only_synthetic_data(self):
        with TemporaryDirectory() as tmp, patch.object(dashboard, "refresh_quota") as quota, \
                patch.object(dashboard, "collect") as sessions, patch.object(dashboard, "urlopen") as network:
            output = Path(tmp)
            dashboard.demo(output)
            quota.assert_not_called()
            sessions.assert_not_called()
            network.assert_not_called()
            with Image.open(output / "preview.png") as preview, Image.open(output / "dashboard.png") as rotated:
                self.assertEqual(preview.size, (1072, 1448))
                self.assertEqual((preview.format, preview.mode, preview.info), ("PNG", "L", {}))
                self.assertEqual(preview.rotate(180).tobytes(), rotated.tobytes())

    def test_http_serves_only_current_png(self):
        with TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), dashboard.FrameRequestHandler) as server:
            image = Path(tmp, "dashboard.png")
            other = Path(tmp, "other.json")
            other.write_text("{}", encoding="utf-8")
            server.image_path = image
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                with self.assertRaises(HTTPError) as unavailable:
                    urlopen(base + "/dashboard.png", timeout=2)
                self.assertEqual(unavailable.exception.code, 503)
                unavailable.exception.close()
                for shade in (100, 200):
                    Image.new("L", (10, 10), shade).save(image)
                    with urlopen(base + "/dashboard.png", timeout=2) as response:
                        self.assertEqual(response.headers["Content-Type"], "image/png")
                        self.assertEqual(response.headers["Cache-Control"], "no-store")
                        self.assertEqual(response.read(), image.read_bytes())
                with urlopen(Request(base + "/dashboard.png", method="HEAD"), timeout=2) as response:
                    self.assertEqual(int(response.headers["Content-Length"]), image.stat().st_size)
                    self.assertEqual(response.read(), b"")
                with self.assertRaises(HTTPError) as denied:
                    urlopen(base + "/other.json", timeout=2)
                self.assertEqual(denied.exception.code, 404)
                denied.exception.close()
            finally:
                server.shutdown()
                thread.join()

    def test_poetry_cache_and_fallback(self):
        with TemporaryDirectory() as tmp, patch.object(dashboard, "urlopen") as network:
            path = Path(tmp, "poem.json")
            network.side_effect = OSError
            self.assertEqual(dashboard.online_poem(path), dashboard.DEFAULT_POEM)
            network.side_effect = None
            network.return_value = BytesIO(b'{"content":"a verse", "author":"example", "origin":"sample"}')
            poem = dashboard.online_poem(path)
            network.reset_mock()
            self.assertEqual(dashboard.online_poem(path), poem)
            network.assert_not_called()
