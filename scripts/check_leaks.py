#!/usr/bin/env python3
"""Personal-data leak check for an open-source hardware repo.

Secrets (API keys, tokens) are covered by gitleaks. This catches what gitleaks
misses in EDA/CAD workflows:
  - absolute local paths (/Users/<name>, /home/<name>, C:\\Users\\<name>) that
    KiCad, STEP exporters and PlatformIO write into files
  - personal email addresses
  - author/organisation fields in STEP headers
  - EXIF metadata (GPS, camera, owner) in JPEG/PNG/WebP images
  - KiCad local-state and backup files that should never be committed
  - Wi-Fi credentials or keys hard-coded in firmware

Usage:  check_leaks.py [files...]   (default: all git-tracked files)
Allowlist: add a regex per line to .leakcheck-allow (matched against "path:line").
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_EXT = {".kicad_sch", ".kicad_pcb", ".kicad_pro", ".kicad_sym", ".kicad_mod", ".kicad_dru",
            ".step", ".stp", ".wrl", ".py", ".c", ".cpp", ".h", ".hpp", ".ini", ".ino", ".md",
            ".txt", ".yml", ".yaml", ".json", ".toml", ".csv", ".sh", ".cfg", ""}
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
FORBIDDEN = [r"\.kicad_prl$", r"-backups/", r"(^|/)fp-info-cache$", r"\.lck$", r"_autosave-",
             r"(^|/)\.env$", r"\.pem$", r"\.key$", r"(^|/)id_(rsa|ed25519)"]

CHECKS = [
    ("local path", re.compile(r"(?:/Users/|/home/)(?!runner/|user/|username/|<)[A-Za-z0-9._-]+/"
                              r"|[A-Za-z]:[\\/]+Users[\\/]+(?!Public)[A-Za-z0-9._ -]+[\\/]", re.I)),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com|example\.(?:com|org)|anthropic\.com)"
                         r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("STEP author", re.compile(r"FILE_NAME\s*\(.*?\(\s*'([^']+)'\s*\)", re.S)),
    ("firmware credential", re.compile(r"(?i)\b(?:wifi_?pass(?:word)?|ssid_?pass|password|api_?key|secret|token)\b"
                                       r"(?:\s*(?:=|\[\]\s*=|:)\s*|\s+)\"(?!your[-_ ]|CHANGE_ME)[^\"]{4,}\"")),
]


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


def allowlist():
    f = ROOT / ".leakcheck-allow"
    if not f.exists():
        return []
    return [re.compile(l.strip()) for l in f.read_text().splitlines() if l.strip() and not l.startswith("#")]


def has_exif(data: bytes, ext: str) -> bool:
    if ext in (".jpg", ".jpeg", ".tif", ".tiff"):
        return b"Exif\x00\x00" in data[:65536] or data[:4] in (b"II*\x00", b"MM\x00*") and b"\x88\x25" in data[:4096]
    if ext == ".png":
        return b"eXIf" in data or b"tEXtAuthor" in data
    if ext == ".webp":
        return b"EXIF" in data[:65536]
    return False


def main(files):
    allow = allowlist()
    problems = []

    def report(path, line, kind, text):
        key = f"{path}:{line}"
        if any(a.search(key) or a.search(text) for a in allow):
            return
        problems.append(f"{key}: {kind}: {text.strip()[:120]}")

    for rel in files:
        p = ROOT / rel
        if not p.is_file():
            continue
        for pat in FORBIDDEN:
            if re.search(pat, rel):
                report(rel, 0, "file must not be committed", rel)
        ext = p.suffix.lower()
        if ext in IMG_EXT:
            if has_exif(p.read_bytes(), ext):
                report(rel, 0, "image metadata (EXIF)", "strip with: exiftool -all= " + rel)
            continue
        if ext not in TEXT_EXT or p.stat().st_size > 50_000_000:
            continue
        try:
            text = p.read_text(errors="strict")
        except UnicodeDecodeError:
            continue
        if rel == "scripts/check_leaks.py":
            continue
        for kind, rx in CHECKS:
            if kind == "STEP author" and ext not in (".step", ".stp"):
                continue
            for m in rx.finditer(text):
                if kind == "STEP author" and m.group(1).strip() in ("", "Author", "Pcbnew", "KiCad"):
                    continue
                line = text.count("\n", 0, m.start()) + 1
                report(rel, line, kind, m.group(0))

    for p in problems:
        print(p)
    print(f"check_leaks: {len(files)} files scanned, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or tracked()))
