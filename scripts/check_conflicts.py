#!/usr/bin/env python3
"""Fail if any tracked file still contains git merge conflict markers.

Flags lines starting with '<<<<<<< ', '>>>>>>> ' or '||||||| ' (diff3), and a bare
'=======' only when it sits inside an open '<<<<<<<' block, so Markdown/RST
underlines made of '=' are not reported.
"""
import re
import subprocess
import sys

OPEN = re.compile(rb"^<{7}(?: |$)")
BASE = re.compile(rb"^\|{7}(?: |$)")
SEP = re.compile(rb"^={7}\s*$")
CLOSE = re.compile(rb"^>{7}(?: |$)")


def main() -> int:
    files = subprocess.run(["git", "ls-files", "-z"], check=True,
                           capture_output=True).stdout.split(b"\0")
    hits = []
    for name in filter(None, files):
        path = name.decode()
        try:
            data = open(path, "rb").read()
        except (IsADirectoryError, FileNotFoundError):
            continue  # submodules, deleted-but-tracked
        if b"\0" in data[:8192]:
            continue  # binary
        inside = False
        for n, line in enumerate(data.splitlines(), 1):
            if OPEN.match(line):
                inside = True
            elif CLOSE.match(line):
                inside = False
            elif not (BASE.match(line) or (inside and SEP.match(line))):
                continue
            hits.append(f"{path}:{n}: {line.decode(errors='replace')[:60]}")
    for h in hits:
        print(f"::error::conflict marker {h}")
    if hits:
        print(f"{len(hits)} conflict marker line(s) found. Resolve the merge and keep the right content.")
        return 1
    print("No conflict markers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
