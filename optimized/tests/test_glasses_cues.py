"""
test_glasses_cues.py — the glasses teleprompter's script parser and word wrap.

Compiles firmware/lyra_glasses/lyra_cues.h (the exact header the firmware
uses) with the host C++ compiler into a small harness, glasses_cues_test.cpp,
and runs each case in it. Skipped when no C++ compiler is installed.
"""

import os
import shutil
import subprocess

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, "glasses_cues_test.cpp")
_CXX = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")

pytestmark = pytest.mark.skipif(_CXX is None, reason="no C++ compiler")


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    exe = str(tmp_path_factory.mktemp("cues") / "glasses_cues_test")
    subprocess.run([_CXX, "-std=c++17", "-Wall", "-Wextra", "-Werror", _SRC, "-o", exe],
                   check=True, capture_output=True, text=True)
    return exe


def _cases():
    # the case list lives in the C++ file: read the names from its CASES table
    names = []
    for line in open(_SRC):
        line = line.strip()
        if line.startswith('{"') and '", ' in line:
            names.append(line[2:line.index('"', 2)])
    return names


@pytest.mark.parametrize("case", _cases())
def test_cue_case(harness, case):
    r = subprocess.run([harness, case], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_every_case_is_listed(harness):
    r = subprocess.run([harness, "--list"], capture_output=True, text=True, check=True)
    assert r.stdout.split() == _cases()
