"""Minimal S-expression reader for KiCad files (written for this audit, no KiCad code)."""
import re

_tok = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def parse(text):
    stack, cur = [], []
    for m in _tok.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append(cur); cur = []
        elif t == ")":
            done = cur; cur = stack.pop(); cur.append(done)
        elif t[0] == '"':
            cur.append(t[1:-1].replace('\\"', '"'))
        else:
            cur.append(t)
    return cur[0]


def kids(node, name):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]


def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None


def val(node, name, i=1, cast=str, default=None):
    k = kid(node, name)
    if k is None or len(k) <= i:
        return default
    return cast(k[i])


def floats(node, name):
    k = kid(node, name)
    return [float(x) for x in k[1:] if not isinstance(x, list)] if k else None
