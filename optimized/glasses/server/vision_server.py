#!/usr/bin/env python3
"""
vision_server.py -- answers "what am I looking at?" for the LYRA glasses.

  pip install flask anthropic
  LYRA_VISION_MODEL=<model id> python3 vision_server.py
                                           a vision model looks at the photo (needs ANTHROPIC_API_KEY)
  python3 vision_server.py --backend echo  no model: answers with the photo's size (wiring test)

The glasses POST a JPEG to /identify. The reply carries both halves of the answer:
  header  X-Text   up to 40 characters for the OLED (4 lines of 12)
  body    WAV      the spoken sentence, 16 kHz mono 16-bit, or empty with ?audio=0
An optional X-Question header replaces the default question.

Photos are held in memory for the one request and never written to disk.
Run it on a laptop on the same Wi-Fi (or phone hotspot) as the glasses and give
the glasses its address:  SERVER http://<laptop ip>:8000

Speech: macOS `say`, or `espeak-ng` on Linux. Neither found: text only.
"""

import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave

from flask import Flask, Response, request

# The model id comes from the environment, not from the repo: use a vision-capable model
# from the model list in your API console.
MODEL = os.environ.get("LYRA_VISION_MODEL", "")
SHOW_MAX = 40                       # what word-wraps onto 4 lines of 12 without a cut
MAX_JPEG = 2 * 1024 * 1024

SYSTEM = (
    "You are the eyes of a person wearing camera glasses. Each photo is what they are "
    "looking at right now; answer their question about it. They read `show` on a tiny "
    "12-character-wide display and hear `say` through a small bone-conduction speaker, "
    "so both must be short and plain.\n"
    "- `show`: at most 40 characters, no line breaks, plain ASCII. The answer itself, "
    "not a sentence about the answer: \"Red mug, half full\", not \"I can see a mug\".\n"
    "- `say`: one short spoken sentence with the same answer, a little more detail allowed.\n"
    "If the photo is too dark or blurred to tell, say so in both fields rather than guess. "
    "Read out text, labels and signs when that is what the question is about."
)
DEFAULT_QUESTION = "What am I looking at?"
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"show": {"type": "string"}, "say": {"type": "string"}},
    "required": ["show", "say"],
    "additionalProperties": False,
}

app = Flask(__name__)
backend = None        # set in main()


def ask_model(jpeg, question):
    """One photo, one question -> (show, say)."""
    import anthropic
    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=2000,
            # A declined photo is retried on a fallback model inside the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
            system=SYSTEM,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                 "data": base64.standard_b64encode(jpeg).decode("ascii")}},
                    {"type": "text", "text": question},
                ],
            }],
        )
    except anthropic.AuthenticationError:
        return "No API key", "The vision server has no valid API key."
    except anthropic.RateLimitError:
        return "Busy, retry", "The vision service is busy. Try again in a moment."
    except anthropic.APIStatusError as e:
        print("  API error %s: %s" % (e.status_code, e.message), file=sys.stderr)
        return "Vision error", "The vision service returned an error."
    except anthropic.APIConnectionError:
        return "No internet", "The vision server cannot reach the internet."
    if response.stop_reason == "refusal":
        return "Can't answer", "I can't help with that one."
    if response.stop_reason == "max_tokens":
        return "Too long", "The answer was cut off. Try again."
    data = json.loads(next(b.text for b in response.content if b.type == "text"))
    return data["show"], data["say"]


def ask_echo(jpeg, question):
    """No model: proves the camera, Wi-Fi, display and speaker path."""
    return "Got %d kB photo" % (len(jpeg) // 1024), "I received a photo of %d kilobytes." % (len(jpeg) // 1024)


def ask_yolo(jpeg, question):
    """Local object labels (pip install ultralytics pillow). Ignores the question."""
    from PIL import Image
    result = backend.yolo(Image.open(io.BytesIO(jpeg)), verbose=False)[0]
    names = []
    for c in result.boxes.cls.tolist():
        n = result.names[int(c)]
        if n not in names:
            names.append(n)
    if not names:
        return "Nothing I know", "I do not recognise anything in view."
    return ", ".join(names[:3]), "I can see " + ", ".join(names[:5]) + "."


def fit_show(text):
    """Plain ASCII, one line, at most SHOW_MAX characters, cut at a word."""
    t = " ".join(text.encode("ascii", "ignore").decode("ascii").split())
    if len(t) <= SHOW_MAX:
        return t
    cut = t[:SHOW_MAX + 1]
    return cut[:cut.rfind(" ")] if " " in cut[SHOW_MAX // 2:] else t[:SHOW_MAX]


def speak(text):
    """Text -> canonical 16 kHz mono 16-bit WAV bytes, or b'' when no speech engine exists."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = os.path.join(tmp, "say.wav")
        if shutil.which("say"):
            cmd = ["say", "-o", raw, "--data-format=LEI16@16000", text]
        elif shutil.which("espeak-ng"):
            cmd = ["espeak-ng", "-w", raw, text]
        else:
            return b""
        if subprocess.run(cmd, capture_output=True).returncode != 0:
            return b""
        # rewrite with a plain 44-byte header: the glasses' player expects nothing else
        with wave.open(raw, "rb") as w:
            params, frames = w.getparams(), w.readframes(w.getnframes())
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(params.nchannels)
            w.setsampwidth(params.sampwidth)
            w.setframerate(params.framerate)
            w.writeframes(frames)
        return out.getvalue()


@app.get("/health")
def health():
    return {"ok": True, "backend": backend.name, "speech": bool(shutil.which("say") or shutil.which("espeak-ng"))}


@app.post("/identify")
def identify():
    jpeg = request.get_data(cache=False)
    if not jpeg.startswith(b"\xff\xd8"):
        return Response("not a JPEG", status=400)
    if len(jpeg) > MAX_JPEG:
        return Response("photo too large", status=413)
    question = (request.headers.get("X-Question") or DEFAULT_QUESTION)[:300]
    show, say_text = backend.ask(jpeg, question)
    show = fit_show(show) or "No answer"
    print("  %5d kB  %r -> %r" % (len(jpeg) // 1024, question, show))
    audio = b"" if request.args.get("audio") == "0" else speak(say_text)
    return Response(audio, mimetype="audio/wav", headers={"X-Text": show})


class Backend:
    def __init__(self, name):
        self.name = name
        self.ask = {"api": ask_model, "echo": ask_echo, "yolo": ask_yolo}[name]
        if name == "yolo":
            from ultralytics import YOLO
            self.yolo = YOLO("yolov8n.pt")


def main():
    global backend
    ap = argparse.ArgumentParser(description="LYRA glasses vision server")
    ap.add_argument("--backend", choices=["api", "echo", "yolo"], default="api")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    backend = Backend(args.backend)
    if args.backend == "api" and not MODEL:
        sys.exit("set LYRA_VISION_MODEL to a vision-capable model id (see your API console), or use --backend echo")
    print("backend: %s%s" % (args.backend, " (%s)" % MODEL if args.backend == "api" else ""))
    app.run(host=args.host, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
