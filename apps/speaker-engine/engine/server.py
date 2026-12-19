"""The engine's HTTP face: ``GET /status`` and ``POST /analyze`` over the standard library (no web framework to carry).

Run it with ``python -m engine.server``. Settings are environment variables: ``MEDIA_ROOT`` (default ``/media``),
``SPEAKER_PIPELINE_DIR`` (default ``/models/pyannote``, a folder with ``config.yaml``), ``SPEAKER_ENGINE_PORT`` (8765),
``SPEAKER_FACE_DIR`` (default ``/models/faces``, the two face models), ``SPEAKER_THREADS``, ``SPEAKER_MIN_SPEAKERS``,
``SPEAKER_MAX_SPEAKERS``. It has no login: it belongs on the compose network
only and is never published to the host.
"""

from __future__ import annotations

import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .runner import AnalysisError, Engine

MAX_BODY = 4 * 1024 * 1024


def make_handler(engine: Engine) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - the library's own name
            logging.info("%s %s", self.command, self.path.split("?", 1)[0])

        def _send(self, code: int, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0] == "/status":
                self._send(200, engine.status())
            else:
                self._send(404, {"error": "No such route."})

        def do_POST(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0] != "/analyze":
                self._send(404, {"error": "No such route."})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self._send(400, {"error": "The request body is missing or too large."})
                return
            try:
                body = json.loads(self.rfile.read(length) or b"null")
            except ValueError:
                self._send(400, {"error": "The request is not JSON."})
                return
            try:
                self._send(200, engine.analyze(body))
            except AnalysisError as exc:
                self._send(400, {"error": str(exc)})
            except Exception:  # noqa: BLE001 - the worker gets a sentence, the log gets the trace
                logging.exception("analysis failed")
                self._send(500, {"error": "The engine failed while analyzing the file; see its log."})

    return Handler


def main() -> None:
    from .diarizer import PyannoteDiarizer
    from .faces import reader_from_environment

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    engine = Engine(
        PyannoteDiarizer(os.environ.get("SPEAKER_PIPELINE_DIR", "/models/pyannote")),
        media_root=os.environ.get("MEDIA_ROOT", "/media"),
        faces=reader_from_environment(),
    )
    port = int(os.environ.get("SPEAKER_ENGINE_PORT", "8765"))
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(engine))
    logging.info("speaker engine on :%s", port)
    server.serve_forever()


if __name__ == "__main__":
    main()
