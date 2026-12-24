#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Bộ xác minh triển khai độc lập từng byte (wrapper gọi ``agypatch.verify``).

Cách dùng:
    python tools/verify_deployment.py            # Hiển thị tiếng Việt
    python tools/verify_deployment.py --json     # Xuất JSON

Mã thoát: 0 = đạt toàn bộ, 1 = phát hiện sai lệch.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agypatch.config import discover_exe, utf8_stdout  # noqa: E402
from agypatch.verify import render, sha_of_text, verify_binary, verify_l0  # noqa: E402

__all__ = ["verify_binary", "verify_l0", "render", "sha_of_text", "main"]


def main() -> int:
    utf8_stdout()
    ap = argparse.ArgumentParser(description="Xác minh triển khai độc lập từng byte (chỉ đọc)")
    ap.add_argument("--exe", help="Đường dẫn tệp language_server (mặc định tự tìm)")
    ap.add_argument("--workspace", help="Thư mục workspace cần kiểm tra L0 (mặc định thư mục hiện tại)")
    ap.add_argument("--json", action="store_true", help="Xuất JSON")
    args = ap.parse_args()

    exe = discover_exe(args.exe)
    if exe is None:
        print("[X] Không tìm thấy tệp nhị phân language_server; hãy chỉ định bằng --exe.")
        return 1
    result = {"binary": verify_binary(exe), "l0": verify_l0(args.workspace)}
    result["ok"] = result["binary"]["ok"] and result["l0"]["ok"]
    print(render(result, as_json=args.json))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
