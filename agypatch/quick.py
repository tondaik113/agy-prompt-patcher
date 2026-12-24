# -*- coding: utf-8 -*-
"""Luồng cài đặt nhanh gọn trên console (tầng L3).

Hiển thị súc tích 3 thông số chính trước khi ghi:
1. Số quy tắc khớp và có thể áp dụng
2. Tỉ lệ khớp của bộ quy tắc (%)
3. Xác nhận tiến hành vá ngay? [Y/n]
"""
from __future__ import annotations

import sys

from . import engine as _engine
from .backup import factory_shas, find_baseline, list_backups
from .config import stop_running_processes
from .engine import APPLIED, MISSING, READY, Plan, apply_plan
from .recipes import RecipeSet

RULE = "=" * 68
THIN = "-" * 68


def _human(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


def _pct(part: int, whole: int) -> str:
    if whole <= 0:
        return "0%"
    value = part * 100.0 / whole
    if value >= 99.95:
        return "100%"
    return f"{value:.0f}%"


def estimate_backup_bytes(plan: Plan) -> int:
    """Ước lượng dung lượng bản sao lưu gọn: byte slot + base64 + JSON."""
    payload = sum(len(a.original) for a in plan.ready)
    return int(payload * 4 / 3) + 1200


def render(plan: Plan, rs: RecipeSet, *, from_factory: bool = False) -> str:
    total = len(rs.enabled)
    ready = plan.ready
    applied = plan.applied
    missing = [a for a in plan.actions if a.status == MISSING]
    ok_rules = {a.recipe_id for a in plan.actions if a.status in (READY, APPLIED)}
    matched = len(ok_rules)

    lines = [
        RULE,
        "  Antigravity Prompt Patcher · Cài Đặt Nhanh (L3)",
        RULE,
        f"  Mục tiêu    : {plan.exe}",
        f"  Phiên bản   : {plan.product_version}          Kích thước: {plan.exe_size / 1024 / 1024:.1f} MB",
        f"  Bộ quy tắc  : {rs.name} (đang bật {total} / tổng {len(rs.recipes)})",
        THIN,
        f"  Đã khớp     : {matched} / {total} quy tắc      Tỉ lệ khớp: {_pct(matched, total)}",
        f"  Sẵn sàng vá : {len(ready)} vị trí",
        f"  Đã áp dụng  : {len(applied)} mục",
        f"  Chưa khớp   : {len({a.recipe_id for a in missing})} quy tắc",
        THIN,
    ]
    if ready:
        lines.append(f"  Sao lưu     : khoảng {_human(estimate_backup_bytes(plan))}"
                     " (chỉ lưu phần byte bị thay, không copy nguyên tệp exe)")
    else:
        extra = [b for b in list_backups(plan.exe) if not b.is_baseline]
        if extra:
            lines.append(f"  Sao lưu     : {len(extra)} bản, tổng "
                         f"{_human(sum(b.stored_bytes for b in extra))}")

    bl = find_baseline(plan.exe)
    is_factory = plan.exe_sha256.lower() in factory_shas()
    if bl is not None:
        lines.append(f"  Bản gốc     : đã lưu {bl.id[:15]}... ({_human(bl.stored_bytes)}) — không bao giờ xóa")
    elif is_factory:
        lines.append("  Bản gốc     : sẽ tự động tạo và khóa vĩnh viễn trước khi vá")
    else:
        lines.append("  Bản gốc     : thiếu (tệp hiện tại không phải bản xuất xưởng nguyên bản)")

    if from_factory and bl is not None and not is_factory and (missing or ready):
        lines.append(f"  Cài lại sạch: phát hiện bản vá cũ, sẽ hoàn về bản gốc rồi vá đủ {total} quy tắc mới")

    lines.append("  Khôi phục   : python agy_patcher.py restore --factory --yes")
    lines.append(RULE)
    return "\n".join(lines)


def _ask(question: str) -> bool:
    """Hỏi xác nhận Y/n. Ở chế độ không tương tác mặc định trả về False."""
    try:
        if not sys.stdin or not sys.stdin.isatty():
            print(f"  {question} > Môi trường không tương tác, bỏ qua. Thêm --yes để chạy trực tiếp.")
            return False
    except (AttributeError, ValueError):
        return False
    try:
        answer = input(f"  {question} ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in ("", "y", "yes", "c", "co", "có")


def run(exe, data, rs: RecipeSet, plan: Plan, *, assume_yes: bool = False,
        from_factory: bool = False, stop_app: bool = False) -> int:
    print(render(plan, rs, from_factory=from_factory))

    blocking = plan.blocking
    if blocking:
        print(f"  [X] {len(blocking)} quy tắc không thể ghi an toàn:")
        for a in blocking[:5]:
            print(f"      {a.recipe_id}  {a.message[:70]}")
        if len(blocking) > 5:
            print(f"      ... còn {len(blocking) - 5} quy tắc khác")
        print("      Chưa chỉnh sửa bất kỳ byte nào.")
        return 1

    missing = [a for a in plan.actions if a.status == MISSING]
    bl = find_baseline(plan.exe)
    is_factory = plan.exe_sha256.lower() in factory_shas()
    needs_reset = bool(from_factory and bl is not None and not is_factory and (missing or plan.ready))

    if not plan.ready and not needs_reset:
        if plan.applied and not missing:
            print("  [OK] Đã cài đặt đầy đủ, không cần thao tác lại.")
            print("       Để khôi phục gốc: python agy_patcher.py restore --factory --yes")
            return 0
        print("  [X] Không có quy tắc nào sẵn sàng ghi (bộ quy tắc có thể chưa khớp phiên bản này).")
        print("      Chưa chỉnh sửa byte nào. Hãy chạy `python agy_patcher.py drift` để tìm anchor mới.")
        return 1

    procs = _engine.running_processes(plan.exe)
    if procs:
        print("  [!] Antigravity vẫn đang chạy nên tệp nhị phân đang bị khóa.")
        print(f"      Tiến trình: {', '.join(procs)}")
        if stop_app or (not assume_yes and _ask("Đóng tiến trình Antigravity ngay để tiếp tục? [Y/n]")):
            print("  Đang đóng tiến trình Antigravity ...")
            stopped, remaining = stop_running_processes(plan.exe, confirm=True)
            if not stopped:
                print(f"  [X] Không thể đóng hết tiến trình (còn lại: {', '.join(remaining)}).")
                print("      Hãy thoát thủ công rồi chạy lại. Chưa sửa bất kỳ byte nào.")
                return 1
            print("  [OK] Đã đóng tiến trình an toàn.")
        else:
            print("      Hãy thoát hoàn toàn Antigravity (kiểm tra Task Manager không còn")
            print("      language_server.exe), sau đó chạy lại.")
            print("      Chưa chỉnh sửa bất kỳ byte nào.")
            return 1

    if not assume_yes and not _ask("Tiến hành cài đặt bản vá ngay bây giờ? [Y/n]"):
        print("  Đã hủy, chưa chỉnh sửa bất kỳ byte nào.")
        return 2

    if needs_reset and bl is not None:
        print(f"  Đang khôi phục về bản gốc xuất xưởng {bl.id} trước khi cài mới ...")
        ok, msg = _engine.restore(exe, bl.id, confirm=True)
        if not ok:
            print(f"  [X] Khôi phục bản gốc thất bại: {msg}")
            return 1
        data = exe.read_bytes()
        plan = _engine.build_plan(exe, data, rs)
        if plan.blocking or not plan.ready:
            print("  [X] Sau khi khôi phục bản gốc không tạo được kế hoạch vá hợp lệ, đã dừng.")
            return 1

    print("  Đang áp dụng bản vá ...")
    result = apply_plan(exe, data, plan, confirm=True)
    if not result.ok:
        for m in result.messages:
            print("  [X] " + m)
        return 1

    n_rules = len({a.recipe_id for a in plan.ready}) or result.written
    unit = (f"{result.written} quy tắc" if n_rules == result.written
            else f"{n_rules} quy tắc ({result.written} vị trí)")
    print(f"  [OK] Đã ghi {unit} và đọc kiểm từng byte thành công")
    print(f"       Mã sao lưu: {result.backup_id} ({_human(result.backup_bytes)})")
    if result.backup_is_baseline:
        print("       Đây là bản gốc xuất xưởng — đã khóa bảo vệ không bị dọn xóa")
    print("       Hãy khởi động lại Antigravity để bản vá có hiệu lực")
    print("       Để khôi phục gốc: python agy_patcher.py restore --factory --yes")
    return 0
