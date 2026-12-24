# -*- coding: utf-8 -*-
"""Giao diện đồ họa Tkinter tiếng Việt hoàn chỉnh cho agy-prompt-patcher.

Bao gồm 3 tab chuyên biệt:
  1. Tầng L3 (Nhị phân language_server) — quét, bật/tắt quy tắc, xem trước, vá, khôi phục gốc, xuất bản gốc
  2. Tầng L0 (UserRules AGENTS.md) — quét kênh, quản lý ngân sách, tiêm / gỡ L0 cho toàn bộ workspace
  3. Trọn gói & Chẩn đoán — Cài 1 chạm L3+L0, Khôi phục 1 chạm, Preflight, Doctor 6 lớp, Verify từng byte, Drift, Sao lưu
"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__
from . import audit as audit_mod
from . import doctor as doctor_mod
from . import drift as drift_mod
from . import inject as l0
from . import preflight as preflight_mod
from . import verify as verify_mod
from .backup import (
    find_baseline,
    list_backups,
    prune_backups,
    read_pristine,
    sha256,
)
from .config import (
    RECIPES_DIR,
    discover_exe,
    running_processes,
    stop_running_processes,
)
from .engine import READY, apply_plan, build_plan, restore
from .recipes import RecipeError, load_recipes, select_best_recipe


class App:
    def __init__(self, root: tk.Tk, exe_arg: str | None, recipes_arg: str | None):
        self.root = root
        self.exe_arg = exe_arg
        self.recipes_arg = recipes_arg
        self.enabled_overrides: dict[str, bool] = {}
        self.plan = None
        self.rs = None
        self.exe: Path | None = None
        self.data = b""

        root.title(f"Antigravity Prompt Patcher v{__version__} · Tiếng Việt")
        root.geometry("1160x780")
        root.minsize(960, 660)

        try:
            style = ttk.Style()
            if "vista" in style.theme_names():
                style.theme_use("vista")
            elif "clam" in style.theme_names():
                style.theme_use("clam")
        except Exception:
            pass

        # ---- Thanh chọn tệp & bộ quy tắc chung -----------------------------
        top = ttk.Frame(root, padding=(10, 10, 10, 6))
        top.pack(fill="x")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="Tệp nhị phân:").grid(row=0, column=0, sticky="w")
        self.exe_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.exe_var).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(top, text="Chọn tệp...", command=self.pick_exe).grid(row=0, column=2, padx=2)
        ttk.Button(top, text="Tự động tìm", command=self.auto_find_exe).grid(row=0, column=3, padx=2)
        ttk.Button(top, text="Làm mới", command=self.refresh).grid(row=0, column=4, padx=2)

        ttk.Label(top, text="Bộ quy tắc:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.recipe_var = tk.StringVar()
        self.recipe_box = ttk.Combobox(top, textvariable=self.recipe_var, width=48, state="readonly")
        self.recipe_box.grid(row=1, column=1, sticky="w", padx=6, pady=(8, 0))
        self.recipe_box.bind("<<ComboboxSelected>>", self._on_recipe_changed)
        ttk.Button(top, text="Tự chọn tốt nhất", command=self.auto_select_recipe).grid(row=1, column=2, padx=2, pady=(8, 0))
        ttk.Button(top, text="Tải lại DS", command=self.load_recipe_list).grid(row=1, column=3, padx=2, pady=(8, 0))
        ttk.Button(top, text="Đóng Antigravity", command=self.stop_app_ui).grid(row=1, column=4, padx=2, pady=(8, 0))

        self.info_var = tk.StringVar(value="Chưa quét mục tiêu")
        ttk.Label(top, textvariable=self.info_var, foreground="#444").grid(
            row=2, column=0, columnspan=5, sticky="w", pady=(8, 0))

        # ---- Notebook 3 tab ------------------------------------------------
        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(4, 6))

        self._build_l3_tab()
        self._build_l0_tab()
        self._build_ops_tab()

        # ---- Khung nhật ký chung ------------------------------------------
        logf = ttk.LabelFrame(root, text="Nhật ký thao tác", padding=6)
        logf.pack(fill="x", padx=10, pady=(0, 10))
        log_top = ttk.Frame(logf)
        log_top.pack(fill="both", expand=True)
        self.log = tk.Text(log_top, height=9, wrap="word", font=("Consolas", 9))
        log_vs = ttk.Scrollbar(log_top, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=log_vs.set, state="disabled")
        self.log.pack(side="left", fill="both", expand=True)
        log_vs.pack(side="right", fill="y")

        log_bar = ttk.Frame(logf)
        log_bar.pack(fill="x", pady=(4, 0))
        ttk.Button(log_bar, text="Sao chép nhật ký", command=self.copy_log).pack(side="right", padx=2)
        ttk.Button(log_bar, text="Xóa nhật ký", command=self.clear_log).pack(side="right", padx=2)

        # ---- Khởi tạo dữ liệu ---------------------------------------------
        self.load_recipe_list()
        exe = discover_exe(exe_arg)
        self.exe_var.set(str(exe) if exe else "")
        self.refresh()
        self.refresh_l0()

    # ------------------------------------------------------------------ UI builders
    def _build_l3_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  Tầng L3 · Nhị phân  ")

        cols = ("on", "id", "group", "status", "offset", "length", "note")
        mid = ttk.Frame(tab)
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="browse")
        headings = {
            "on": ("Bật", 48), "id": ("Mã quy tắc", 250), "group": ("Nhóm", 130),
            "status": ("Trạng thái", 105), "offset": ("Offset", 105),
            "length": ("Slot", 65), "note": ("Mô tả / Ghi chú", 340),
        }
        for c in cols:
            self.tree.heading(c, text=headings[c][0])
            self.tree.column(c, width=headings[c][1], anchor="w")
        vs = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.tag_configure("ready", foreground="#0a6b3d")
        self.tree.tag_configure("bad", foreground="#b3261e")
        self.tree.tag_configure("muted", foreground="#666")

        bar = ttk.Frame(tab, padding=(0, 8, 0, 0))
        bar.pack(fill="x")
        ttk.Button(bar, text="Xem trước L3", command=self.preview).pack(side="left", padx=3)
        ttk.Button(bar, text="Áp dụng vá L3", command=self.apply).pack(side="left", padx=3)
        ttk.Button(bar, text="Khôi phục bản gốc L3", command=self.restore).pack(side="left", padx=3)
        ttk.Button(bar, text="Xuất bản gốc (.exe)", command=self.export_factory).pack(side="left", padx=3)
        self.summary_var = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.summary_var).pack(side="right", padx=6)

    def _build_l0_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  Tầng L0 · UserRules  ")

        opts = ttk.Frame(tab)
        opts.pack(fill="x", pady=(0, 8))
        opts.columnconfigure(3, weight=1)

        ttk.Label(opts, text="Phạm vi:").grid(row=0, column=0, sticky="w")
        self.l0_scope_var = tk.StringVar(value="all")
        ttk.Combobox(
            opts, textvariable=self.l0_scope_var, values=("all", "global", "project"),
            width=10, state="readonly",
        ).grid(row=0, column=1, padx=4, sticky="w")

        ttk.Label(opts, text="Vị trí chèn:").grid(row=0, column=2, sticky="w", padx=(10, 0))
        self.l0_pos_var = tk.StringVar(value="append")
        ttk.Combobox(
            opts, textvariable=self.l0_pos_var, values=("append", "prepend"),
            width=10, state="readonly",
        ).grid(row=0, column=3, padx=4, sticky="w")

        self.l0_all_ws_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text="Tất cả workspace gần đây", variable=self.l0_all_ws_var,
                        command=self.refresh_l0).grid(row=0, column=4, padx=8)
        self.l0_gemini_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Gồm ~/.gemini/GEMINI.md", variable=self.l0_gemini_var,
                        command=self.refresh_l0).grid(row=0, column=5, padx=4)

        ttk.Label(opts, text="Workspace:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.l0_ws_var = tk.StringVar(value="")
        ttk.Entry(opts, textvariable=self.l0_ws_var).grid(row=1, column=1, columnspan=3, sticky="ew", padx=4, pady=(6, 0))
        ttk.Button(opts, text="Chọn thư mục...", command=self.pick_workspace).grid(row=1, column=4, padx=4, pady=(6, 0))
        ttk.Button(opts, text="Quét L0", command=self.refresh_l0).grid(row=1, column=5, padx=4, pady=(6, 0))

        cols = ("label", "scope", "exists", "injected", "size", "tokens", "path")
        mid = ttk.Frame(tab)
        mid.pack(fill="both", expand=True)
        self.l0_tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="browse")
        l0_heads = {
            "label": ("Kênh", 180), "scope": ("Phạm vi", 80), "exists": ("Tồn tại", 65),
            "injected": ("Đã tiêm", 70), "size": ("Dung lượng", 90),
            "tokens": ("~Tokens", 80), "path": ("Đường dẫn tệp", 460),
        }
        for c in cols:
            self.l0_tree.heading(c, text=l0_heads[c][0])
            self.l0_tree.column(c, width=l0_heads[c][1], anchor="w")
        vs = ttk.Scrollbar(mid, orient="vertical", command=self.l0_tree.yview)
        self.l0_tree.configure(yscrollcommand=vs.set)
        self.l0_tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")

        bar = ttk.Frame(tab, padding=(0, 8, 0, 0))
        bar.pack(fill="x")
        ttk.Button(bar, text="Xem trước tiêm L0", command=self.preview_l0).pack(side="left", padx=3)
        ttk.Button(bar, text="Tiêm ma trận L0", command=self.apply_l0).pack(side="left", padx=3)
        ttk.Button(bar, text="Gỡ / Khôi phục L0", command=self.restore_l0).pack(side="left", padx=3)
        self.l0_summary_var = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.l0_summary_var).pack(side="right", padx=6)

    def _build_ops_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="  Trọn gói & Chẩn đoán  ")

        g1 = ttk.LabelFrame(tab, text="Thao tác nhanh 2 tầng (L3 + L0)", padding=12)
        g1.pack(fill="x", pady=(0, 10))
        ttk.Button(g1, text="Cài đặt trọn gói (L3 + L0 + Xác minh)",
                   command=self.one_click_deploy).pack(side="left", padx=4)
        ttk.Button(g1, text="Khôi phục xuất xưởng toàn bộ (L3 + L0)",
                   command=self.one_click_restore).pack(side="left", padx=4)

        g2 = ttk.LabelFrame(tab, text="Kiểm tra & Xác minh (chỉ đọc — không sửa tệp)", padding=12)
        g2.pack(fill="x", pady=(0, 10))
        ttk.Button(g2, text="Tiền kiểm (Preflight)", command=self.run_preflight_ui).pack(side="left", padx=4)
        ttk.Button(g2, text="Tự kiểm 6 lớp (Doctor)", command=self.run_doctor_ui).pack(side="left", padx=4)
        ttk.Button(g2, text="Xác minh từng byte (Verify)", command=self.run_verify_ui).pack(side="left", padx=4)
        ttk.Button(g2, text="Kiểm toán (Audit)", command=self.run_audit_ui).pack(side="left", padx=4)
        ttk.Button(g2, text="Chẩn đoán sai lệch (Drift)", command=self.run_drift_ui).pack(side="left", padx=4)

        g3 = ttk.LabelFrame(tab, text="Quản lý bản sao lưu (.agybak)", padding=12)
        g3.pack(fill="x")
        ttk.Button(g3, text="Xem danh sách sao lưu", command=self.backups).pack(side="left", padx=4)
        ttk.Button(g3, text="Dọn bản sao lưu cũ (giữ bản gốc)", command=self.prune_backups_ui).pack(side="left", padx=4)
        ttk.Button(g3, text="Xuất bản gốc xuất xưởng", command=self.export_factory).pack(side="left", padx=4)

    # ------------------------------------------------------------------ helpers
    def say(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def copy_log(self) -> None:
        content = self.log.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.say("[OK] Đã sao chép nhật ký vào bộ nhớ tạm.")

    def _on_recipe_changed(self, _event=None) -> None:
        # Sửa lỗi gốc: khi người dùng đổi bộ quy tắc ở Combobox, bỏ khóa recipes_arg
        self.recipes_arg = None
        self.enabled_overrides.clear()
        self.refresh()

    def pick_exe(self) -> None:
        p = filedialog.askopenfilename(title="Chọn tệp nhị phân language_server")
        if p:
            self.exe_var.set(p)
            self.exe_arg = p
            self.refresh()

    def auto_find_exe(self) -> None:
        self.exe_arg = None
        exe = discover_exe(None)
        if exe:
            self.exe_var.set(str(exe))
            self.say(f"[Tự tìm] Đã tìm thấy: {exe}")
            self.refresh()
        else:
            messagebox.showwarning("Không tìm thấy", "Không tự tìm được language_server. Hãy chọn thủ công.")

    def pick_workspace(self) -> None:
        d = filedialog.askdirectory(title="Chọn thư mục workspace dự án")
        if d:
            self.l0_ws_var.set(d)
            self.refresh_l0()

    def load_recipe_list(self) -> None:
        files = sorted(RECIPES_DIR.glob("*.json"))
        names = [p.name for p in files]
        self.recipe_box["values"] = names
        if self.recipes_arg and self.recipes_arg.lower() != "auto":
            self.recipe_var.set(Path(self.recipes_arg).name)
        elif files and not self.recipe_var.get():
            default_name = "2.31.2.json" if "2.31.2.json" in names else files[-1].name
            self.recipe_var.set(default_name)

    def auto_select_recipe(self) -> None:
        if not self.exe or not self.data:
            self.refresh()
        if not self.exe or not self.data:
            return
        try:
            rp, rs = select_best_recipe(self.exe, self.data)
            self.recipes_arg = None
            self.recipe_var.set(rp.name)
            self.enabled_overrides.clear()
            self.say(f"[Tự chọn] Bộ quy tắc phù hợp nhất: {rp.name} ({rs.name})")
            self.refresh()
        except RecipeError as e:
            messagebox.showerror("Lỗi", str(e))

    def selected_recipe_path(self) -> Path:
        if self.recipes_arg and self.recipes_arg.lower() != "auto":
            p = Path(self.recipes_arg)
            if p.is_file():
                return p
        return RECIPES_DIR / self.recipe_var.get()

    def _l0_opts(self) -> dict:
        return {
            "scope": self.l0_scope_var.get() or "all",
            "workspace": self.l0_ws_var.get().strip() or None,
            "include_gemini": bool(self.l0_gemini_var.get()),
            "all_workspaces": bool(self.l0_all_ws_var.get()),
        }

    # ------------------------------------------------------------------ L3 read-only
    def refresh(self) -> None:
        try:
            exe = discover_exe(self.exe_arg or self.exe_var.get().strip() or None)
            if exe is None:
                self.info_var.set("Chưa tìm thấy tệp nhị phân — hãy bấm 'Chọn tệp...'")
                return
            self.exe = exe
            self.exe_var.set(str(exe))
            self.data = exe.read_bytes()
            self.rs = load_recipes(self.selected_recipe_path())
            for r in self.rs.recipes:
                if r.id in self.enabled_overrides:
                    r.enabled = self.enabled_overrides[r.id]
            self.plan = build_plan(exe, self.data, self.rs)
        except (OSError, RecipeError) as e:
            self.info_var.set(f"Lỗi: {e}")
            self.say(f"[X] {e}")
            return

        procs = running_processes(exe)
        proc_txt = f" · Đang chạy: {', '.join(procs)}" if procs else " · Sẵn sàng ghi"
        self.info_var.set(
            f"Phiên bản {self.plan.product_version} · {self.plan.exe_size:,} B · "
            f"{self.plan.slot_count} slot · SHA256 {self.plan.exe_sha256[:16]}...{proc_txt}"
        )
        for item in self.tree.get_children():
            self.tree.delete(item)
        for a in self.plan.actions:
            r = next((x for x in self.rs.recipes if x.id == a.recipe_id), None)
            on = "☑" if (r and r.enabled) else "☐"
            off = f"0x{a.offset:x}" if a.offset >= 0 else "-"
            tag = "ready" if a.status == READY else ("bad" if a.status in
                  ("TOO_LONG", "CONFLICT", "PLACEHOLDER", "ERROR") else "muted")
            self.tree.insert("", "end", iid=a.recipe_id + "#" + str(len(self.tree.get_children())),
                             values=(on, a.recipe_id, a.group, a.status, off,
                                     a.length or "-", a.message or a.title), tags=(tag,))
        c = self.plan.counts()
        self.summary_var.set("  ".join(f"{k}:{v}" for k, v in sorted(c.items())))
        self.say(f"[Làm mới L3] {len(self.plan.actions)} mục · READY {len(self.plan.ready)} · Chặn {len(self.plan.blocking)}")

    def on_tree_click(self, event) -> None:
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) != "#1":
            return
        row = self.tree.identify_row(event.y)
        if not row or not self.rs:
            return
        rid = self.tree.item(row, "values")[1]
        recipe = next((x for x in self.rs.recipes if x.id == rid), None)
        if recipe:
            recipe.enabled = not recipe.enabled
            self.enabled_overrides[rid] = recipe.enabled
            self.say(f"[Bật/Tắt] {rid} -> {'Bật' if recipe.enabled else 'Tắt'}")
            self.refresh()

    def preview(self) -> None:
        if not self.plan:
            return
        self.say("=" * 72)
        self.say("XEM TRƯỚC KẾ HOẠCH VÁ L3 (chưa ghi tệp)")
        for a in self.plan.ready:
            self.say(f"  [{a.recipe_id}] @0x{a.offset:x} {a.length}B ({a.mode})")
            self.say(f"    - Gốc : {a.short_original}")
            self.say(f"    + Mới : {a.short_new}")
        self.say(f"Tổng READY {len(self.plan.ready)} / Chặn {len(self.plan.blocking)}")

    # ------------------------------------------------------------------ L3 write paths
    def stop_app_ui(self) -> None:
        if not self.exe:
            messagebox.showwarning("Chưa có mục tiêu", "Hãy chọn tệp nhị phân trước.")
            return
        procs = running_processes(self.exe)
        if not procs:
            messagebox.showinfo("Sẵn sàng", "Không có tiến trình Antigravity / language_server nào đang chạy.")
            return
        if not messagebox.askyesno(
            "Xác nhận đóng tiến trình",
            f"Phát hiện tiến trình đang chạy:\n{', '.join(procs)}\n\n"
            "Hãy lưu công việc đang mở trong Antigravity trước.\nXác nhận đóng ngay?",
        ):
            return
        ok, rem = stop_running_processes(self.exe, confirm=True)
        if ok:
            self.say("[OK] Đã đóng toàn bộ tiến trình Antigravity.")
            messagebox.showinfo("Hoàn tất", "Đã đóng toàn bộ tiến trình Antigravity an toàn.")
        else:
            self.say(f"[!] Còn tiến trình chưa đóng: {', '.join(rem)}")
            messagebox.showwarning("Chưa đóng hết", f"Vẫn còn tiến trình: {', '.join(rem)}")
        self.refresh()

    def apply(self) -> None:
        if not self.plan or not self.exe:
            return
        if not self.plan.ready:
            messagebox.showinfo("Không có thay đổi", "Không có mục READY nào cần ghi.")
            return
        if self.plan.blocking:
            messagebox.showerror("Có lỗi chặn", "Hãy xử lý các quy tắc TOO_LONG / CONFLICT / PLACEHOLDER trước.")
            return
        if not messagebox.askyesno(
            "Xác nhận áp dụng L3",
            f"Sắp ghi {len(self.plan.ready)} vùng vá đẳng dài vào:\n{self.exe}\n\n"
            "Hệ thống tự động sao lưu vào .agybak/ và đọc kiểm từng byte.\n"
            "Hãy đảm bảo đã thoát hoàn toàn Antigravity. Tiếp tục?",
        ):
            return
        self.say("[Áp dụng L3] Đang ghi...")
        result = apply_plan(self.exe, self.data, self.plan, confirm=True)
        for m in result.messages:
            self.say("  " + m)
        if result.ok:
            messagebox.showinfo("Hoàn tất", f"Đã ghi {result.written} vùng vá và kiểm tra đạt.\nMã sao lưu: {result.backup_id}")
        else:
            messagebox.showerror("Thất bại", "\n".join(result.messages))
        self.refresh()

    def restore(self) -> None:
        if not self.exe:
            return
        bl = find_baseline(self.exe)
        bid = bl.id if bl is not None else None
        prompt = (f"Khôi phục nhị phân về bản gốc xuất xưởng ({bid}):\n{self.exe}\n\nTiếp tục?"
                  if bid else f"Khôi phục nhị phân từ bản sao lưu gần nhất:\n{self.exe}\n\nTiếp tục?")
        if not messagebox.askyesno("Xác nhận khôi phục L3", prompt):
            return
        ok, msg = restore(self.exe, bid, confirm=True)
        self.say(("  [OK] " if ok else "  [X] ") + msg)
        if ok:
            messagebox.showinfo("Hoàn tất", msg)
        else:
            messagebox.showerror("Thất bại", msg)
        self.refresh()

    def export_factory(self) -> None:
        if not self.exe:
            return
        bl = find_baseline(self.exe)
        if bl is None:
            messagebox.showwarning("Chưa có bản gốc", "Không tìm thấy bản gốc xuất xưởng trong .agybak/.")
            return
        out = filedialog.asksaveasfilename(
            title="Lưu bản sao xuất xưởng",
            initialfile=f"{self.exe.stem}-{bl.original_sha256[:12]}{self.exe.suffix}",
        )
        if not out:
            return
        try:
            raw = read_pristine(self.exe, bl)
            Path(out).write_bytes(raw)
            ok = sha256(Path(out).read_bytes()) == bl.original_sha256
            self.say(f"[Xuất gốc] {out} ({len(raw):,} B) · SHA256 {'ĐẠT' if ok else 'LỖI'}")
            messagebox.showinfo("Đã xuất", f"Đã xuất bản gốc ra:\n{out}\nKiểm tra SHA256: {'ĐẠT' if ok else 'LỖI'}")
        except (OSError, ValueError) as e:
            messagebox.showerror("Lỗi xuất tệp", str(e))

    # ------------------------------------------------------------------ L0 methods
    def refresh_l0(self) -> None:
        for item in self.l0_tree.get_children():
            self.l0_tree.delete(item)
        statuses = l0.scan(**self._l0_opts())
        for i, s in enumerate(statuses):
            self.l0_tree.insert("", "end", iid=f"ch_{i}", values=(
                s.label, s.scope,
                "Có" if s.exists else "Không",
                "Có" if s.injected else "Không",
                f"{s.size:,} B", f"~{s.est_tokens:,}", str(s.path),
            ))
        inj = sum(1 for s in statuses if s.injected)
        toks = sum(s.est_tokens for s in statuses)
        self.l0_summary_var.set(f"{len(statuses)} kênh · Đã tiêm {inj} · Tổng ~{toks:,}/{l0.MAX_RULE_TOKENS:,} tokens")

    def preview_l0(self) -> None:
        rep = l0.inject(**self._l0_opts(), position=self.l0_pos_var.get(), confirm=False)
        self.say(l0.render_report(rep, dry_run=True))

    def apply_l0(self) -> None:
        dry = l0.inject(**self._l0_opts(), position=self.l0_pos_var.get(), confirm=False)
        if not dry.ok:
            self.say(l0.render_report(dry, dry_run=True))
            messagebox.showerror("Bị chặn", "\n".join(dry.blocked))
            return
        if not messagebox.askyesno("Xác nhận tiêm L0", "Ghi ma trận L0 vào các kênh UserRules (giữ nguyên tệp gốc + sao lưu)?"):
            return
        rep = l0.inject(**self._l0_opts(), position=self.l0_pos_var.get(), confirm=True)
        self.say(l0.render_report(rep, dry_run=False))
        self.refresh_l0()
        if rep.ok:
            messagebox.showinfo("Hoàn tất L0", f"Đã ghi {rep.written} kênh (bỏ qua trùng khớp {rep.unchanged}).")
        else:
            messagebox.showerror("Lỗi L0", "\n".join(rep.blocked))

    def restore_l0(self) -> None:
        if not messagebox.askyesno("Xác nhận gỡ L0", "Khôi phục nguyên bản toàn bộ kênh UserRules L0 trong phạm vi đã chọn?"):
            return
        rep = l0.restore(**self._l0_opts(), confirm=True)
        self.say(l0.render_report(rep, dry_run=False))
        self.refresh_l0()
        if rep.ok:
            messagebox.showinfo("Hoàn tất", f"Đã khôi phục {rep.written} kênh L0.")
        else:
            messagebox.showerror("Lỗi", "\n".join(rep.blocked))

    # ------------------------------------------------------------------ Ops / Diagnostics
    def one_click_deploy(self) -> None:
        if not self.exe or not self.plan:
            self.refresh()
        if not self.exe or not self.plan:
            messagebox.showerror("Thiếu mục tiêu", "Chưa tìm thấy tệp nhị phân language_server.")
            return
        procs = running_processes(self.exe)
        if procs:
            messagebox.showwarning(
                "Antigravity đang chạy",
                f"Các tiến trình sau đang giữ khóa:\n{', '.join(procs)}\n\n"
                "Hãy bấm nút 'Đóng Antigravity' ở góc trên rồi thử lại.",
            )
            return
        if not messagebox.askyesno(
            "Xác nhận cài đặt trọn gói",
            f"Thực hiện cài đặt cả 2 tầng:\n- L3: {self.exe.name} ({self.recipe_var.get()})\n"
            "- L0: UserRules toàn cục + các workspace gần đây\n\nTiếp tục?",
        ):
            return
        if self.plan.ready:
            res_l3 = apply_plan(self.exe, self.data, self.plan, confirm=True)
            for m in res_l3.messages:
                self.say("  " + m)
            if not res_l3.ok:
                messagebox.showerror("Lỗi tầng L3", "\n".join(res_l3.messages))
                return
        else:
            self.say("[=] Tầng L3 đã được áp dụng trước đó.")
        rep_l0 = l0.inject(**self._l0_opts(), position=self.l0_pos_var.get(), confirm=True)
        self.say(l0.render_report(rep_l0, dry_run=False))
        self.refresh()
        self.refresh_l0()
        self.run_verify_ui()
        if rep_l0.ok:
            messagebox.showinfo("Hoàn tất trọn gói", "Đã cài đặt xong 2 tầng L3 + L0. Hãy khởi động lại Antigravity.")

    def one_click_restore(self) -> None:
        if not messagebox.askyesno(
            "Xác nhận khôi phục toàn bộ",
            "Đưa nhị phân L3 về bản xuất xưởng và gỡ sạch toàn bộ ma trận L0?\n"
            "(Bản gốc xuất xưởng vẫn được giữ lại vĩnh viễn.)",
        ):
            return
        if self.exe:
            bl = find_baseline(self.exe)
            if bl is not None:
                ok, msg = restore(self.exe, bl.id, confirm=True)
                self.say(("[OK] " if ok else "[X] ") + msg)
            else:
                self.say("[!] Thiếu bản gốc xuất xưởng cho L3, bỏ qua L3.")
        rep = l0.restore(scope="all", all_workspaces=True, include_gemini=True, confirm=True)
        self.say(l0.render_report(rep, dry_run=False))
        self.refresh()
        self.refresh_l0()
        messagebox.showinfo("Hoàn tất", "Đã thực hiện khôi phục. Xem chi tiết trong khung Nhật ký.")

    def run_preflight_ui(self) -> None:
        if not self.exe:
            return
        pf = preflight_mod.run_preflight(self.exe, self.selected_recipe_path(), **self._l0_opts())
        self.say(preflight_mod.render(pf))

    def run_doctor_ui(self) -> None:
        if not self.exe:
            return
        statuses = l0.scan(all_workspaces=True)
        layers = doctor_mod.run_doctor(self.exe, self.exe.read_bytes(), self.selected_recipe_path(), l0_statuses=statuses)
        self.say(doctor_mod.render(layers))

    def run_verify_ui(self) -> None:
        if not self.exe:
            return
        res = {"binary": verify_mod.verify_binary(self.exe), "l0": verify_mod.verify_l0(self.l0_ws_var.get().strip() or None)}
        res["ok"] = res["binary"]["ok"] and res["l0"]["ok"]
        self.say(verify_mod.render(res))

    def run_audit_ui(self) -> None:
        if not self.exe:
            return
        res = audit_mod.run_audit(self.exe, [self.selected_recipe_path()], allow_running=True)
        self.say(audit_mod.render(res))

    def run_drift_ui(self) -> None:
        if not self.exe:
            return
        rows = drift_mod.diagnose(self.exe, [self.selected_recipe_path()], top=3)
        self.say(drift_mod.render(rows))

    def backups(self) -> None:
        if not self.exe:
            return
        items = list_backups(self.exe)
        self.say(f"[Sao lưu] Tổng {len(items)} bản")
        for b in items:
            tag = " [Bản gốc xuất xưởng]" if b.is_baseline else ""
            self.say(f"  {b.id}  {b.created[:19]}  {b.stored_bytes:,} B  {b.patches} vùng vá ({b.mode}){tag}")

    def prune_backups_ui(self) -> None:
        if not self.exe:
            return
        if not messagebox.askyesno("Dọn sao lưu cũ", "Xóa các bản sao lưu trung gian cũ (vẫn giữ bản mới nhất và bản gốc xuất xưởng)?"):
            return
        removed, freed = prune_backups(self.exe, keep=1)
        self.say(f"[Dọn sao lưu] Đã xóa {len(removed)} bản cũ, giải phóng {freed:,} B.")
        messagebox.showinfo("Hoàn tất", f"Đã xóa {len(removed)} bản sao lưu cũ, giải phóng {freed:,} B.")


def launch(exe: str | None = None, recipes: str | None = None) -> None:
    root = tk.Tk()
    App(root, exe, recipes)
    root.mainloop()
