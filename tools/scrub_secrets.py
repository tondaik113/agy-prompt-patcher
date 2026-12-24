# -*- coding: utf-8 -*-
"""Công cụ làm sạch thông tin nhạy cảm: kiểm tra đường dẫn cục bộ, khóa API, token.

Cách dùng:
    python tools/scrub_secrets.py --check      # Chỉ kiểm tra, không sửa
    python tools/scrub_secrets.py --apply      # Áp dụng thay thế chung
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_RULES = ROOT / "tools" / "scrub.local.json"

SKIP_SUFFIX = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp",
    ".zip", ".exe", ".bin", ".dll", ".pyc", ".woff", ".woff2",
}

GENERIC_RULES: list[tuple[str, str]] = [
    (r"[A-Za-z]:\\Users\\[^\\\s`'\"]+", "%USERPROFILE%"),
    (r"[A-Za-z]:/Users/[^/\s`'\"]+", "%USERPROFILE%"),
    (r"/home/[a-z_][a-z0-9_-]*", "~"),
    (r"[A-Za-z]:\\Projects\\[^\s`'\"|]+", "<workspace>"),
    (r"[A-Za-z]:/Projects/[^\s`'\"|]+", "<workspace>"),
]

PROBES: list[tuple[str, str]] = [
    (r"[A-Za-z]:\\Users\\[^\\\s`'\"]+", "Đường dẫn người dùng Windows"),
    (r"[A-Za-z]:/Users/[^/\s`'\"]+", "Đường dẫn Windows (POSIX)"),
    (r"[A-Za-z]:\\(?:Projects|Work|Code|Dev|src)\\", "Thư mục dự án cục bộ"),
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub PAT"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "GitHub fine-grained PAT"),
    (r"\bgh[ousr]_[A-Za-z0-9]{20,}", "GitHub token khác"),
    (r"\bsk-[A-Za-z0-9_-]{20,}\b", "API key dạng OpenAI/Anthropic"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS Access Key"),
    (r"\bAIza[0-9A-Za-z_\-]{30,}\b", "Google API Key"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "Khóa riêng tư"),
    (r"\bxox[baprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.", "JWT"),
]


def load_local_rules() -> list[tuple[str, str]]:
    if not LOCAL_RULES.is_file():
        return []
    try:
        obj = json.loads(LOCAL_RULES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"[!] Đọc {LOCAL_RULES.name} thất bại: {e}")
        return []
    out = []
    for item in obj.get("rules", []):
        if isinstance(item, list) and len(item) == 2:
            out.append((re.escape(item[0]), item[1]))
    return out


def iter_text_files():
    for p in ROOT.rglob("*"):
        if not p.is_file() or ".git" in p.parts:
            continue
        if p.suffix.lower() in SKIP_SUFFIX:
            continue
        if p in (Path(__file__).resolve(), LOCAL_RULES):
            continue
        try:
            yield p, p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue


def scan() -> list[tuple[str, int, str, str]]:
    hits = []
    compiled = [(re.compile(rx), name) for rx, name in PROBES]
    for rx, rep in load_local_rules():
        compiled.append((re.compile(rx), "Chuỗi riêng chưa thay thế"))
    for path, text in iter_text_files():
        for lineno, line in enumerate(text.splitlines(), 1):
            for rx, name in compiled:
                for m in rx.finditer(line):
                    hits.append((str(path.relative_to(ROOT)), lineno, name,
                                 m.group(0)[:60]))
    return hits


def scrub() -> list[str]:
    changed = []
    compiled = [(re.compile(rx), rep) for rx, rep in GENERIC_RULES]
    compiled += [(re.compile(rx), rep) for rx, rep in load_local_rules()]
    for path, text in iter_text_files():
        original = text
        for rx, rep in compiled:
            text = rx.sub(rep, text)
        if text != original:
            path.write_text(text, encoding="utf-8", newline="")
            changed.append(str(path.relative_to(ROOT)))
    return changed


def main() -> int:
    ap = argparse.ArgumentParser(description="Kiểm tra & làm sạch thông tin nhạy cảm trong kho mã nguồn")
    ap.add_argument("--apply", action="store_true", help="Thực hiện thay thế")
    ap.add_argument("--check", action="store_true", help="Chỉ kiểm tra")
    args = ap.parse_args()

    if args.apply:
        changed = scrub()
        print(f"Đã cập nhật {len(changed)} tệp:")
        for name in changed:
            print("  ", name)
        print()

    hits = scan()
    if not hits:
        print("[OK] Không phát hiện đường dẫn cá nhân hay dấu hiệu khóa bí mật")
        return 0

    print(f"[!] Phát hiện {len(hits)} vị trí:")
    cur = None
    for f, ln, kind, frag in hits:
        if f != cur:
            print(f"\n  {f}")
            cur = f
        print(f"    L{ln:<5} {kind:30} {frag}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
