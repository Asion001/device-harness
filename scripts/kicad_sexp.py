"""Tiny S-expression reader for KiCad files (no dependencies)."""
import re

_TOK = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')


def parse(text):
    stack, cur = [], []
    for m in _TOK.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append(cur); cur = []
        elif t == ")":
            done, cur = cur, stack.pop(); cur.append(done)
        else:
            cur.append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return cur[0] if cur else []


def walk(node):
    if isinstance(node, list):
        yield node
        for c in node:
            yield from walk(c)


def find(node, head):
    return [n for n in walk(node) if n and n[0] == head]


def child(node, head):
    for c in node[1:]:
        if isinstance(c, list) and c and c[0] == head:
            return c
    return None
