#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Điểm vào dòng lệnh chính cho agy-prompt-patcher (Bản Tiếng Việt).

Hai tầng, một công cụ:

    L0  Tầng nội dung  -- UserRules dạng văn bản thuần (AGENTS.md), không giới hạn độ dài
        python agy_patcher.py scan
        python agy_patcher.py inject --yes
        python agy_patcher.py inject-restore --yes

    L3  Tầng nhị phân  -- ghi đè đẳng dài trên tệp language_server(.exe)
        python agy_patcher.py status / plan
        python agy_patcher.py apply --yes
        python agy_patcher.py restore --yes

    Trọn gói & Tiện ích
        python agy_patcher.py menu               <- Menu tương tác tiếng Việt
        python agy_patcher.py preflight          <- Tiền kiểm GO / NO-GO
        python agy_patcher.py auto --yes
        python agy_patcher.py undo --yes
        python agy_patcher.py doctor
        python agy_patcher.py verify             <- Xác minh độc lập từng byte
        python agy_patcher.py stop-app --yes     <- Đóng tiến trình Antigravity an toàn
        python agy_patcher.py gui                <- Giao diện đồ họa tiếng Việt

Mọi lệnh mặc định chỉ đọc trừ khi truyền ``--yes``. Quy ước mã thoát:
0 = thành công, 1 = lỗi, 2 = cần xác nhận.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agypatch import __version__  # noqa: E402
from agypatch import inject as l0  # noqa: E402
from agypatch import menu as menu_flow  # noqa: E402
from agypatch import quick as quick_flow  # noqa: E402
from agypatch import undo as undo_flow  # noqa: E402
from agypatch import verify as verify_mod  # noqa: E402
from agypatch.audit import render as render_audit, run_audit  # noqa: E402
from agypatch.backup import (  # noqa: E402
    find_baseline, list_backups, prune_backups, read_pristine, sha256,
)
from agypatch.config import (  # noqa: E402
    RECIPES_DIR, discover_exe, discovery_report, is_install_dir,
    running_processes, stop_running_processes, utf8_stdout,
)
from agypatch.doctor import render as render_doctor, run_doctor  # noqa: E402
from agypatch.drift import diagnose, render as render_drift  # noqa: E402
from agypatch.engine import (  # noqa: E402
    AMBIGUOUS, APPLIED, MISSING, READY, apply_plan, build_plan, restore,
)
from agypatch.preflight import render as render_preflight, run_preflight  # noqa: E402
from agypatch.recipes import RecipeError, load_recipes, select_best_recipe  # noqa: E402

DEFAULT_RECIPES = RECIPES_DIR / "2.31.2.json"


def resolve_exe(explicit: str | None) -> Path:
    exe = discover_exe(explicit)
    if exe is None:
        print("[X] Không tìm thấy tệp nhị phân language_server.")
        print("    Hãy chỉ định qua --exe <đường_dẫn> hoặc biến môi trường AGY_LANGUAGE_SERVER.")
        print()
        print("    Các vị trí đã thử (chỉ chọn tệp tồn tại và lớn hơn 10 MB):")
        report = discovery_report()
        if not report:
            print("      (Không thấy tệp nào. Có thể Antigravity cài ở thư mục riêng, hãy dùng --exe.)")
        for p, size in report:
            tag = "Thư mục cài đặt" if is_install_dir(p) else "Ngoài thư mục cài"
            print(f"      - [{tag}] {p}  ({size:,} B)")
        sys.exit(2)
    if not explicit and not is_install_dir(exe):
        print("[!] Tệp tự động phát hiện không nằm trong thư mục cài đặt chuẩn của Antigravity:")
        print(f"    {exe}")
        print("    Đây có thể là bản CLI độc lập, một số anchor có thể khác biệt.")
        print("    Nếu chắc chắn muốn vá tệp này, hãy truyền --exe trực tiếp để bỏ qua cảnh báo.")
        print()
    return exe


def resolve_recipes(explicit: str | None, exe: Path | None = None, data: bytes | None = None) -> Path:
    if explicit and explicit.lower() == "auto":
        if exe is not None and data is not None:
            p, _rs = select_best_recipe(exe, data)
            return p
    p = Path(explicit) if (explicit and explicit.lower() != "auto") else DEFAULT_RECIPES
    if not p.is_file():
        print(f"[X] Không tìm thấy tệp bộ quy tắc: {p}")
        sys.exit(2)
    return p


