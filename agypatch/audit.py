# -*- coding: utf-8 -*-
r"""Pre-delivery audit for *someone else's* Antigravity install.

The deployment question is not "does the patch work on my machine" but:

1. is this binary the untouched factory build (so a full replacement is safe)?
2. does every anchor still exist, exactly once, in a slot long enough?
3. is anything already patched -- by us, or by a third party?
4. can we write it at all, and can we roll back if the user says no?

Everything here is read-only. The verdict is one of:

    GO       all hard checks pass, nothing modified
    GO-WARN  deliverable, but something deserves a human look
    NO-GO    do not write; the binary is unknown, altered, or locked

Exit-code contract for the CLI: GO/GO-WARN -> 0, NO-GO -> 1.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .config import product_version, resolve_data_dir, running_processes
from .engine import (AMBIGUOUS, APPLIED, CONFLICT, MISSING, PLACEHOLDER, READY,
                     TOO_LONG, build_plan)
from .recipes import RecipeError, RecipeSet, load_recipes
from .slots import find_anchors, slot_at

GO = "GO"
GO_WARN = "GO-WARN"
NO_GO = "NO-GO"

BASELINE_FILE = resolve_data_dir("data") / "baselines.json"


@dataclass(frozen=True)
class Check:
    key: str
    label: str
    ok: bool
    detail: str
    blocking: bool = True
    value: object = None

    def as_dict(self) -> dict:
        return {"key": self.key, "label": self.label, "ok": self.ok,
                "detail": self.detail, "blocking": self.blocking,
                "value": self.value}


@dataclass
class Row:
    recipe_id: str
    group: str
    mode: str
    status: str
    hits: int = 0
    anchor_len: int = 0
    repl_len: int = 0
    slot_len: int = 0
    slack: int = 0
    padding: int = 0
    offset: int = -1
    note: str = ""

    def as_dict(self) -> dict:
        return {
            "id": self.recipe_id, "group": self.group, "mode": self.mode,
            "status": self.status, "hits": self.hits,
            "anchor_len": self.anchor_len, "repl_len": self.repl_len,
            "slot_len": self.slot_len, "slack": self.slack,
            "padding": self.padding, "offset": hex(self.offset) if self.offset >= 0 else None,
            "note": self.note,
        }


@dataclass
class AuditResult:
    exe: Path
    size: int
    sha256: str
    version: str
    recipe_sets: list[str] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)

    @property
    def blockers(self) -> list[Check]:
        return [c for c in self.checks if c.blocking and not c.ok]

    @property
    def warns(self) -> list[Check]:
        return [c for c in self.checks if not c.blocking and not c.ok]

    @property
    def verdict(self) -> str:
        if self.blockers:
            return NO_GO
        return GO_WARN if self.warns else GO

    def as_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "exe": str(self.exe),
            "size": self.size,
            "sha256": self.sha256,
            "version": self.version,
            "recipe_sets": self.recipe_sets,
            "blockers": [c.key for c in self.blockers],
            "warnings": [c.key for c in self.warns],
            "checks": [c.as_dict() for c in self.checks],
            "rows": [r.as_dict() for r in self.rows],
        }


# --------------------------------------------------------------------------- baselines
def load_baselines() -> dict:
    if not BASELINE_FILE.is_file():
        return {}
    try:
        return json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _match_baseline(sha: str, size: int, version: str) -> dict | None:
    table = load_baselines()
    for entry in table.get("builds", []):
        if entry.get("size") and entry["size"] != size:
            continue
        if entry.get("sha256", "").lower() == sha.lower():
            return entry
    return None


# --------------------------------------------------------------------------- geometry
def _geometry(rs: RecipeSet, plan, data: bytes) -> list[Row]:
    """Per-recipe bytes: anchor length, slot length, slack, padding needed."""
    by_id = {a.recipe_id: a for a in plan.actions}
    rows: list[Row] = []
    for r in rs.enabled:
        a = by_id.get(r.id)
        if a is None:
            continue
        anchor = r.anchor_bytes
        repl = r.replacement_bytes
        hits = find_anchors(data, anchor, r.match_all)
        slot_len = 0
        if hits:
            slot_len = max(slot_at(data, p).length for p in hits)
        row = Row(
            recipe_id=r.id, group=r.group, mode=r.mode, status=a.status,
            hits=len(hits), anchor_len=len(anchor), repl_len=len(repl),
            slot_len=slot_len, offset=a.offset,
        )
        if r.mode == "raw":
            row.slack = len(anchor) - len(repl)
            row.padding = max(0, len(anchor) - len(repl))
            row.note = "raw: chỉ ghi đè đúng độ dài anchor, không mở rộng ra cả slot"
        elif slot_len:
            row.slack = slot_len - len(repl)
            row.padding = max(0, slot_len - len(repl))
            row.note = "đẳng dài toàn slot: phần dư đệm 0x20"
        if row.status == APPLIED:
            row.note = "Đã áp dụng: anchor đã được thay thế, kích thước tệp không đổi"
        elif row.status == MISSING:
            row.note = "Không tìm thấy anchor — có thể đổi phiên bản hoặc bị sửa, xem drift"
        elif row.status == AMBIGUOUS:
            row.note = "Anchor xuất hiện nhiều lần nhưng chưa bật match_all"
        elif row.status == CONFLICT:
            row.note = "Trùng khoảng byte ghi với quy tắc khác"
        elif row.status == PLACEHOLDER:
            row.note = "Sai lệch placeholder (%s/%d/%v), ghi vào sẽ hỏng template"
        elif row.status == TOO_LONG:
            row.note = "Chuỗi thay thế dài hơn không gian cho phép"
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- main
def run_audit(exe: Path, recipe_paths: list[str | Path], *,
              expect_sha: str | None = None,
              allow_modified: bool = False,
              allow_running: bool = False) -> AuditResult:
    checks: list[Check] = []
    try:
        data = exe.read_bytes()
    except OSError as e:
        return AuditResult(
            exe=exe, size=0, sha256="", version="",
            checks=[Check("binary", "Nhị phân mục tiêu", False, f"Đọc thất bại: {e}")],
        )

    sha = hashlib.sha256(data).hexdigest()
    ver = product_version(exe)
    res = AuditResult(exe=exe, size=len(data), sha256=sha, version=ver)

    # ---- [1] identity ------------------------------------------------------
    checks.append(Check(
        "identity", "Dấu vân tay mục tiêu", True,
        f"{exe.name} · {len(data):,} B · v{ver or 'không rõ'} · sha256 {sha[:16]}...",
        value={"path": str(exe), "size": len(data), "sha256": sha, "version": ver},
    ))

    # ---- [2] provenance: factory build or already altered? -----------------
    rs_all: list[RecipeSet] = []
    plan = None
    for rp in recipe_paths:
        try:
            rs = load_recipes(rp)
        except (RecipeError, OSError, ValueError) as e:
            checks.append(Check("recipes", "Bộ quy tắc", False, f"Nạp {Path(rp).name} thất bại: {e}"))
            continue
        rs_all.append(rs)
        if plan is None:
            plan = build_plan(exe, data, rs)
        else:
            plan.actions.extend(build_plan(exe, data, rs).actions)
    if plan is None:
        return res

    res.recipe_sets = [r.name for r in rs_all]

    applied = len(plan.applied)
    ready = len(plan.ready)
    missing = [a for a in plan.actions if a.status == MISSING]
    ambiguous = [a for a in plan.actions if a.status == AMBIGUOUS]
    conflict = [a for a in plan.actions if a.status == CONFLICT]
    enabled_n = sum(len(r.enabled) for r in rs_all)

    base = _match_baseline(sha, len(data), ver)
    if expect_sha:
        want = expect_sha.strip().lower()
        hit = sha.lower().startswith(want)
        checks.append(Check(
            "expect_sha", "Đối chiếu SHA kỳ vọng", hit,
            (f"Khớp --expect-sha {want[:16]}..." if hit
             else f"Không khớp: mục tiêu {sha[:16]}... != kỳ vọng {want[:16]}..."),
            blocking=not allow_modified,
        ))
    elif base:
        checks.append(Check(
            "provenance", "Bản gốc xuất xưởng", True,
            f"Khớp bản gốc đã đăng ký: {base.get('label', 'factory')} (chưa bị bên thứ ba sửa)",
            value=base,
        ))
    elif applied and applied == enabled_n:
        checks.append(Check(
            "provenance", "Bản gốc xuất xưởng", True,
            f"Chưa đăng ký trong baselines nhưng {applied}/{enabled_n} mục đã được công cụ này vá",
        ))
    elif missing:
        checks.append(Check(
            "provenance", "Bản gốc xuất xưởng", allow_modified,
            (f"Chưa có trong baselines và thiếu {len(missing)} anchor: có thể khác phiên bản hoặc đã bị sửa"
             + (" (đã cho qua qua --allow-modified)" if allow_modified else "; xác nhận lại hoặc thêm --allow-modified")),
            blocking=not allow_modified,
        ))
    else:
        checks.append(Check(
            "provenance", "Bản gốc xuất xưởng", True,
            "Chưa đăng ký trong baselines nhưng mọi anchor còn nguyên vẹn (dạng bản gốc sạch)",
            blocking=False,
        ))

    # ---- [3] anchor coverage ----------------------------------------------
    ok_anchor = not missing and not ambiguous
    detail = (f"Bật {enabled_n} · READY {ready} · APPLIED {applied} · "
              f"MISSING {len(missing)} · AMBIGUOUS {len(ambiguous)} · CONFLICT {len(conflict)}")
    if missing:
        detail += " · Thiếu: " + ", ".join(a.recipe_id for a in missing[:6])
    checks.append(Check("anchors", "Độ phủ anchor", ok_anchor, detail,
                        blocking=False,
                        value={"ready": ready, "applied": applied,
                               "missing": [a.recipe_id for a in missing],
                               "ambiguous": [a.recipe_id for a in ambiguous],
                               "conflict": [a.recipe_id for a in conflict]}))

    # ---- [4] geometry: does every replacement fit? ------------------------
    rows: list[Row] = []
    for rs in rs_all:
        rows.extend(_geometry(rs, plan, data))
    res.rows = rows
    measurable = [r for r in rows if r.status == READY]
    bad_geo = [r for r in rows if r.status in (TOO_LONG, PLACEHOLDER)]
    fits = not bad_geo and all(
        r.repl_len <= (r.anchor_len if r.mode == "raw" else (r.slot_len or r.anchor_len))
        for r in measurable)
    if measurable:
        geo_detail = (f"Đã đo {len(measurable)} mục chờ ghi · thay dài nhất "
                      f"{max(r.repl_len for r in measurable)} B · dư tối thiểu "
                      f"{min(r.slack for r in measurable)} B · tổng byte đệm "
                      f"{sum(r.padding for r in measurable)} B")
    else:
        geo_detail = (f"Cả {len(rows)} quy tắc đã áp dụng, kích thước tệp giữ nguyên"
                      f" ({len(data):,} B)")
    if bad_geo:
        geo_detail += " · Không vừa: " + ", ".join(r.recipe_id for r in bad_geo)
    checks.append(Check(
        "geometry", "Độ dài & Slot", fits, geo_detail,
        value={"rows": len(rows), "measurable": len(measurable),
               "too_long": [r.recipe_id for r in bad_geo]},
    ))

    # ---- [5] template verbs ------------------------------------------------
    ph = [a for a in plan.actions if a.status == PLACEHOLDER]
    checks.append(Check(
        "template", "Placeholder Go", not ph,
        ("Không xung đột %s/%d/%v" if not ph else
         "Sai lệch placeholder: " + ", ".join(a.recipe_id for a in ph)),
        value=[a.recipe_id for a in ph],
    ))

    # ---- [6] write access + disk ------------------------------------------
    writable = os.access(exe, os.W_OK) and os.access(exe.parent, os.W_OK)
    try:
        free = shutil.disk_usage(exe.parent).free
    except OSError:
        free = 0
    need = len(data) * 2
    checks.append(Check(
        "write", "Quyền ghi & Đĩa", writable and free >= need,
        (f"Ghi được: {'Có' if writable else 'Không'} · Trống {free / 2**30:.1f} GiB · Cần >= {need / 2**30:.1f} GiB"
         " (tệp gốc + sao lưu)"),
        value={"writable": writable, "free": free, "need": need},
    ))

    # ---- [7] runtime -------------------------------------------------------
    procs = running_processes(exe)
    checks.append(Check(
        "runtime", "Tiến trình chạy", (not procs) or allow_running,
        ("Không có tiến trình nào giữ khóa" if not procs else
         "Vẫn đang chạy: " + ", ".join(procs) + " — cần thoát trước khi ghi"),
        blocking=not allow_running, value=procs,
    ))

    # ---- [8] scope lock ----------------------------------------------------
    leaked = [r.id for rs in rs_all for r in rs.excluded if r.enabled]
    checks.append(Check(
        "scope", "Khóa phạm vi", not leaked,
        ("Toàn bộ mục ngoài phạm vi đã tắt" if not leaked else "Bị bật vượt phạm vi: " + ", ".join(leaked)),
        blocking=False, value=leaked,
    ))

    res.checks = checks
    return res


# --------------------------------------------------------------------------- render
def render(res: AuditResult, *, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(res.as_dict(), ensure_ascii=False, indent=2)
    badge = {GO: "[GO]     ", GO_WARN: "[GO-WARN]", NO_GO: "[NO-GO]  "}
    lines = ["=" * 102,
             "  KIỂM TOÁN AN TOÀN TRƯỚC TRIỂN KHAI · audit (chỉ đọc, không sửa tệp)",
             "=" * 102,
             f"  Mục tiêu   : {res.exe}",
             f"  Phiên bản  : {res.version or 'không rõ'} · {res.size:,} B · sha256 {res.sha256[:32]}...",
             f"  Bộ quy tắc : {', '.join(res.recipe_sets) or 'không có'}",
             "-" * 102]
    for c in res.checks:
        tag = "[OK]   " if c.ok else ("[CHẶN] " if c.blocking else "[WARN] ")
        lines.append(f"  {tag} {c.label:<20} {c.detail}")
    lines.append("-" * 102)
    if res.rows:
        lines.append(f"  {'Quy tắc':<34}{'Chế độ':<8}{'Trạng thái':<12}{'Khớp':>5}{'Anchor':>7}{'Thay':>6}{'Slot':>7}{'Dư':>6}")
        for r in res.rows:
            lines.append(f"  {r.recipe_id:<34}{r.mode:<8}{r.status:<12}{r.hits:>5}"
                         f"{r.anchor_len:>7}{r.repl_len:>6}{r.slot_len:>7}{r.slack:>6}")
        notes = [r for r in res.rows if r.note and r.status != APPLIED and r.status != READY]
        if notes:
            lines.append("-" * 102)
            for r in notes:
                lines.append(f"  · {r.recipe_id}: {r.note}")
    lines.append("-" * 102)
    lines.append(f"  Kết luận : {badge[res.verdict]} {res.verdict}")
    if res.verdict == NO_GO:
        for c in res.blockers:
            lines.append(f"    x {c.label}: {c.detail}")
        lines.append("  Mã thoát 1 — KHÔNG nên ghi. Hãy kiểm tra lại bản cài đặt gốc.")
    elif res.verdict == GO_WARN:
        for c in res.warns:
            lines.append(f"    ! {c.label}: {c.detail}")
        lines.append("  Mã thoát 0 — Có thể triển khai nhưng cần rà soát các cảnh báo phía trên.")
    else:
        lines.append("  Mã thoát 0 — Có thể chạy `python agy_patcher.py apply --yes`")
    return "\n".join(lines)
