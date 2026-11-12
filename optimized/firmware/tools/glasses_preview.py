#!/usr/bin/env python3
"""Show a teleprompter script exactly as the LYRA glasses will display it.

  python3 glasses_preview.py talk.txt            0.42" OLED: 12 characters x 4 lines per cue
  python3 glasses_preview.py talk.txt --strip    0.91" OLED: 21 characters x 3 lines per cue

Each cue is drawn in a box with its slide number. Cues the glasses would cut
are marked CUT, and the exit code is 1 if there are any. No hardware needed:
this compiles the firmware's own parser (lyra_glasses/lyra_cues.h) with the
host C++ compiler, so what you see is what the glasses do.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HEADER = os.path.abspath(os.path.join(HERE, "..", "lyra_glasses", "lyra_cues.h"))

SRC = r'''
#include <cstdio>
#include <cstdlib>
#include <string>
#include <iostream>
#include "%s"
static bool cutFlag[1000];
static void onCut(int cueNo, int) { cutFlag[cueNo] = true; }
int main(int argc, char** argv) {
  int cols = std::atoi(argv[1]), lines = std::atoi(argv[2]);
  static cues::Cue book[999];
  cues::Parser p;
  p.begin(book, 999, cols, lines);
  p.onCut = onCut;
  std::string l;
  while (std::getline(std::cin, l)) p.line(l.c_str());
  p.finish();
  int cut = 0;
  for (int i = 0; i < p.count; i++) {
    std::printf("cue %%d  slide %%d/%%d%%s\n", i + 1, book[i].slide, p.slides(), cutFlag[i + 1] ? "  CUT: shorten this cue" : "");
    std::printf("+%%s+\n", std::string(cols, '-').c_str());
    for (int r = 0; r < lines; r++) std::printf("|%%-*s|\n", cols, r < book[i].lines ? book[i].text[r] : "");
    std::printf("+%%s+\n\n", std::string(cols, '-').c_str());
    cut += cutFlag[i + 1];
  }
  std::printf("%%d cues, %%d slides, %%d cut\n", p.count, p.slides(), cut);
  return cut ? 1 : 0;
}
'''


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        sys.exit("usage: glasses_preview.py <script.txt> [--strip]")
    cols, lines = (21, 3) if "--strip" in argv else (12, 4)
    cxx = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
    if not cxx:
        sys.exit("needs a C++ compiler (c++, g++ or clang++)")
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = os.path.join(tmp, "preview.cpp"), os.path.join(tmp, "preview")
        with open(src, "w") as f:
            f.write(SRC % HEADER.replace("\\", "/"))
        subprocess.run([cxx, "-std=c++17", src, "-o", exe], check=True)
        with open(args[0], encoding="utf-8") as script:
            return subprocess.run([exe, str(cols), str(lines)], stdin=script).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
