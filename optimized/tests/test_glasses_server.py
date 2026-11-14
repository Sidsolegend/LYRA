"""
test_glasses_server.py — the glasses' vision server (glasses/server/vision_server.py).

Runs the Flask app in-process. No network and no API key: the model call is
exercised against a stand-in client that records the request it was given.
"""

import io
import json
import os
import shutil
import sys
import types
import wave

import pytest

pytest.importorskip("flask")
pytest.importorskip("anthropic")

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..", "glasses", "server")))

import vision_server as vs  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 3000 + b"\xff\xd9"      # only the magic bytes matter here
HAS_SPEECH = bool(shutil.which("say") or shutil.which("espeak-ng"))


@pytest.fixture
def client():
    vs.backend = vs.Backend("echo")
    return vs.app.test_client()


def test_health(client):
    r = client.get("/health").get_json()
    assert r["ok"] and r["backend"] == "echo"


def test_identify_returns_text_header(client):
    r = client.post("/identify?audio=0", data=JPEG)
    assert r.status_code == 200
    assert r.headers["X-Text"] == "Got 2 kB photo"
    assert r.data == b""


@pytest.mark.skipif(not HAS_SPEECH, reason="no speech engine on this machine")
def test_identify_returns_plain_wav(client):
    r = client.post("/identify", data=JPEG)
    assert r.data[:4] == b"RIFF" and r.data[8:16] == b"WAVEfmt " and r.data[36:40] == b"data"
    with wave.open(io.BytesIO(r.data)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        assert w.getnframes() > 1000


def test_rejects_non_jpeg(client):
    assert client.post("/identify", data=b"hello").status_code == 400


def test_rejects_huge_photo(client):
    assert client.post("/identify", data=b"\xff\xd8" + b"\x00" * (vs.MAX_JPEG + 1)).status_code == 413


def test_fit_show():
    assert vs.fit_show("Red mug,\n half  full") == "Red mug, half full"
    assert vs.fit_show("café ☕ menu") == "caf menu"
    long = vs.fit_show("a blue bicycle leaning against a red brick wall near a green door")
    assert len(long) <= vs.SHOW_MAX and not long.endswith(" ") and long.startswith("a blue bicycle")
    assert len(vs.fit_show("x" * 100)) == vs.SHOW_MAX


# ---- the model call, against a stand-in client -----------------------------------------
class _FakeMessages:
    def __init__(self, response):
        self.response, self.kwargs = response, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def _fake_anthropic(monkeypatch, stop_reason, text):
    import anthropic
    response = types.SimpleNamespace(stop_reason=stop_reason,
                                     content=[types.SimpleNamespace(type="text", text=text)])
    messages = _FakeMessages(response)
    fake = types.SimpleNamespace(beta=types.SimpleNamespace(messages=messages))
    monkeypatch.setattr(anthropic, "Anthropic", lambda: fake)
    return messages


def test_model_request_shape_and_answer(monkeypatch):
    monkeypatch.setattr(vs, "MODEL", "test-model")
    messages = _fake_anthropic(monkeypatch, "end_turn", json.dumps({"show": "Red mug", "say": "A red mug."}))
    assert vs.ask_model(JPEG, "What is this?") == ("Red mug", "A red mug.")
    k = messages.kwargs
    assert k["model"] == vs.MODEL
    assert k["fallbacks"] == "default" and k["betas"] == ["server-side-fallback-2026-07-01"]
    assert k["output_config"]["format"]["type"] == "json_schema"
    assert "thinking" not in k and "temperature" not in k
    image, question = k["messages"][0]["content"]
    assert image["type"] == "image" and image["source"]["media_type"] == "image/jpeg"
    assert question == {"type": "text", "text": "What is this?"}


def test_model_refusal_is_reported_not_parsed(monkeypatch):
    monkeypatch.setattr(vs, "MODEL", "test-model")
    _fake_anthropic(monkeypatch, "refusal", "")
    show, say = vs.ask_model(JPEG, "What is this?")
    assert show == "Can't answer" and say
