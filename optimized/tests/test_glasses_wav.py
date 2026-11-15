"""The glasses' push-to-talk recording header, compiled from the firmware's own header, must be
a WAV that Python (and so Jarvis's /glasses/ask) reads as 16 kHz mono 16-bit."""
import io
import os
import shutil
import subprocess
import wave

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_CXX = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
pytestmark = pytest.mark.skipif(_CXX is None, reason="no C++ compiler")


@pytest.fixture(scope="module")
def exe(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("wav") / "glasses_wav_test")
    subprocess.run([_CXX, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    os.path.join(_HERE, "glasses_wav_test.cpp"), "-o", out],
                   check=True, capture_output=True, text=True)
    return out


@pytest.mark.parametrize("n", [160, 1600, 48000])
def test_header_makes_a_readable_16k_mono_wav(exe, n):
    r = subprocess.run([exe, str(n)], capture_output=True, check=True)
    with wave.open(io.BytesIO(r.stdout)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
        assert w.getnframes() == n
        assert len(w.readframes(n)) == n * 2


def test_loudness(exe):
    r = subprocess.run([exe, "1600"], capture_output=True, check=True)
    loud, empty = r.stderr.decode().split()
    assert int(loud) == 1000 and int(empty) == 0
