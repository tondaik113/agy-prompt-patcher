# -*- coding: utf-8 -*-
r"""Single-shot deployment preflight (read-only GO / NO-GO gate).

``doctor`` answers "what is the current state across six layers"; ``preflight``
answers a narrower, actionable question: "can I run ``auto --yes`` right now?"
It consolidates every hard precondition into one verdict and one exit code, so
an agent or a CI job can decide without parsing six different commands.

Exit contract: 0 = GO, 1 = NO-GO. Nothing here writes to any file.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from . import inject as l0
from .backup import list_backups
from .config import running_processes
from .engine import build_plan
from .recipes import RecipeError, load_recipes


@dataclass(frozen=True)
class Check:
    key: str
    label: str
    ok: bool
    detail: str
    blocking: bool = True       # a False here -> NO-GO
    value: object = None

    def as_dict(self) -> dict:
        return {
            "key": self.key, "label": self.label, "ok": self.ok,
            "detail": self.detail, "blocking": self.blocking, "value": self.value,
        }


@dataclass
class Preflight:
    checks: list[Check]

    @property
    def go(self) -> bool:
        return all(c.ok for c in self.checks if c.blocking)

    @property
    def blockers(self) -> list[Check]:
        return [c for c in self.checks if c.blocking and not c.ok]

    def as_dict(self) -> dict:
        return {
            "go": self.go,
            "blockers": [c.key for c in self.blockers],
            "checks": [c.as_dict() for c in self.checks],
        }


def run_preflight(exe: Path, recipe_path: str | Path, *,
                  scope: str = "all", workspace: str | os.PathLike[str] | None = None,
                  payload_name: str | None = None,
                  include_gemini: bool = False,
                  all_workspaces: bool = False) -> Preflight:
    checks: list[Check] = []

    # ---- [1] target binary -------------------------------------------------
    try:
        data = exe.read_bytes()
        checks.append(Check(
            "binary", "Nhị phân", True,
            f"{exe.name} · {len(data):,} B · {exe.parent}",
            value={"path": str(exe), "size": len(data)},
        ))
    except OSError as e:
        checks.append(Check("binary", "Nhị phân", False, f"Đọc thất bại: {e}", value=None))
        return Preflight(checks)

    # ---- [2] L3 patch plan -------------------------------------------------
    try:
        rs = load_recipes(recipe_path)
        plan = build_plan(exe, data, rs)
        ready, blocked = len(plan.ready), len(plan.blocking)
        ok = blocked == 0 and (ready > 0 or len(plan.applied) > 0)
        checks.append(Check(
            "l3_plan", "Kế hoạch vá L3", ok,
            (f"{plan.product_version} · {plan.slot_count} slot · READY {ready} · "
             f"APPLIED {len(plan.applied)} · Chặn {blocked} · "
             f"Sẽ ghi {sum(a.length for a in plan.ready):,} B"),
            value={"version": plan.product_version, "slots": plan.slot_count,
                   "ready": ready, "applied": len(plan.applied), "blocking": blocked},
        ))
    except (RecipeError, OSError, ValueError) as e:
        checks.append(Check("l3_plan", "Kế hoạch vá L3", False, f"Tạo kế hoạch thất bại: {e}", value=None))

    # ---- [3] L0 payload ----------------------------------------------------
    try:
        pp, payload = l0.load_payload(payload_name)
        size = len(payload.encode("utf-8"))
        checks.append(Check(
            "l0_payload", "Ma trận L0", size > 0,
            f"{pp.name} · {size:,} B · v{l0.MATRIX_VERSION}",
            value={"path": str(pp), "size": size},
        ))
    except (OSError, ValueError) as e:
        payload = ""
        checks.append(Check("l0_payload", "Ma trận L0", False, str(e), value=None))

    # ---- [4] L0 channels + dual budget gate -------------------------------
    statuses = l0.scan(scope, workspace, payload_name, include_gemini, all_workspaces)
    total_tokens = sum(s.est_tokens for s in statuses)
    bad = [s for s in statuses if not s.budget_ok]
    budget_ok = bool(statuses) and not bad and total_tokens <= l0.MAX_RULE_TOKENS
    biggest = max((s.size for s in statuses), default=0)
    detail = (f"{len(statuses)} kênh · tổng ~{total_tokens:,}/{l0.MAX_RULE_TOKENS:,} tokens"
              f" · tệp lớn nhất sau tiêm {biggest:,}/{l0.MAX_FILE_BYTES:,} B")
    if bad:
        detail += " · Kênh vượt ngưỡng: " + ", ".join(s.label for s in bad)
    checks.append(Check(
        "l0_budget", "Ngân sách L0", budget_ok, detail,
        value={"channels": len(statuses), "total_tokens": total_tokens,
               "max_file_bytes": biggest, "over_budget": [s.label for s in bad]},
    ))

    # ---- [2b] single-model scope lock (informational) ----------------------
    try:
        locked = load_recipes(recipe_path)
        out_of_scope = list(getattr(locked, "excluded", []) or [])
        leaked = [r.id for r in out_of_scope if r.enabled]
        ids_txt = ", ".join(r.id for r in out_of_scope) or "không có"
        checks.append(Check(
            "scope_lock", "Khóa phạm vi", not leaked,
            (f"Giữ nguyên endpoint chuẩn · ngoài phạm vi {len(out_of_scope)} mục"
             f" ({ids_txt}) · buộc tắt khi nạp"
             + (f" · Rò rỉ: {', '.join(leaked)}" if leaked else "")),
            blocking=False,
            value={"excluded": [r.id for r in out_of_scope], "leaked": leaked},
        ))
    except (RecipeError, OSError) as e:
        checks.append(Check("scope_lock", "Khóa phạm vi", True,
                            f"Bỏ qua kiểm tra: {e}", blocking=False))

    # ---- [5] write access / backup baseline (informational) ---------------
    try:
        writable = os.access(exe, os.W_OK) and os.access(exe.parent, os.W_OK)
        backups = list_backups(exe)
        checks.append(Check(
            "backup", "Quyền ghi & Sao lưu", True,
            (f"Thư mục ghi được: {'Có' if writable else 'Không'} · sao lưu hiện có: {len(backups)} bản"
             " · lần vá đầu tự khóa bản gốc"),
            blocking=False,
            value={"dir_writable": writable, "backups": len(backups)},
        ))
    except OSError as e:
        checks.append(Check("backup", "Quyền ghi & Sao lưu", True, f"Bỏ qua kiểm tra: {e}", blocking=False))

    # ---- [6] process guard -- the only condition the user controls --------
    procs = running_processes(exe)
    checks.append(Check(
        "processes", "Khóa tiến trình", not procs,
        ("Không có tiến trình nào giữ khóa, có thể ghi an toàn" if not procs else
         "Vẫn đang chạy: " + ", ".join(procs) + " — cần thoát hoàn toàn (kể cả khay hệ thống)"),
        value=procs,
    ))

    return Preflight(checks)


def render(pf: Preflight, *, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(pf.as_dict(), ensure_ascii=False, indent=2)
    lines = ["=" * 96, "  TIỀN KIỂM TRƯỚC TRIỂN KHAI · preflight (chỉ đọc, không sửa tệp)", "=" * 96]
    for c in pf.checks:
        tag = "[OK]   " if c.ok else ("[CHẶN] " if c.blocking else "[WARN] ")
        lines.append(f"  {tag}{c.label:<20} {c.detail}")
    lines.append("-" * 96)
    if pf.go:
        lines.append("  Kết luận : GO — Đủ toàn bộ điều kiện, có thể chạy `python agy_patcher.py auto --yes`")
        lines.append("  Mã thoát : 0")
    else:
        lines.append("  Kết luận : NO-GO — Đang có " + str(len(pf.blockers)) + " hạng mục bị chặn:")
        for c in pf.blockers:
            lines.append(f"    · {c.label}: {c.detail}")
        lines.append("  Mã thoát : 1 (chưa nên thực hiện lệnh ghi)")
    return "\n".join(lines)
