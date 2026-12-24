# -*- coding: utf-8 -*-
r"""Xác minh triển khai độc lập từng byte (chỉ đọc).

Khác với ``doctor`` (hỏi bộ lập kế hoạch của chính công cụ), mô-đun này lấy
bản sao lưu làm nhân chứng độc lập để chứng minh từng byte:

  1. Bản gốc khôi phục khớp SHA256 đã ghi nhận;
  2. Tệp nhị phân hiện tại khớp SHA256 sau khi vá;
  3. Toàn bộ khoảng trống giữa các vùng vá trùng khớp từng byte với bản gốc
     (không sửa lệch bất kỳ byte nào ngoài danh sách slot);
  4. Mỗi vùng vá khớp nội dung ``new`` đã ghi nhận và bản gốc khớp ``original``;
  5. Kích thước tệp nhị phân không đổi dù 1 byte;
  6. Mỗi kênh L0 có đúng 1 khối đánh dấu, giữ nguyên văn quy tắc gốc của người
     dùng, chứa đầy đủ ma trận và có bản sao lưu vĩnh viễn hợp lệ.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

from . import inject as l0
from .backup import list_backups, read_pristine


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_of_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_binary(exe: Path) -> dict:
    out: dict = {
        "path": str(exe), "checks": [], "patches": 0, "diff_bytes": 0,
        "untouched_bytes": 0, "ok": True,
    }

    def add(name: str, ok: bool, detail: str) -> None:
        out["checks"].append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            out["ok"] = False

    backups = list_backups(exe)
    if not backups:
        add("Tồn tại sao lưu", False, "Không tìm thấy sao lưu .agybak nên không thể xác minh độc lập")
        return out
    info = backups[0]
    manifest = json.loads(info.manifest_path.read_text(encoding="utf-8"))
    try:
        pristine = info.bin_path.read_bytes() if info.bin_path.is_file() else read_pristine(exe, info)
    except (OSError, ValueError) as e:
        add("Đọc bản sao lưu gốc", False, str(e))
        return out
    live = exe.read_bytes()
    patches = manifest.get("patches") or []

    add("SHA256 bản gốc", _sha(pristine) == info.original_sha256,
        f"{info.original_sha256[:16]}... / {len(pristine):,} B")
    add("Kích thước không đổi", len(live) == len(pristine) == manifest.get("size"),
        f"gốc {len(pristine):,} B == hiện tại {len(live):,} B")
    add("SHA256 bản đã vá", info.patched_sha256 == _sha(live),
        f"manifest {info.patched_sha256[:16]}... vs hiện tại {_sha(live)[:16]}...")

    def _decode_patch(p: dict):
        orig = (base64.b64decode(p["original_b64"].encode("ascii"))
                if "original_b64" in p else p["original"].encode("ascii"))
        new = p["new"].encode("ascii") if "new" in p else None
        return (int(p["offset"]), int(p["length"]), orig, new, str(p.get("recipe_id") or ""))

    ranges = sorted(_decode_patch(p) for p in patches)
    overlap = any(ranges[i][0] + ranges[i][1] > ranges[i + 1][0]
                  for i in range(len(ranges) - 1))
    add("Vùng vá không chồng lấn", not overlap, f"{len(ranges)} vùng")

    bad_gap = None
    cursor = 0
    untouched = 0
    for off, length, _orig, _new, _rid in ranges:
        if off > cursor:
            gap = live[cursor:off]
            if gap != pristine[cursor:off]:
                bad_gap = (cursor, off)
                break
            untouched += len(gap)
        cursor = off + length
    if cursor < len(live) and bad_gap is None:
        if live[cursor:] != pristine[cursor:]:
            bad_gap = (cursor, len(live))
        else:
            untouched += len(live) - cursor
    add("Vùng ngoài không bị sửa", bad_gap is None,
        "Khớp hoàn toàn" if bad_gap is None else f"Phát hiện sai lệch ngoài vùng {bad_gap}")

    bad_patch = []
    diff_bytes = 0
    for off, length, orig, new, rid in ranges:
        live_slice = live[off:off + length]
        if new is not None:
            if length != len(new):
                bad_patch.append(f"{rid}: độ dài {length} != new {len(new)}")
                continue
            if pristine[off:off + length] != orig:
                bad_patch.append(f"{rid}@0x{off:x}: bản gốc lệch với manifest")
            if live_slice != new:
                bad_patch.append(f"{rid}@0x{off:x}: bản hiện tại lệch với nội dung vá")
            diff_bytes += sum(a != b for a, b in zip(orig, new))
        else:
            if len(orig) != length:
                bad_patch.append(f"{rid}: độ dài {length} != orig {len(orig)}")
                continue
            if pristine[off:off + length] != orig:
                bad_patch.append(f"{rid}@0x{off:x}: bản gốc lệch với manifest")
            if live_slice == orig:
                bad_patch.append(f"{rid}@0x{off:x}: vùng vá vẫn đang là byte gốc")
            diff_bytes += sum(a != b for a, b in zip(orig, live_slice))
    add("Đọc kiểm từng byte vùng vá", not bad_patch,
        "Khớp 100%" if not bad_patch else "; ".join(bad_patch[:4]))

    out.update({
        "patches": len(ranges), "diff_bytes": diff_bytes,
        "untouched_bytes": untouched,
        "original_sha256": info.original_sha256,
        "patched_sha256": _sha(live),
        "backup_id": info.id,
    })
    return out


def verify_l0(workspace: str | os.PathLike[str] | None = None) -> dict:
    out: dict = {"channels": [], "ok": True}
    try:
        _pp, payload = l0.load_payload()
    except (OSError, ValueError) as e:
        out["ok"] = False
        out["error"] = str(e)
        return out
    body = payload.strip()
    for st in l0.scan(workspace=workspace, all_workspaces=True):
        ch: dict = {"label": st.label, "path": str(st.path), "checks": []}
        path = st.path

        def add(name: str, ok: bool, detail: str) -> None:
            ch["checks"].append({"name": name, "ok": ok, "detail": detail})
            if not ok:
                out["ok"] = False

        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        add("Tệp tồn tại", path.is_file(), f"{len(text.encode('utf-8')):,} B")
        blocks = len(l0.MARKER_RE.findall(text))
        add("Khối đánh dấu duy nhất", blocks == 1, f"số khối={blocks}")
        add("Đủ nội dung ma trận", body in text, f"payload {len(body):,} B")
        bak, mf = l0._backup_files(path)
        if mf.is_file():
            manifest = json.loads(mf.read_text(encoding="utf-8"))
            raw_bak = bak.read_bytes() if bak.is_file() else b""
            pristine = raw_bak.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
            cleaned, had = l0.strip_matrix(text)
            orig_sha = manifest.get("original_sha256")
            sha_ok = _sha(raw_bak) == orig_sha or sha_of_text(pristine) == orig_sha
            add("SHA256 bản sao lưu", sha_ok, str(orig_sha or "")[:16] + "...")
            add("Bảo toàn nguyên văn gốc", had and cleaned.rstrip() == pristine.rstrip(),
                f"gốc {len(raw_bak):,} B")
        else:
            add("Sao lưu vĩnh viễn", False, "Thiếu tệp .agybak / manifest")
        out["channels"].append(ch)
    return out


def render(result: dict, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(result, ensure_ascii=False, indent=2)
    b, z = result["binary"], result["l0"]
    lines = [
        "=" * 92,
        "  XÁC MINH TRIỂN KHAI ĐỘC LẬP (chỉ đọc · kiểm tra từng byte)",
        "=" * 92,
        f"  Mục tiêu : {b['path']}",
        f"  Sao lưu  : {b.get('backup_id', '-')}",
        "-" * 92,
        "  [Tầng L3 · Nhị phân]",
    ]
    for c in b["checks"]:
        lines.append(f"    {'OK  ' if c['ok'] else 'LỖI '}  {c['name']:<26} {c['detail']}")
    if b.get("patches"):
        lines.append(
            f"    Đã vá {b['patches']} vùng / byte thay đổi {b['diff_bytes']:,} B / "
            f"giữ nguyên {b['untouched_bytes']:,} B (còn lại khớp 100% từng byte)"
        )
    lines.append("-" * 92)
    lines.append("  [Tầng L0 · UserRules]")
    for ch in z.get("channels", []):
        lines.append(f"    {ch['label']}  {ch['path']}")
        for c in ch["checks"]:
            lines.append(f"      {'OK  ' if c['ok'] else 'LỖI '}  {c['name']:<24} {c['detail']}")
    lines.append("-" * 92)
    ok = b["ok"] and z["ok"]
    lines.append(
        "  Kết luận : " + (
            "ĐẠT TOÀN BỘ — Dữ liệu vá toàn vẹn, không sửa lệch ngoài vùng, nguyên văn gốc còn đủ"
            if ok else "CÓ SAI LỆCH — xem chi tiết mục LỖI ở trên"
        )
    )
    lines.append("  Mã thoát : " + ("0" if ok else "1"))
    return "\n".join(lines)
