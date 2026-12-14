import hashlib
import json
from http.client import HTTPConnection
from threading import Thread

import pytest

from melodai.library import Library
from melodai.studio import StudioServer


@pytest.fixture
def studio(tmp_path):
    with StudioServer(0, Library(tmp_path / "feedback.sqlite3")) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def request(studio, path, payload=None, *, origin=None, host=None):
    headers = {}
    if host is not None:
        headers["Host"] = host
    method = "GET"
    data = None
    if payload is not None:
        method = "POST"
        data = json.dumps(payload)
        headers.update(
            {
                "Origin": origin if origin is not None else studio.origin,
                "Content-Type": "application/json",
            }
        )
    conn = HTTPConnection("127.0.0.1", studio.server_port, timeout=5)
    try:
        conn.request(method, path, body=data, headers=headers)
        response = conn.getresponse()
        contents = response.read()
        if response.getheader("content-type") == "application/json":
            contents = json.loads(contents)
        return response.status, contents
    finally:
        conn.close()


def test_static_preview_is_working_and_does_not_write_history(studio):
    status, contents = request(studio, "/")
    assert status == 200 and b"Piano roll" in contents
    assert request(studio, "/app.js")[0] == 200
    assert request(studio, "/studio.css")[0] == 200
    status, preview = request(studio, "/api/demo")
    assert status == 200 and preview["batch"] is None and len(preview["candidates"]) == 4
    assert request(studio, "/api/history") == (200, [])


def test_generate_vote_download_and_reopen(studio):
    status, batch = request(
        studio, "/api/generate", {"prompt": "piano and violin in A minor at 90 bpm", "seed": "42"}
    )
    assert status == 201 and len(batch["candidates"]) == 4
    base = f"/api/batches/{batch['batch']}"
    assert request(studio, base)[1]["request"]["bpm"] == 90
    status, midi = request(studio, f"{base}/midi/2")
    assert (
        status == 200
        and hashlib.sha256(midi).hexdigest() == (batch["candidates"][1]["midi_sha256"])
    )
    vote = {"batch": batch["batch"], "a": 1, "b": 2, "outcome": "b"}
    response = request(studio, "/api/vote", vote)
    assert response[0] == 200 and response[1]["recorded"]
    assert not request(studio, "/api/vote", vote)[1]["recorded"]
    order = [row["candidate"] for row in request(studio, base)[1]["ranking"]["candidates"]]
    assert order.index(2) < order.index(1)


def test_loopback_checks_and_invalid_inputs(studio):
    assert request(studio, "/api/history", host="other.invalid")[0] == 403
    assert (
        request(studio, "/api/generate", {"prompt": "piano"}, origin="https://other.invalid")[0]
        == 403
    )
    assert request(studio, "/api/generate", {"prompt": "piano", "bpm": 400})[0] == 400
    assert request(studio, "/api/generate", {"prompt": "piano", "seed": "-1"})[0] == 400
    assert request(studio, "/api/generate", {"prompt": "x" * 5000})[0] == 413
    assert request(studio, "/api/history") == (200, [])
