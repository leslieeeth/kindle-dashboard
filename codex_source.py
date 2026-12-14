"""Read-only Codex app-server client. Credentials stay managed by Codex."""
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def load_json(path, default=None):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(value, dict):
            return value
    except (OSError, ValueError):
        pass
    return {} if default is None else default


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def find_codex():
    executable = shutil.which("codex")
    if executable:
        return executable
    raise RuntimeError("codex_not_found")


class CodexClient:
    def __enter__(self):
        self.proc = subprocess.Popen(
            [find_codex(), "app-server", "--listen", "stdio://"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", creationflags=CREATE_NO_WINDOW,
        )
        self.messages = queue.Queue()
        self.sequence = 0
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.call("initialize", {"clientInfo": {"name": "kindle_dashboard", "version": "2.0"}})
            self._send({"method": "initialized"})
        except Exception:
            self.__exit__(None, None, None)
            raise
        return self

    def _read(self):
        for line in self.proc.stdout:
            try:
                self.messages.put(json.loads(line))
            except ValueError:
                continue
        self.messages.put(None)

    def _send(self, message):
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def call(self, method, params=None):
        self.sequence += 1
        request_id = self.sequence
        message = {"id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        self._send(message)
        deadline = time.monotonic() + 25
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("codex_timeout")
            try:
                response = self.messages.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError("codex_timeout") from None
            if response is None:
                raise RuntimeError("codex_disconnected")
            if not isinstance(response, dict) or response.get("id") != request_id:
                continue
            if "error" in response:
                # Keep the useful failure category without exposing the URL or
                # arbitrary server error text to logs.
                if "error sending request for url" in response["error"].get("message", ""):
                    raise RuntimeError("codex_network_error")
                raise RuntimeError(f"codex_rpc_{response['error'].get('code', 'error')}")
            return response["result"]

    def __exit__(self, *_):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdin.close()
        self.proc.stdout.close()
