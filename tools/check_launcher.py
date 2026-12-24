# -*- coding: utf-8 -*-
"""Kiểm tra tính hợp lệ của các tệp launcher Windows (.bat).

Đảm bảo hai quy tắc bắt buộc để ``cmd.exe`` không bao giờ lỗi code page:
  * Chỉ chứa byte ASCII (mọi chữ tiếng Việt có dấu được in từ Python UTF-8)
  * Kết thúc dòng theo chuẩn CRLF (``\r\n``) và bắt đầu bằng ``@echo off``

Mã thoát: 0 = đạt, 1 = lỗi.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHERS = [ROOT / "KhoiDong.bat", ROOT / "KhoiPhucGoc.bat", ROOT / "MoMenu.bat"]


def check(path: Path) -> list[str]:
    problems: list[str] = []
    if not path.is_file():
        return [f"Thiếu tệp launcher: {path.relative_to(ROOT)}"]
    raw = path.read_bytes()
    if not raw:
        return [f"{path.name}: tệp rỗng"]

    bad = [i for i, b in enumerate(raw) if b > 0x7F]
    if bad:
        line = raw[:bad[0]].count(b"\n") + 1
        problems.append(
            f"{path.name}: có {len(bad)} byte ngoài ASCII (đầu tiên ở dòng {line}). "
            "Hãy giữ tệp .bat thuần ASCII và in tiếng Việt có dấu từ Python."
        )

    if b"\r\n" not in raw:
        problems.append(f"{path.name}: không có kết thúc dòng CRLF")
    bare = raw.count(b"\n") - raw.count(b"\r\n")
    if bare:
        problems.append(f"{path.name}: còn {bare} dòng dùng LF trần; cần chuyển sang CRLF")

    if not raw.startswith(b"@echo off"):
        problems.append(f"{path.name}: không bắt đầu bằng '@echo off'")
    return problems


def main() -> int:
    problems: list[str] = []
    for p in LAUNCHERS:
        problems.extend(check(p))

    if problems:
        print("[X] Kiểm tra launcher thất bại:")
        for p in problems:
            print("    " + p)
        return 1

    for p in LAUNCHERS:
        print(f"[OK] {p.relative_to(ROOT)}: ASCII, CRLF, {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
