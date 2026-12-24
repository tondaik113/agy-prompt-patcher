# -*- coding: utf-8 -*-
"""Menu điều khiển tương tác tiếng Việt trên console cho agy-prompt-patcher."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import __version__
from . import audit as audit_mod
from . import backup as backup_mod
from . import doctor as doctor_mod
from . import drift as drift_mod
from . import engine as engine_mod
from . import inject as l0
from . import preflight as preflight_mod
from . import quick as quick_flow
from . import undo as undo_flow
from . import verify as verify_mod
from .config import (
    RECIPES_DIR,
    discover_exe,
    product_version,
    running_processes,
    stop_running_processes,
)
from .recipes import RecipeError, load_recipes, select_best_recipe

RULE = "=" * 72
THIN = "-" * 72


def _pause() -> None:
    try:
        input("\n  Nhấn Enter để quay lại menu...")
    except (EOFError, KeyboardInterrupt):
        print()


def _ask(question: str) -> bool:
    try:
        ans = input(f"  {question} ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return ans in ("", "y", "yes", "c", "co", "có")


def _resolve_recipe(exe: Path | None, explicit: str | None) -> Path:
    if explicit and explicit.lower() != "auto":
        return Path(explicit)
    if exe is not None and exe.is_file():
        try:
            rp, _rs = select_best_recipe(exe, exe.read_bytes())
            return rp
        except (RecipeError, OSError):
            pass
    default = RECIPES_DIR / "2.31.2.json"
    if default.is_file():
        return default
    files = sorted(RECIPES_DIR.glob("*.json"))
    if files:
        return files[-1]
    raise RecipeError(f"Không tìm thấy bộ quy tắc trong {RECIPES_DIR}")


def run_menu(exe_arg: str | None = None, recipes_arg: str | None = None) -> int:
    while True:
        os.system("cls" if os.name == "nt" else "clear")
        exe = discover_exe(exe_arg)
        try:
            rp = _resolve_recipe(exe, recipes_arg)
            rp_label = rp.name
        except RecipeError as e:
            rp = None
            rp_label = f"Lỗi ({e})"

        procs = running_processes(exe) if exe is not None else []
        ver = product_version(exe) if exe is not None else "-"
        bl = backup_mod.find_baseline(exe) if exe is not None else None

        print(RULE)
        print(f"  ANTIGRAVITY PROMPT PATCHER v{__version__} · BẢN TIẾNG VIỆT")
        print(RULE)
        print(f"  Nhị phân    : {exe if exe else '[Chưa tìm thấy — chọn mục 9 hoặc dùng --exe]'}")
        print(f"  Phiên bản   : {ver}    |  Bộ quy tắc: {rp_label}")
        print(f"  Bản gốc     : {('Đã khóa ' + bl.id[:15] + '...') if bl else 'Chưa tạo (tự tạo khi vá lần đầu)'}")
        print(f"  Tiến trình  : {('Đang chạy: ' + ', '.join(procs)) if procs else 'Không bị khóa (sẵn sàng)'}")
        print(THIN)
        print("  [1] Cài đặt trọn gói 2 lớp (L3 nhị phân + L0 UserRules + Xác minh)")
        print("  [2] Khôi phục nguyên bản xuất xưởng (L3 + L0)")
        print("  [3] Tiền kiểm (Preflight) + Tự kiểm 6 lớp (Doctor) + Xác minh từng byte")
        print("  [4] Chỉ tiêm / cập nhật tầng L0 (UserRules cho tất cả workspace)")
        print("  [5] Chỉ gỡ tầng L0 (khôi phục UserRules gốc)")
        print("  [6] Chẩn đoán sai lệch anchor (Drift) & Kiểm toán bảo mật (Audit)")
        print("  [7] Quản lý sao lưu / Dọn bản cũ / Xuất bản gốc xuất xưởng")
        print("  [8] Đóng tiến trình Antigravity đang chạy (có xác nhận)")
        print("  [9] Mở giao diện đồ họa (GUI Tiếng Việt)")
        print("  [0] Thoát")
        print(THIN)

        try:
            choice = input("  Chọn chức năng [0-9]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        print()
        if choice == "0":
            return 0

        if choice == "1":
            if exe is None or rp is None:
                print("  [X] Thiếu tệp nhị phân language_server hoặc bộ quy tắc.")
                _pause()
                continue
            rs = load_recipes(rp)
            data = exe.read_bytes()
            plan = engine_mod.build_plan(exe, data, rs)
            rc = quick_flow.run(exe, data, rs, plan, assume_yes=False, from_factory=True)
            if rc == 0:
                print("\n  [*] Đang cập nhật tầng L0 (UserRules cho toàn bộ workspace gần đây)...")
                rep = l0.inject(scope="all", all_workspaces=True, confirm=True)
                print(l0.render_report(rep, dry_run=False))
                print("\n  [*] Chạy xác minh độc lập từng byte...")
                res = {"binary": verify_mod.verify_binary(exe), "l0": verify_mod.verify_l0()}
                res["ok"] = res["binary"]["ok"] and res["l0"]["ok"]
                print(verify_mod.render(res))
            _pause()

        elif choice == "2":
            undo_flow.run(exe, scope="all", all_workspaces=True, include_gemini=True, assume_yes=False)
            _pause()

        elif choice == "3":
            if exe is None or rp is None:
                print("  [X] Chưa tìm thấy tệp nhị phân language_server.")
                _pause()
                continue
            pf = preflight_mod.run_preflight(exe, rp, all_workspaces=True)
            print(preflight_mod.render(pf))
            print()
            statuses = l0.scan(all_workspaces=True)
            layers = doctor_mod.run_doctor(exe, exe.read_bytes(), rp, l0_statuses=statuses)
            print(doctor_mod.render(layers))
            print()
            res = {"binary": verify_mod.verify_binary(exe), "l0": verify_mod.verify_l0()}
            res["ok"] = res["binary"]["ok"] and res["l0"]["ok"]
            print(verify_mod.render(res))
            _pause()

        elif choice == "4":
            print(l0.render_scan(l0.scan(scope="all", all_workspaces=True)))
            print()
            dry = l0.inject(scope="all", all_workspaces=True, confirm=False)
            print(l0.render_report(dry, dry_run=True))
            if dry.ok and _ask("Xác nhận ghi tầng L0 cho các kênh trên? [Y/n]"):
                rep = l0.inject(scope="all", all_workspaces=True, confirm=True)
                print(l0.render_report(rep, dry_run=False))
            _pause()

        elif choice == "5":
            dry = l0.restore(scope="all", all_workspaces=True, include_gemini=True, confirm=False)
            print(l0.render_report(dry, dry_run=True))
            if dry.ok and _ask("Xác nhận khôi phục tầng L0 về nguyên bản? [Y/n]"):
                rep = l0.restore(scope="all", all_workspaces=True, include_gemini=True, confirm=True)
                print(l0.render_report(rep, dry_run=False))
            _pause()

        elif choice == "6":
            if exe is None or rp is None:
                print("  [X] Chưa tìm thấy tệp nhị phân language_server.")
                _pause()
                continue
            ares = audit_mod.run_audit(exe, [rp], allow_running=True)
            print(audit_mod.render(ares))
            print()
            drows = drift_mod.diagnose(exe, [rp], top=3)
            print(drift_mod.render(drows))
            _pause()

        elif choice == "7":
            if exe is None:
                print("  [X] Chưa tìm thấy tệp nhị phân language_server.")
                _pause()
                continue
            items = backup_mod.list_backups(exe)
            if not items:
                print("  Chưa có bản sao lưu nào trong .agybak/.")
            else:
                print(f"  {'Mã sao lưu':<34}{'Thời gian':<22}{'Dung lượng':>12}{'Vùng vá':>9}  {'Chế độ':<8}Ghi chú")
                for b in items:
                    tag = "Bản gốc xuất xưởng (không xóa)" if b.is_baseline else ""
                    print(f"  {b.id:<34}{b.created[:19]:<22}{b.stored_bytes:>12,}{b.patches:>9}  {b.mode:<8}{tag}")
                if len(items) > 1 and _ask("Dọn các bản sao lưu cũ (vẫn giữ bản mới nhất + bản gốc xuất xưởng)? [Y/n]"):
                    removed, freed = backup_mod.prune_backups(exe, keep=1)
                    print(f"  [OK] Đã xóa {len(removed)} bản cũ, giải phóng {freed:,} B.")
            _pause()

        elif choice == "8":
            if exe is None:
                print("  [X] Chưa tìm thấy tệp nhị phân language_server.")
            else:
                cur = running_processes(exe)
                if not cur:
                    print("  [OK] Không có tiến trình Antigravity / language_server nào đang chạy.")
                else:
                    print(f"  Đang phát hiện tiến trình: {', '.join(cur)}")
                    if _ask("Xác nhận đóng toàn bộ tiến trình trên? [Y/n]"):
                        ok, rem = stop_running_processes(exe, confirm=True)
                        if ok:
                            print("  [OK] Đã đóng toàn bộ tiến trình an toàn.")
                        else:
                            print(f"  [!] Vẫn còn tiến trình chưa đóng: {', '.join(rem)}")
            _pause()

        elif choice == "9":
            try:
                from .gui import launch
                launch(exe=str(exe) if exe else exe_arg, recipes=str(rp) if rp else recipes_arg)
            except Exception as e:
                print(f"  [X] Không mở được giao diện đồ họa: {e}")
                _pause()
        else:
            print("  [!] Vui lòng chọn số từ 0 đến 9.")
            _pause()
