"""Standard library web server and JSON API. No web framework required.

Endpoints
  GET  /              bilingual single page app
  GET  /api/health    {"status": "ok"}
  GET  /api/sample    analysis of the labelled synthetic sample
  POST /api/analyze   {"filename": "...", "content_base64": "..."}
  POST /api/ask       {"filename": "...", "content_base64": "...", "question": "..."}
                      or {"sample": true, "question": "..."}
  POST /api/report    same body as analyze plus {"lang": "en"|"ar", "format": "html"|"md"}
"""
from __future__ import annotations

import base64
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .analyzer import analyze, answer_question, load_table
from .report import html_report, markdown_report
from .sample_data import make_sample

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
MAX_BODY = 12 * 1024 * 1024  # 12 MB upload guard


def _df_from_body(body: dict):
    if body.get("sample"):
        return make_sample(), "sample_sales_synthetic.csv"
    filename = str(body.get("filename", "data.csv"))
    raw = base64.b64decode(body.get("content_base64", ""), validate=False)
    if not raw:
        raise ValueError("Empty file")
    return load_table(filename, raw), filename


class Handler(BaseHTTPRequestHandler):
    server_version = "AIDataAnalyst/1.0"

    def log_message(self, *args):  # keep console clean
        pass

    def _send(self, code, payload, content_type="application/json; charset=utf-8"):
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        elif isinstance(payload, str):
            payload = payload.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/health":
            return self._send(200, {"status": "ok", "service": "ai-data-analyst-platform", "developer": "Abdalmahmoud Adil Alnoor Suliman"})
        if path == "/api/sample":
            return self._send(200, analyze(make_sample(), "sample_sales_synthetic.csv"))
        name = "index.html" if path in ("/", "") else path.lstrip("/")
        target = (WEB_DIR / name).resolve()
        if WEB_DIR.resolve() not in target.parents and target != WEB_DIR.resolve():
            return self._send(403, {"error": "Forbidden"})
        if not target.is_file():
            return self._send(404, {"error": "Not found"})
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return self._send(200, target.read_bytes(), ctype + "; charset=utf-8")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            return self._send(413, {"error": "File too large. Limit is about 9 MB."})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
            df, filename = _df_from_body(body)
            if self.path == "/api/analyze":
                return self._send(200, analyze(df, filename))
            if self.path == "/api/ask":
                return self._send(200, answer_question(df, str(body.get("question", ""))))
            if self.path == "/api/report":
                result = analyze(df, filename)
                lang = "ar" if body.get("lang") == "ar" else "en"
                if body.get("format") == "md":
                    return self._send(200, markdown_report(result, lang),
                                      "text/markdown; charset=utf-8")
                return self._send(200, html_report(result, lang),
                                  "text/html; charset=utf-8")
            return self._send(404, {"error": "Unknown endpoint"})
        except Exception as exc:  # surface a clean message, never a stack trace
            return self._send(400, {"error": str(exc)})


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"AI Data Analyst Platform running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
