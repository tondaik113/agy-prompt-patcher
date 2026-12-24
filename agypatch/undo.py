# -*- coding: utf-8 -*-
"""Luồng khôi phục nguyên bản trên console (cả 2 tầng L3 + L0).

Tệp ``KhoiPhucGoc.bat`` sẽ gọi luồng này để đưa Antigravity về đúng trạng thái
ban đầu trong 1 lần chạy:
* **Tầng L3 (nhị phân):** tái tạo từng byte từ bản gốc xuất xưởng và đối chiếu SHA256.
* **Tầng L0 (UserRules):** gỡ khối đánh dấu hoặc khôi phục từ sao lưu vĩnh viễn.
"""
from __future__ import annotations

import sys

from . import engine as _engine
from . import inject as l0
from .backup import find_baseline, sha256
from .config import stop_running_processes

RULE = "=" * 68
THIN = "-" * 68


def _human(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


def _ask(question: str) -> bool:
    """Hỏi xác nhận Y/n. Môi trường không tương tác luôn trả về False."""
    try:
        if not sys.stdin or not sys.stdin.isatty():
            print(f"  {question} > Môi trường không tương tác, bỏ qua. Thêm --yes để khôi phục ngay.")
            return False
    except (AttributeError, ValueError):
        return False
    try:
        answer = input(f"  {question} ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in ("", "y", "yes", "c", "co", "có")


def render(exe, bl, current_sha: str, injected: list) -> str:
    lines = [RULE, "  Antigravity Prompt Patcher · Khôi Phục Nguyên Bản", RULE]

    if exe is None:
        lines.append("  Nhị phân    : không tìm thấy language_server (bỏ qua L3, chỉ gỡ L0)")
    else:
        lines.append(f"  Nhị phân    : {exe}")
        if bl is None:
            lines.append("  Trạng thái L3: thiếu bản sao lưu gốc xuất xưởng — không thể khôi phục L3")
        elif current_sha and current_sha == bl.original_sha256.lower():
            lines.append("  Trạng thái L3: đã là bản xuất xưởng nguyên bản, không cần sửa")
        else:
            lines.append(f"  Trạng thái L3: đang chạy bản đã vá (sha {current_sha[:12]}...)")
            lines.append(f"  Khôi phục về : bản gốc {bl.id}")
            lines.append(f"                 sao lưu chiếm {_human(bl.stored_bytes)}"
                         f", tệp gốc {_human(bl.size)}")

    if injected:
        lines.append(f"  Tầng L0     : {len(injected)} kênh đã tiêm, sẽ gỡ sạch toàn bộ")
        for st in injected[:6]:
            lines.append(f"                 {st.label}")
        if len(injected) > 6:
            lines.append(f"                 ... còn {len(injected) - 6} kênh khác")
    else:
        lines.append("  Tầng L0     : chưa tiêm, không cần xử lý")

    lines.append(THIN)
    lines.append("  Bản sao lưu xuất xưởng không bao giờ bị xóa — có thể cài lại bất cứ lúc nào")
    lines.append(RULE)
    return "\n".join(lines)


def run(exe, *, scope: str = "all", workspace=None, include_gemini: bool = False,
        all_workspaces: bool = False, assume_yes: bool = False,
        stop_app: bool = False) -> int:
    """Trả về: 0 = đã khôi phục (hoặc không cần), 1 = lỗi, 2 = chưa xác nhận."""
    bl = find_baseline(exe) if exe is not None else None

    current_sha = ""
    if exe is not None:
        try:
            current_sha = sha256(exe.read_bytes())
        except OSError:
            exe = None
            bl = None

    already = bool(bl and current_sha and current_sha == bl.original_sha256.lower())

    try:
        statuses = l0.scan(scope=scope, workspace=workspace,
                           include_gemini=include_gemini,
                           all_workspaces=all_workspaces)
    except (OSError, ValueError) as e:
        print(f"  [!] Quét kênh L0 thất bại: {e}")
        statuses = []
    injected = [s for s in statuses if s.injected]

    print(render(exe, bl, current_sha, injected))

    if already and not injected:
        print("  [OK] Hệ thống đang ở trạng thái nguyên bản xuất xưởng, không cần thay đổi.")
        return 0

    if bl is None and not already and not injected:
        print("  [X] Không có nội dung nào để khôi phục: thiếu bản gốc xuất xưởng và L0 cũng chưa tiêm.")
        print("      Hãy dùng --exe chỉ định đúng tệp nhị phân hoặc cài lại Antigravity gốc.")
        return 1

    if not assume_yes and not _ask("Tiến hành khôi phục nguyên bản ngay bây giờ? [Y/n]"):
        print("  Đã hủy, chưa chỉnh sửa bất kỳ byte nào.")
        return 2

    rc = 0

    # ---- L3: khôi phục nhị phân từ bản gốc xuất xưởng ----------------------
    if exe is not None and bl is not None and not already:
        procs = _engine.running_processes(exe)
        if procs:
            print("  [!] Antigravity vẫn đang chạy, tệp nhị phân đang bị khóa.")
            print(f"      Tiến trình: {', '.join(procs)}")
            if stop_app or (not assume_yes and _ask("Đóng tiến trình Antigravity ngay để tiếp tục? [Y/n]")):
                stopped, remaining = stop_running_processes(exe, confirm=True)
                if not stopped:
                    print(f"  [X] Không thể đóng hết tiến trình (còn lại: {', '.join(remaining)}).")
                    return 1
                print("  [OK] Đã đóng tiến trình an toàn.")
            else:
                print("      Hãy thoát hoàn toàn Antigravity và kiểm tra không còn")
                print("      language_server.exe trong Task Manager, rồi chạy lại.")
                print("      Chưa chỉnh sửa bất kỳ byte nào.")
                return 1
        print("  Đang khôi phục nhị phân L3 ...")
        ok, msg = _engine.restore(exe, bl.id, confirm=True)
        if ok:
            print(f"  [OK] Nhị phân đã trở về nguyên bản xuất xưởng ({bl.original_sha256[:12]}...)")
        else:
            print(f"  [X] Khôi phục nhị phân thất bại: {msg}")
            rc = 1
    elif already:
        print("  [=] Nhị phân đã là bản xuất xưởng, bỏ qua")

    # ---- L0: gỡ khối đánh dấu ma trận prompt -------------------------------
    if injected:
        rep = l0.restore(scope=scope, workspace=workspace,
                         include_gemini=include_gemini,
                         all_workspaces=all_workspaces, confirm=True)
        if rep.ok:
            print(f"  [OK] Đã khôi phục L0 cho {rep.written} kênh")
        else:
            print(f"  [X] Khôi phục L0 thất bại ở {len(rep.blocked)} kênh")
            for m in rep.blocked[:5]:
                print("      " + m)
            rc = 1
    else:
        print("  [=] Tầng L0 chưa tiêm, bỏ qua")

    if rc == 0:
        print()
        if exe is not None and bl is None and not already:
            print("  Hoàn tất một phần: đã gỡ L0; tầng L3 chưa khôi phục do thiếu bản sao lưu gốc.")
        else:
            print("  Hoàn tất. Hãy khởi động lại Antigravity để áp dụng.")
        print("  Muốn cài lại bản vá: nhấp đúp KhoiDong.bat")
    return rc
