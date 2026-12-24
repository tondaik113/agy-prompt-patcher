# -*- coding: utf-8 -*-
r"""Sinh bảng đối chiếu từng byte từ tệp nhị phân ``language_server`` thực tế.

Chỉ đọc. Mọi cặp ORIGINAL / NEW đều đọc trực tiếp từ tệp nhị phân trên máy.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agypatch.config import discover_exe, utf8_stdout  # noqa: E402
from agypatch.engine import build_plan  # noqa: E402
from agypatch.recipes import RecipeSet, load_recipes  # noqa: E402

DEFAULT_RECIPES = ROOT / "recipes" / "2.31.2.json"
DEFAULT_OUT = ROOT / "docs" / "PATCH-DIFF.md"


def main() -> int:
    ap = argparse.ArgumentParser(description="Sinh tài liệu đối chiếu thay đổi từng byte (tiếng Việt)")
    ap.add_argument("--exe", help="Đường dẫn tệp language_server (mặc định tự tìm)")
    ap.add_argument("--recipes", default=str(DEFAULT_RECIPES))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    utf8_stdout()
    exe = Path(args.exe) if args.exe else discover_exe()
    if exe is None or not exe.is_file():
        print("[X] Không tìm thấy tệp language_server. Hãy truyền --exe hoặc đặt AGY_LANGUAGE_SERVER.")
        return 2
    data = exe.read_bytes()
    rs = load_recipes(args.recipes)
    plan = build_plan(exe, data, rs)

    L: list[str] = []

    def w(s: str = "") -> None:
        L.append(str(s))

    w(f"# Bảng đối chiếu thay đổi từng byte ({rs.name})")
    w()
    w("> Tệp được sinh tự động bởi `tools/gen_diff_doc.py` từ tệp `language_server` thực tế.")
    w("> Mọi chuỗi `NEW` có độ dài bằng đúng `ORIGINAL` (phần dư đệm bằng `0x20`), kích thước tệp không đổi.")
    w()
    w("| Hạng mục | Giá trị |")
    w("|---|---|")
    w("| Nhị phân | `resources/bin/language_server.exe` |")
    w("| Kích thước | %d B |" % len(data))
    w("| SHA256 | `%s` |" % plan.exe_sha256)
    w("| Phiên bản | %s |" % plan.product_version)
    w("| Tổng số slot ASCII | %d |" % plan.slot_count)
    w("| Tổng quy tắc | %d (bật %d / tắt %d) |" % (len(rs.recipes), len(rs.enabled), len(rs.recipes) - len(rs.enabled)))
    w("| Vị trí ghi thực tế | %d |" % len(plan.ready))
    w("| Tổng byte ghi | %d B (chiếm %.6f%% tệp) |" % (
        sum(a.length for a in plan.ready),
        100.0 * sum(a.length for a in plan.ready) / len(data)))
    w()

    groups: dict[str, list] = defaultdict(list)
    for a in plan.ready:
        groups[a.recipe_id].append(a)

    w("## 1. Các quy tắc bật mặc định (%d quy tắc -> %d vị trí ghi)" % (len(groups), len(plan.ready)))
    w()
    w("| # | Mã quy tắc | Nhóm | Số lần khớp | Offset | Slot | Chế độ |")
    w("|---|---|---|---|---|---|---|")
    for i, (rid, acts) in enumerate(groups.items(), 1):
        offs = ", ".join("`0x%x`" % a.offset for a in acts) if len(acts) <= 3 else (
            "`0x%x` ... `%s` (tổng %d vị trí)" % (acts[0].offset, hex(acts[-1].offset), len(acts)))
        w("| %d | `%s` | %s | %d | %s | %d B | %s |" % (
            i, rid, acts[0].group, len(acts), offs, acts[0].length, acts[0].mode))
    w()

    for i, (rid, acts) in enumerate(groups.items(), 1):
        a = acts[0]
        w("### %d. `%s` — %s" % (i, rid, a.title))
        w()
        w("**Nội dung gốc** (%d B):" % len(a.original))
        w()
        w("```text")
        w(a.original.decode("ascii", "replace"))
        w("```")
        w()
        body = a.new.rstrip(b" ")
        pad = len(a.new) - len(body)
        w("**Nội dung mới** (%d B = %d B chữ + %d byte đệm `0x20`):" % (len(a.new), len(body), pad))
        w()
        w("```text")
        w(body.decode("ascii", "replace"))
        w("```")
        w()
        if len(acts) > 1:
            w("Danh sách %d offset khớp:" % len(acts))
            w()
            w("```")
            w(", ".join("0x%x" % x.offset for x in acts))
            w("```")
            w()

    w("## 2. Các quy tắc tắt mặc định (chỉ tham khảo)")
    w()
    disabled = [r for r in rs.recipes if not r.enabled]
    allrs = RecipeSet(
        name=rs.name + " (all)", min_version=rs.min_version, description=rs.description,
        recipes=[replace(r, enabled=True) for r in rs.recipes], source=rs.source,
    )
    plan_all = build_plan(exe, data, allrs)
    by_id = {a.recipe_id: a for a in plan_all.actions}
    w("| Mã quy tắc | Chế độ | Trạng thái anchor | Slot | Hành vi khi bật |")
    w("|---|---|---|---|---|")
    for r in disabled:
        a = by_id.get(r.id)
        if a is None or a.offset < 0:
            w("| `%s` | %s | MISSING | — | Không ghi |" % (r.id, r.mode))
        else:
            w("| `%s` | %s | READY | %d B | %s |" % (
                r.id, r.mode, a.length, "Phủ `0x20` toàn slot" if r.mode == "blank" else "Ghi đè đẳng dài"))
    w()

    w("## Phụ lục A: Danh sách toàn bộ offset ghi")
    w()
    w("```")
    for a in plan.ready:
        w("%-36s 0x%08x  %4d B  %s" % (a.recipe_id, a.offset, a.length, a.mode))
    w("```")
    w()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("ĐÃ GHI", out, "số dòng:", len(L))
    print("quy tắc:", len(groups), "vị trí:", len(plan.ready), "đang tắt:", len(disabled))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
