"""Environment-only M6 bridge; the SDK/recorded runners own requests and retries.

This transport performs no networking. A tool operator delivers each paused
request with curl after pilot_live.py has created its durable dispatch marker.
"""

import json
import os
from pathlib import Path
import time

import httpx


class CurlToolTransport(httpx.BaseTransport):
    def __init__(self, root, wait_seconds=300.0):
        self.root, self.wait_seconds = Path(root), wait_seconds
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.sequence = max((int(p.name.removeprefix("request-"))
                             for p in self.root.glob("request-*") if p.is_dir()), default=0)
        if (self.root / "pending.json").exists():
            raise ValueError("inspect the previous pending bridge request before resuming")

    def handle_request(self, request):
        if str(request.url) != "https://openrouter.ai/api/v1/chat/completions" or request.method != "POST":
            raise ValueError("pilot transport accepts only the fixed OpenRouter chat endpoint")
        self.sequence += 1
        directory = self.root / f"request-{self.sequence:03d}"
        directory.mkdir(mode=0o700)
        (directory / "request.json").write_bytes(request.content)
        lines = []
        for name, value in request.headers.multi_items():
            if any(c in name + value for c in ("\n", "\r")):
                raise ValueError("invalid HTTP header")
            escaped = (name + ": " + value).replace("\\", "\\\\").replace('"', '\\"')
            lines.append('header = "' + escaped + '"')
        config_path = directory / "headers.cfg"
        fd = os.open(config_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write("\n".join(lines) + "\n")
        pending, staging = self.root / "pending.json", self.root / "pending.tmp"
        staging.write_text(json.dumps({"sequence": self.sequence, "directory": str(directory)}))
        staging.rename(pending)
        began = time.monotonic()
        print(f"Awaiting recorded pilot curl dispatch {self.sequence}", flush=True)
        try:
            ready = directory / "ready.json"
            while not ready.exists():
                if time.monotonic() - began > self.wait_seconds:
                    raise httpx.ReadTimeout("pilot bridge timed out; inspect billing before resuming", request=request)
                time.sleep(0.1)
            metadata = json.loads(ready.read_text())
            if metadata["curl_exit"]:
                raise httpx.ConnectError("curl failed; inspect saved dispatch/billing evidence", request=request)
            raw_headers = (directory / "response.headers").read_bytes().replace(b"\r\n", b"\n")
            blocks = [block for block in raw_headers.split(b"\n\n") if block.startswith(b"HTTP/")]
            final = blocks[-1].split(b"\n")
            status = int(final[0].split()[1])
            headers = [(name.decode("ascii"), value.lstrip().decode("latin-1"))
                       for line in final[1:] if b":" in line for name, value in [line.split(b":", 1)]]
            return httpx.Response(status, headers=headers, content=(directory / "response.json").read_bytes(), request=request)
        finally:
            config_path.unlink(missing_ok=True)
            pending.unlink(missing_ok=True)