def make_plan(args):
    exe = resolve_exe(args.exe)
    data = exe.read_bytes()
    try:
        if getattr(args, "recipes", None) and str(args.recipes).lower() == "auto":
            rp, rs = select_best_recipe(exe, data)
        else:
            rp = resolve_recipes(args.recipes, exe, data)
            rs = load_recipes(rp)
    except RecipeError as e:
        print(f"[X] Lỗi bộ quy tắc: {e}")
        sys.exit(2)
    return exe, data, rs, build_plan(exe, data, rs)


def cmd_status(args) -> int:
    exe, _data, rs, plan = make_plan(args)
    print("=" * 98)
    print(f"  agy-prompt-patcher v{__version__} · Trạng thái chỉ đọc (L3)")
    print("=" * 98)
    print(f"  Nhị phân   : {exe}")
    print(f"  Phiên bản  : {plan.product_version}")
    print(f"  Kích thước : {plan.exe_size:,} B  ({plan.exe_size/1024/1024:.1f} MB)")
    print(f"  SHA256     : {plan.exe_sha256[:32]}...")
    print(f"  Số slot    : {plan.slot_count}")
    print(f"  Bộ quy tắc : {rs.name}  ({len(rs.recipes)} quy tắc, đang bật {len(rs.enabled)})")
    if rs.source:
        print(f"  Tệp nguồn  : {rs.source}")
    print("-" * 98)
    counts = plan.counts()
    print("  Tổng hợp   : " + ("  ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "Không có"))
    print("-" * 98)
    print(f"  {'ID':<36}{'Nhóm':<18}{'Trạng thái':<12}{'Offset':>12}{'Slot':>7}  Ghi chú")
    for a in plan.actions:
        off = f"0x{a.offset:x}" if a.offset >= 0 else "-"
        ln = str(a.length) if a.length else "-"
        print(f"  {a.recipe_id:<36}{a.group:<18}{a.status:<12}{off:>12}{ln:>7}  {a.message[:46]}")
    print("-" * 98)
    print(f"  Sẵn sàng {len(plan.ready)} · Đã áp dụng {len(plan.applied)} · Chặn {len(plan.blocking)}")
    if plan.blocking:
        print("  [!] Có hạng mục bị chặn, lệnh apply sẽ từ chối ghi. Hãy sửa bộ quy tắc trước.")
    return 0


def cmd_quick(args) -> int:
    exe, data, rs, plan = make_plan(args)
    return quick_flow.run(
        exe, data, rs, plan,
        assume_yes=args.yes,
        from_factory=getattr(args, "from_factory", False),
        stop_app=getattr(args, "stop_app", False),
    )


def cmd_undo(args) -> int:
    """Khôi phục nguyên bản 1 chạm: L3 về bản xuất xưởng, L0 gỡ khối tiêm."""
    exe = discover_exe(args.exe)
    return undo_flow.run(
        exe,
        scope=args.scope,
        workspace=args.workspace,
        include_gemini=args.include_gemini,
        all_workspaces=args.all_workspaces,
        assume_yes=args.yes,
        stop_app=getattr(args, "stop_app", False),
    )


def cmd_plan(args) -> int:
    _exe, _data, _rs, plan = make_plan(args)
    print("=" * 98)
    print("  KẾ HOẠCH VÁ L3 (chỉ xem trước, không sửa tệp)")
    print("=" * 98)
    if not plan.ready:
        print("  Không có mục READY nào.")
    for a in plan.ready:
        print(f"\n  [{a.recipe_id}]  {a.group} / {a.title}")
        print(f"    offset 0x{a.offset:x}   slot {a.length}B   mode {a.mode}")
        print(f"    - Gốc: {a.short_original}")
        print(f"    + Mới: {a.short_new}")
        if a.mode == "replace":
            print(f"    Đệm khoảng trắng: {a.length - len(a.new.rstrip(b' '))}B")
    print("\n" + "-" * 98)
    for a in plan.actions:
        if a.status != READY:
            tag = "" if a.status in (APPLIED, MISSING, AMBIGUOUS) else "  [CHẶN] "
            print(f"  {tag}{a.status:<12} {a.recipe_id:<36} {a.message[:50]}")
    print(f"\n  Tổng cộng READY {len(plan.ready)} / APPLIED {len(plan.applied)} / Chặn {len(plan.blocking)}")
    return 0


def cmd_apply(args) -> int:
    exe, data, rs, plan = make_plan(args)
    if not args.yes:
        print("[X] Lệnh ghi bắt buộc truyền --yes. Hãy chạy `plan` để xem trước.")
        return 2
    result = apply_plan(exe, data, plan, confirm=True)
    for m in result.messages:
        print("  " + m)
    if result.ok:
        print(f"\n[OK] Đã ghi {result.written} vùng vá và đọc kiểm từng byte đạt yêu cầu.")
        print(f"     Mã sao lưu : {result.backup_id}")
        print(f"     SHA256 mới : {result.new_sha256[:32]}...")
        return 0
    return 1


def cmd_restore(args) -> int:
    exe = resolve_exe(args.exe)
    if not args.yes:
        print("[X] Khôi phục bắt buộc truyền --yes.")
        return 2
    backup_id = args.id
    if getattr(args, "factory", False):
        bl = find_baseline(exe)
        if bl is None:
            print("  [X] Máy này chưa có bản sao lưu gốc xuất xưởng, không thể khôi phục về gốc.")
            print("      Hãy xuất bản gốc từ máy khác hoặc cài lại bản Antigravity gốc.")
            return 1
        backup_id = bl.id
        print(f"  Bản gốc xuất xưởng : {bl.id}")
        print(f"  SHA256 mục tiêu    : {bl.original_sha256[:16]}  ({bl.size:,} B)")
    ok, msg = restore(exe, backup_id, confirm=True, force=args.force)
    print(("  [OK] " if ok else "  [X] ") + msg)
    return 0 if ok else 1


def cmd_factory(args) -> int:
    """Xem hoặc xuất bản sao nguyên bản xuất xưởng lưu trong .agybak/."""
    exe = resolve_exe(args.exe)
    bl = find_baseline(exe)
    if bl is None:
        print("  [!] Không tìm thấy bản sao lưu gốc xuất xưởng.")
        print("      Có thể tệp nhị phân không phải bản gốc khi lần đầu vá hoặc thư mục .agybak đã bị xóa.")
        return 1
    print(f"  Mã bản gốc : {bl.id}")
    print(f"  Thời gian  : {bl.created[:19]}")
    print(f"  Kích thước : {bl.size:,} B ({bl.size / 1024 / 1024:.1f} MB)")
    print(f"  SHA256     : {bl.original_sha256}")
    print(f"  Chế độ lưu : {bl.mode}")

    if not args.export:
        print("\n  Thêm --export <đường_dẫn> để xuất bản sao lưu trữ độc lập.")
        return 0

    try:
        data = read_pristine(exe, bl)
    except (OSError, ValueError) as e:
        print(f"  [X] Xuất tệp thất bại: {e}")
        return 1
    out = Path(args.export).expanduser()
    if out.is_dir():
        out = out / f"{exe.stem}-{bl.original_sha256[:12]}{exe.suffix}"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    got = sha256(out.read_bytes())
    ok = got == bl.original_sha256
    print(f"\n  Đã xuất  : {out}")
    print(f"  Kiểm tra : {'ĐẠT' if ok else 'LỖI'}  {got[:16]}")
    return 0 if ok else 1


def cmd_backups(args) -> int:
    exe = resolve_exe(args.exe)
    items = list_backups(exe)
    if not items:
        print("  Chưa có bản sao lưu nào.")
        return 0
    print(f"  {'ID':<34}{'Thời gian tạo':<22}{'Dung lượng':>12}{'Vùng vá':>9}  {'Chế độ':<8}Ghi chú")
    for b in items:
        tag = "Bản gốc xuất xưởng (không xóa)" if b.is_baseline else ""
        print(f"  {b.id:<34}{b.created[:19]:<22}{b.stored_bytes:>12,}{b.patches:>9}  {b.mode:<8}{tag}")
    total = sum(b.stored_bytes for b in items)
    print(f"\n  Tổng {len(items)} bản, chiếm {total:,} B ({total / 1024 / 1024:.1f} MB)")
    bl = find_baseline(exe)
    if bl is None:
        print("  [!] Không có bản gốc xuất xưởng — hiện không thể khôi phục về nguyên bản.")
    else:
        print(f"  Bản gốc xuất xưởng: {bl.id}  sha256 {bl.original_sha256[:16]}")

    if args.prune:
        if not args.yes:
            print("\n  [X] Lệnh --prune sẽ xóa các bản sao lưu cũ, bắt buộc truyền --yes.")
            return 2
        removed, freed = prune_backups(exe, keep=args.keep)
        if not removed:
            print(f"  Không có bản dư cần dọn (đang giữ {args.keep} bản).")
            return 0
        print(f"  Đã xóa {len(removed)} bản sao lưu cũ, giải phóng {freed:,} B"
              f" ({freed / 1024 / 1024:.1f} MB)")
        print(f"  Đang giữ lại: {', '.join(b.id for b in list_backups(exe))}")
    return 0


def cmd_recipes(args) -> int:
    files = sorted(RECIPES_DIR.glob("*.json"))
    if not files:
        print("  Không có tệp bộ quy tắc nào.")
        return 0
    for p in files:
        try:
            rs = load_recipes(p)
            print(f"  {p.name:<34} name={rs.name:<24} min_ver={rs.min_version or '-':<8} "
                  f"tổng {len(rs.recipes):>2} / bật {len(rs.enabled):>2}")
        except RecipeError as e:
            print(f"  {p.name:<34} [Không hợp lệ] {e}")
    return 0


def cmd_doctor(args) -> int:
    exe = resolve_exe(args.exe)
    data = exe.read_bytes()
    rp = resolve_recipes(args.recipes, exe, data)
    try:
        statuses = l0.scan(all_workspaces=True)
    except Exception:
        statuses = []
    layers = run_doctor(exe, data, rp, l0_statuses=statuses)
    print(render_doctor(layers, as_json=args.json))
    return 0 if all(x.ok for x in layers) else 1


def cmd_verify(args) -> int:
    """Xác minh triển khai độc lập từng byte cho cả L3 và L0."""
    exe = resolve_exe(args.exe)
    result = {
        "binary": verify_mod.verify_binary(exe),
        "l0": verify_mod.verify_l0(getattr(args, "workspace", None)),
    }
    result["ok"] = result["binary"]["ok"] and result["l0"]["ok"]
    print(verify_mod.render(result, as_json=getattr(args, "json", False)))
    return 0 if result["ok"] else 1


def cmd_stop_app(args) -> int:
    """Kiểm tra và đóng an toàn tiến trình Antigravity / language_server."""
    exe = discover_exe(args.exe)
    probe = exe if exe is not None else Path("language_server.exe")
    procs = running_processes(probe)
    if not procs:
        print("[OK] Không có tiến trình Antigravity / language_server nào đang chạy.")
        return 0
    print(f"[!] Đang chạy: {', '.join(procs)}")
    if not args.yes:
        print("[X] Để đóng các tiến trình trên, hãy truyền thêm --yes.")
        return 2
    ok, rem = stop_running_processes(probe, confirm=True)
    if ok:
        print("[OK] Đã đóng toàn bộ tiến trình Antigravity an toàn.")
        return 0
    print(f"[X] Không thể đóng hết tiến trình (còn lại: {', '.join(rem)}).")
    return 1


# --------------------------------------------------------------------------- L0 layer
def l0_kwargs(args) -> dict:
    return {
        "scope": getattr(args, "scope", "all"),
        "workspace": getattr(args, "workspace", None),
        "payload_name": getattr(args, "payload", None),
        "include_gemini": getattr(args, "include_gemini", False),
        "all_workspaces": getattr(args, "all_workspaces", False),
    }


def cmd_scan(args) -> int:
    statuses = l0.scan(**l0_kwargs(args))
    print(l0.render_scan(statuses, as_json=getattr(args, "json", False)))
    return 0 if all(s.budget_ok for s in statuses) else 1


def cmd_inject(args) -> int:
    kw = l0_kwargs(args)
    kw["position"] = getattr(args, "position", "append")
    rep = l0.inject(**kw, confirm=args.yes)
    print(l0.render_report(rep, dry_run=not args.yes))
    if not rep.ok:
        return 1
    return 0 if args.yes else 2


def cmd_inject_restore(args) -> int:
    kw = l0_kwargs(args)
    rep = l0.restore(
        scope=kw["scope"], workspace=kw["workspace"],
        include_gemini=kw["include_gemini"], all_workspaces=kw["all_workspaces"],
        confirm=args.yes,
    )
    print(l0.render_report(rep, dry_run=not args.yes))
    if not rep.ok:
        return 1
    return 0 if args.yes else 2


def cmd_auto(args) -> int:
    """Triển khai trọn gói cả 2 tầng L0 + L3 với quy ước mã thoát chặt 0/1/2."""
    if not args.yes:
        print("[X] Lệnh auto thực hiện ghi tệp, bắt buộc truyền --yes.")
        print("    Hãy chạy kiểm tra chỉ đọc trước: scan / plan / preflight / doctor")
        return 2

    kw = l0_kwargs(args)
    kw["position"] = getattr(args, "position", "append")

    # ---- Tiền kiểm cả L0 và L3 trước khi đụng vào bất kỳ tệp nào -----------
    dry_l0 = l0.inject(**kw, confirm=False)
    if not dry_l0.ok:
        print(l0.render_report(dry_l0, dry_run=True))
        print("[X] Tiền kiểm L0 thất bại, chưa chỉnh sửa bất kỳ tệp nào.")
        return 1

    try:
        exe = resolve_exe(args.exe)
        data = exe.read_bytes()
        if getattr(args, "recipes", None) and str(args.recipes).lower() == "auto":
            rp, rs = select_best_recipe(exe, data)
        else:
            rp = resolve_recipes(args.recipes, exe, data)
            rs = load_recipes(rp)
    except RecipeError as e:
        print(f"[X] Lỗi bộ quy tắc: {e}")
        return 1

    plan = build_plan(exe, data, rs)
    missing = [a for a in plan.actions if a.status == MISSING]
    bl = find_baseline(exe)
    is_factory = sha256(data).lower() in quick_flow.factory_shas()
    needs_reset = bool(
        getattr(args, "from_factory", False)
        and bl is not None
        and not is_factory
        and (missing or plan.ready)
    )
    already_l3 = bool(not plan.ready and not needs_reset and plan.applied and not missing)

    if plan.blocking:
        print(f"[X] Tầng L3 có {len(plan.blocking)} hạng mục bị chặn, chưa sửa tệp nào.")
        return 1
    if not already_l3 and not plan.ready and not needs_reset:
        print("[X] Tầng L3 không có quy tắc sẵn sàng ghi (bộ quy tắc có thể lệch phiên bản), chưa sửa tệp nào.")
        return 1
    if not already_l3:
        from agypatch import config as _cfg
        procs = _cfg.running_processes(exe)
        if procs:
            if getattr(args, "stop_app", False):
                ok_stop, rem = _cfg.stop_running_processes(exe, confirm=True)
                if not ok_stop:
                    print(f"[X] Không thể đóng hết tiến trình Antigravity (còn: {', '.join(rem)}), chưa sửa tệp nào.")
                    return 1
            else:
                print("[X] Antigravity vẫn đang chạy nên không thể ghi tầng L3, chưa sửa tệp nào:")
                print("    Tiến trình: " + ", ".join(procs))
                print("    Hãy thoát hoàn toàn Antigravity (hoặc thêm --stop-app) rồi chạy lại.")
                return 1

    # ---- L0: UserRules -----------------------------------------------------
    rep = l0.inject(**kw, confirm=True)
    print(l0.render_report(rep, dry_run=False))
    if not rep.ok:
        print("[X] Tiêm L0 thất bại, đã dừng trước khi chạm vào tệp nhị phân.")
        return 1

    # ---- L3: vá nhị phân đẳng dài -----------------------------------------
    print("-" * 96)
    print("  TẦNG L3 · NHỊ PHÂN")
    if already_l3:
        print("  [=] Tầng L3 đã ở trạng thái triển khai mới nhất của bộ quy tắc hiện tại, không cần ghi lại.")
        print(f"\n[OK] Cả 2 tầng đã ở trạng thái mới nhất: L0 ghi {rep.written} kênh · L3 có {len(plan.applied)} mục đang hiệu lực.")
        return 0

    if needs_reset and bl is not None:
        ok, msg = restore(exe, bl.id, confirm=True)
        if not ok:
            print(f"  [X] Khôi phục bản gốc xuất xưởng thất bại: {msg}")
            return 1
        data = exe.read_bytes()
        plan = build_plan(exe, data, rs)
    result = apply_plan(exe, data, plan, confirm=True)
    for m in result.messages:
        print("  " + m)
    if result.ok:
        print(f"\n[OK] Triển khai 2 tầng hoàn tất: L0 ghi {rep.written} kênh · L3 ghi {result.written} vùng vá.")
        print("     Hãy khởi động lại Antigravity, sau đó chạy `python agy_patcher.py verify` để kiểm chứng.")
        return 0
    print("\n[!] Tầng L0 đã xong nhưng tầng L3 chưa ghi được (thường do tiến trình đang chạy hoặc bị chặn).")
    print("    Thoát hoàn toàn Antigravity rồi chạy riêng: python agy_patcher.py apply --yes")
    return 1


def cmd_preflight(args) -> int:
    """Tiền kiểm chỉ đọc GO / NO-GO. 0 = GO, 1 = NO-GO."""
    exe = resolve_exe(args.exe)
    rp = resolve_recipes(args.recipes, exe, exe.read_bytes())
    pf = run_preflight(exe, rp, **l0_kwargs(args))
    print(render_preflight(pf, as_json=getattr(args, "json", False)))
    return 0 if pf.go else 1


def cmd_audit(args) -> int:
    """Kiểm toán an toàn trước khi triển khai. 0 = đạt, 1 = NO-GO."""
    exe = resolve_exe(args.exe)
    rps = args.recipes or [str(DEFAULT_RECIPES)]
    res = run_audit(exe, rps, expect_sha=args.expect_sha,
                    allow_modified=args.allow_modified,
                    allow_running=args.allow_running)
    text = render_audit(res, as_json=getattr(args, "json", False))
    print(text)
    if getattr(args, "out", None):
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8")
        print(f"\nĐã lưu báo cáo tại: {p}")
    return 0 if res.verdict != "NO-GO" else 1


def cmd_drift(args) -> int:
    """Chẩn đoán sai lệch anchor trên bản build mới (chỉ đọc)."""
    exe = resolve_exe(args.exe)
    rps = args.recipes or [str(DEFAULT_RECIPES)]
    rows = diagnose(exe, rps, top=args.top, limit=args.limit)
    print(render_drift(rows, as_json=getattr(args, "json", False)))
    return 0


def cmd_menu(args) -> int:
    return menu_flow.run_menu(exe_arg=args.exe, recipes_arg=args.recipes)


def cmd_gui(args) -> int:
    try:
        from agypatch.gui import launch
    except Exception as e:
        print(f"[X] Giao diện đồ họa không khả dụng (thiếu tkinter hoặc môi trường không có màn hình): {e}")
        print("    Hãy dùng menu console hoặc dòng lệnh: python agy_patcher.py menu")
        return 2
    launch(exe=args.exe, recipes=args.recipes)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agy_patcher.py",
        description="Công cụ vá prompt 2 tầng cho Antigravity (L0 UserRules + L3 nhị phân đẳng dài) · Tiếng Việt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Bắt đầu nhanh : menu | gui | quick --from-factory | auto --yes --all-workspaces\n"
            "Tiền kiểm     : preflight (chỉ đọc GO/NO-GO, mã thoát 0=GO, 1=NO-GO)\n"
            "Tầng L0       : scan / inject --yes / inject-restore --yes\n"
            "Tầng L3       : status / plan / apply --yes / restore --yes / backups / factory\n"
            "Xác minh      : doctor / verify / audit / drift\n"
            "Khôi phục gốc : undo --yes (đưa L3 về bản xuất xưởng + gỡ L0)\n"
            "Tiến trình    : stop-app --yes (đóng an toàn Antigravity đang chạy)"
        ),
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command")

    def common(sp):
        sp.add_argument("--exe", help="Đường dẫn tệp language_server (mặc định tự tìm / AGY_LANGUAGE_SERVER)")
        sp.add_argument("--recipes", help=f"Bộ quy tắc JSON hoặc 'auto' để tự chọn (mặc định {DEFAULT_RECIPES.name})")

    def l0_common(sp):
        sp.add_argument("--scope", choices=("all", "global", "project"), default="all",
                        help="Phạm vi tiêm L0 (mặc định all: toàn cục + dự án)")
        sp.add_argument("--workspace", help="Thư mục gốc workspace cho kênh dự án (mặc định thư mục hiện tại)")
        sp.add_argument("--all-workspaces", action="store_true",
                        help="Áp dụng cho toàn bộ workspace mở gần đây (đọc từ storage.json)")
        sp.add_argument("--payload", help=f"Tệp ma trận prompt (mặc định payloads/{l0.DEFAULT_PAYLOAD})")
        sp.add_argument("--include-gemini", action="store_true",
                        help="Xử lý thêm ~/.gemini/GEMINI.md (chỉ khi tệp đã tồn tại)")

    l0_cmds = ("scan", "inject", "inject-restore", "auto", "preflight", "undo")
    for name, fn, helptext in (
        ("menu", cmd_menu, "Mở menu điều khiển tương tác tiếng Việt trên console"),
        ("preflight", cmd_preflight, "Tiền kiểm chỉ đọc trước triển khai: GO / NO-GO (mã thoát 0/1)"),
        ("scan", cmd_scan, "Radar tầng L0 (chỉ đọc): kiểm tra kênh tồn tại / trạng thái tiêm / ngân sách"),
        ("inject", cmd_inject, "Tiêm tăng dần ma trận L0 (--yes để ghi; bảo toàn 100% nội dung gốc)"),
        ("inject-restore", cmd_inject_restore, "Khôi phục tầng L0: tách khối đánh dấu hoặc trả bản sao lưu (--yes)"),
        ("auto", cmd_auto, "Triển khai trọn gói 2 tầng không tương tác (L0 + L3; bắt buộc --yes)"),
        ("status", cmd_status, "Tổng quan tầng L3 (chỉ đọc): thông tin nhị phân + trạng thái từng quy tắc"),
        ("quick", cmd_quick, "Cài đặt nhanh L3: hiển thị tỉ lệ khớp -> xác nhận -> tự sao lưu & ghi"),
        ("undo", cmd_undo, "Khôi phục nguyên bản xuất xưởng cả L3 + L0 (xem trạng thái -> xác nhận)"),
        ("plan", cmd_plan, "Xem trước kế hoạch vá L3 (chỉ đọc): liệt kê từng vùng gốc / mới"),
        ("apply", cmd_apply, "Áp dụng vá L3 (bắt buộc --yes; tự sao lưu + đọc kiểm từng byte)"),
        ("restore", cmd_restore, "Khôi phục nhị phân L3 từ sao lưu (--factory để về bản xuất xưởng; --yes)"),
        ("backups", cmd_backups, "Liệt kê bản sao lưu trong .agybak/, đánh dấu bản gốc xuất xưởng"),
        ("factory", cmd_factory, "Xem hoặc xuất bản sao nhị phân xuất xưởng (--export PATH)"),
        ("recipes", cmd_recipes, "Liệt kê các bộ quy tắc JSON hiện có"),
        ("doctor", cmd_doctor, "Tự kiểm 6 lớp (chỉ đọc): nhị phân / quy tắc / kế hoạch / tiến trình / L3 / L0"),
        ("verify", cmd_verify, "Xác minh độc lập từng byte cho cả L3 và L0 (chỉ đọc)"),
        ("stop-app", cmd_stop_app, "Kiểm tra và đóng an toàn tiến trình Antigravity đang chạy (--yes)"),
        ("gui", cmd_gui, "Mở giao diện đồ họa tiếng Việt (Tkinter 3 tab)"),
    ):
        sp = sub.add_parser(name, help=helptext)
        if name not in ("scan", "inject", "inject-restore", "stop-app"):
            common(sp)
        if name == "stop-app":
            sp.add_argument("--exe", help="Đường dẫn language_server (tùy chọn)")
        if name == "verify":
            sp.add_argument("--workspace", help="Thư mục workspace cần kiểm tra L0 (mặc định thư mục hiện tại)")
        if name in l0_cmds:
            l0_common(sp)
        if name in ("apply", "quick", "inject", "inject-restore", "auto", "undo", "stop-app"):
            sp.add_argument("--yes", action="store_true", help="Xác nhận thực hiện thao tác ghi/đóng")
        if name in ("quick", "auto", "undo"):
            sp.add_argument("--stop-app", action="store_true",
                            help="Tự đóng tiến trình Antigravity nếu đang khóa tệp (chỉ khi đã xác nhận)")
        if name in ("quick", "auto"):
            sp.add_argument("--from-factory", action="store_true",
                            help="Nếu đang có bản vá cũ và còn bản gốc xuất xưởng, hoàn gốc trước rồi vá bản mới")
        if name in ("inject", "auto"):
            sp.add_argument("--position", choices=("append", "prepend"), default="append",
                            help="Vị trí chèn L0: append cuối tệp (mặc định) / prepend đầu tệp")
        if name == "restore":
            sp.add_argument("--yes", action="store_true", help="Xác nhận khôi phục")
            sp.add_argument("--id", help="Mã bản sao lưu cụ thể (mặc định mới nhất)")
            sp.add_argument("--factory", action="store_true", help="Khôi phục thẳng về bản gốc xuất xưởng")
            sp.add_argument("--force", action="store_true", help="Bỏ qua kiểm tra patched hash không khớp")
        if name == "factory":
            sp.add_argument("--export", metavar="PATH", help="Xuất bản sao nhị phân gốc xuất xưởng ra tệp")
        if name == "backups":
            sp.add_argument("--prune", action="store_true",
                            help="Dọn các bản sao lưu cũ, chỉ giữ --keep bản mới nhất (không xóa bản gốc)")
            sp.add_argument("--keep", type=int, default=1, help="Số bản giữ lại (mặc định 1)")
            sp.add_argument("--yes", action="store_true", help="Xác nhận xóa")
        if name in ("doctor", "scan", "preflight", "verify"):
            sp.add_argument("--json", action="store_true", help="Xuất định dạng JSON cho script")
        sp.set_defaults(func=fn)

    # ---- Lệnh kiểm toán & chẩn đoán phiên bản mới --------------------------
    for name, fn, helptext in (
        ("audit", cmd_audit, "Kiểm toán an toàn trước khi triển khai lên máy khác (0=đạt, 1=NO-GO)"),
        ("drift", cmd_drift, "Chẩn đoán sai lệch anchor khi cập nhật phiên bản mới và gợi ý anchor"),
    ):
        sp = sub.add_parser(name, help=helptext)
        sp.add_argument("--exe", help="Đường dẫn language_server (mặc định tự tìm)")
        sp.add_argument("--recipes", action="append", help="Tệp bộ quy tắc JSON (có thể truyền nhiều lần)")
        sp.add_argument("--json", action="store_true", help="Xuất JSON")
        if name == "audit":
            sp.add_argument("--expect-sha", help="Tiền tố SHA256 kỳ vọng để khóa đúng bản cài đặt")
            sp.add_argument("--allow-modified", action="store_true",
                            help="Chỉ cảnh báo thay vì chặn khi không khớp bản gốc")
            sp.add_argument("--allow-running", action="store_true",
                            help="Chỉ cảnh báo khi tiến trình vẫn đang chạy")
            sp.add_argument("--out", help="Lưu báo cáo ra tệp (.md hoặc .json)")
        else:
            sp.add_argument("--top", type=int, default=3, help="Số ứng viên gợi ý cho mỗi quy tắc")
            sp.add_argument("--limit", type=int, default=0, help="Giới hạn số quy tắc chẩn đoán (0=tất cả)")
        sp.set_defaults(func=fn)
    return p


def main() -> int:
    utf8_stdout()
    p = build_parser()
    args = p.parse_args()
    if not args.command:
        if getattr(sys, "frozen", False):
            try:
                from agypatch.gui import launch
                launch()
                return 0
            except Exception:
                return menu_flow.run_menu()
        p.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
