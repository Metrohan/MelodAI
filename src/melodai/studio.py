import argparse
import hashlib
import json
import re
import sqlite3
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from threading import BoundedSemaphore

from melodai.generation import generate_candidates
from melodai.intent import parse_prompt
from melodai.library import Library, StoredCandidate
from melodai.library_cli import default_database
from melodai.midi import encode_midi
from melodai.score import KEYS, PROGRAMS, SCALES, TICKS_PER_BEAT

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/studio.css": ("studio.css", "text/css; charset=utf-8"),
}
BATCH_PATH = re.compile(r"/api/batches/([0-9a-f]{64})(?:/midi/([1-8]))?")


DEMO_PROMPT = "Calm piano and violin in A minor at 90 BPM for 4 bars"


def sample_candidates(request) -> tuple[StoredCandidate, ...]:
    return tuple(
        StoredCandidate(
            number,
            candidate.score,
            candidate.engine,
            candidate.seed,
            hashlib.sha256(encode_midi(candidate.score)).hexdigest(),
        )
        for number, candidate in enumerate(generate_candidates(request), start=1)
    )


def demo_batch() -> dict:
    request = parse_prompt(DEMO_PROMPT, seed=42)
    return {
        "batch": None,
        "request": asdict(request),
        "candidates": [asdict(candidate) for candidate in sample_candidates(request)],
        "ranking": {"feedback": {"decisive": 0}, "candidates": []},
    }


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, library: Library):
        super().__init__(("127.0.0.1", port), StudioHandler)
        self.library = library
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.generating = BoundedSemaphore(1)


class StudioHandler(BaseHTTPRequestHandler):
    server: StudioServer

    def setup(self) -> None:
        self.request.settimeout(5)
        super().setup()

    def log_message(self, format, *args) -> None:
        # Requests can contain local composition identifiers.
        pass

    def send_bytes(self, status: int, category: str, content: bytes, **headers: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", category)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, content: object, status: int = HTTPStatus.OK) -> None:
        self.send_bytes(status, "application/json", json.dumps(content).encode())

    def authorized(self, *, write: bool = False) -> bool:
        if self.headers.get_all("Host") != [self.server.host] or (
            write and self.headers.get_all("Origin") != [self.server.origin]
        ):
            self.send_json({"error": "Open the studio using its local address."}, 403)
            return False
        return True

    def batch_view(self, batch: str) -> dict:
        library = self.server.library
        return {**library.get_batch(batch), "ranking": library.rank(batch)}

    def do_GET(self) -> None:
        if not self.authorized():
            return
        if self.path in STATIC:
            path, media = STATIC[self.path]
            content = files("melodai").joinpath("web", path).read_bytes()
            self.send_bytes(200, media, content)
            return
        if self.path == "/api/config":
            self.send_json(
                {
                    "keys": list(KEYS),
                    "scales": list(SCALES),
                    "instruments": list(PROGRAMS),
                    "ppq": TICKS_PER_BEAT,
                }
            )
            return
        if self.path == "/api/demo":
            self.send_json(demo_batch())
            return
        if self.path == "/api/history":
            self.send_json(self.server.library.history())
            return
        match = BATCH_PATH.fullmatch(self.path)
        if match is None:
            self.send_json({"error": "Page not found."}, 404)
            return
        batch, candidate = match.groups()
        try:
            if candidate is None:
                self.send_json(self.batch_view(batch))
                return
            data, _ = self.server.library.midi_bytes(batch, int(candidate))
        except ValueError as error:
            self.send_json({"error": str(error)}, 404)
            return
        filename = f"melodai-{batch[:8]}-{candidate}.mid"
        self.send_bytes(
            200,
            "audio/midi",
            data,
            **{
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )

    def do_POST(self) -> None:
        if not self.authorized(write=True):
            return
        if self.path not in ("/api/generate", "/api/vote"):
            self.send_json({"error": "Page not found."}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json({"error": "Expected JSON."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                self.send_json({"error": "Request size must be between 1 and 4096 bytes."}, 413)
                return
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            if self.path == "/api/vote":
                batch = data["batch"]
                if not isinstance(batch, str) or re.fullmatch(r"[0-9a-f]{64}", batch) is None:
                    raise ValueError("Invalid batch identifier.")
                recorded = self.server.library.submit(batch, data["a"], data["b"], data["outcome"])
                self.send_json({"recorded": recorded, **self.batch_view(batch)})
                return
            if not self.server.generating.acquire(blocking=False):
                self.send_json({"error": "Another generation is already running."}, 429)
                return
            try:
                batch = self.generate(data)
            finally:
                self.server.generating.release()
            self.send_json(self.batch_view(batch), 201)
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as error:
            self.send_json({"error": str(error) or "Invalid request."}, 400)
        except sqlite3.Error:
            self.send_json({"error": "Could not access the local library."}, 503)

    def generate(self, data: dict) -> str:
        instruments = data.get("instruments")
        seed = data.get("seed", "0")
        if not isinstance(seed, str) or re.fullmatch(r"[0-9]{1,20}", seed) is None:
            raise ValueError("Seed must be a whole number from 0 to 18446744073709551615.")
        request = parse_prompt(
            data["prompt"],
            bpm=data.get("bpm"),
            tonic=data.get("tonic"),
            scale=data.get("scale"),
            bars=data.get("bars"),
            instruments=tuple(instruments) if instruments else None,
            seed=int(seed),
        )
        return self.server.library.store_batch(request, sample_candidates(request))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open the local MelodAI Studio.")
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--db", type=Path, default=default_database())
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        with StudioServer(args.port, Library(args.db)) as server:
            print(f"MelodAI Studio · {server.origin}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(2, f"melodai-studio: {error}\n")
    return 0
