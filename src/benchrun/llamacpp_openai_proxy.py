from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import urljoin

from benchrun.llamacpp_compat import convert_llamacpp_completion_logprobs


class LlamaCppCompatHandler(BaseHTTPRequestHandler):
    upstream: str = "http://127.0.0.1:8010"
    timeout_seconds: float = 120.0

    def do_GET(self) -> None:  # noqa: N802 - stdlib callback name
        self._proxy()

    def do_POST(self) -> None:  # noqa: N802 - stdlib callback name
        self._proxy(convert_completions=self.path.rstrip("/") == "/v1/completions")

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _proxy(self, *, convert_completions: bool = False) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", "0") or "0"))
        upstream_url = urljoin(self.upstream.rstrip("/") + "/", self.path.lstrip("/"))
        headers = {"Content-Type": self.headers.get("Content-Type", "application/json")}
        if auth := self.headers.get("Authorization"):
            headers["Authorization"] = auth
        request = Request(upstream_url, data=body or None, headers=headers, method=self.command)
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                response_body = response.read()
                status = response.status
                content_type = response.headers.get("Content-Type", "application/json")
        except HTTPError as exc:
            response_body = exc.read()
            status = exc.code
            content_type = exc.headers.get("Content-Type", "application/json")

        if convert_completions and response_body and "json" in content_type:
            payload = json.loads(response_body.decode("utf-8"))
            response_body = json.dumps(convert_llamacpp_completion_logprobs(payload)).encode("utf-8")
            content_type = "application/json"

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)


def serve(*, upstream: str, host: str, port: int, timeout_seconds: float = 120.0) -> None:
    handler = type(
        "ConfiguredLlamaCppCompatHandler",
        (LlamaCppCompatHandler,),
        {"upstream": upstream, "timeout_seconds": timeout_seconds},
    )
    server = ThreadingHTTPServer((host, port), handler)
    print(f"llama.cpp OpenAI compatibility proxy listening on http://{host}:{port}", flush=True)
    print(f"upstream: {upstream}", flush=True)
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="llama.cpp OpenAI compatibility proxy")
    parser.add_argument("--upstream", default="http://127.0.0.1:8010")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8011)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()
    serve(upstream=args.upstream, host=args.host, port=args.port, timeout_seconds=args.timeout)


if __name__ == "__main__":
    main()
