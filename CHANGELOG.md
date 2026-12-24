# Nhật ký thay đổi (CHANGELOG)

## v1.0.0 — Bản Tiếng Việt Hoàn Chỉnh

### Việt hóa toàn diện
- Việt hóa 100% giao diện CLI (`agy_patcher.py`), luồng nhanh (`quick.py`), khôi phục (`undo.py`), tiền kiểm (`preflight.py`), tự kiểm 6 lớp (`doctor.py`), xác minh từng byte (`verify.py`), kiểm toán (`audit.py`), chẩn đoán sai lệch (`drift.py`), tầng L0 (`inject.py`), bộ công cụ `tools/`, tiêu đề/ghi chú quy tắc `recipes/*.json` và toàn bộ tài liệu `docs/`.
- Chuyển các launcher Windows sang tên gọn thuần ASCII + CRLF: `KhoiDong.bat`, `KhoiPhucGoc.bat`, `MoMenu.bat`.

### Tính năng mới bổ sung
- **Giao diện đồ họa 3 tab hoàn chỉnh (`agypatch/gui.py`):** Bổ sung quản lý tầng L0 UserRules, thao tác trọn gói 2 tầng, chạy Preflight / Doctor / Verify / Audit / Drift, xuất bản gốc xuất xưởng, dọn bản sao lưu cũ, nút đóng Antigravity an toàn và sửa lỗi không đổi được bộ quy tắc từ Combobox.
- **Menu tương tác tiếng Việt (`agypatch/menu.py` & lệnh `menu`):** 9 chức năng trực quan ngay trên console.
- **Tự động chọn bộ quy tắc tốt nhất (`--recipes auto` & `select_best_recipe()`):** Tự chấm điểm tỉ lệ khớp với tệp `language_server` đang cài trên máy.
- **Tích hợp lệnh `verify` vào CLI chính (`agypatch/verify.py`):** Xác minh độc lập từng byte ngay cả khi đóng gói thành `.exe`.
- **Tiện ích đóng tiến trình an toàn (`stop-app --yes` & cờ `--stop-app`):** Luôn hỏi xác nhận trước khi dừng Antigravity / `language_server` đang giữ khóa tệp.
- **Sửa khám phá workspace đa nền tảng (`agypatch/inject.py`):** `recent_workspaces()` hỗ trợ đầy đủ Windows (`%APPDATA%`), macOS (`~/Library/Application Support`) và Linux (`$XDG_CONFIG_HOME` / `~/.config`).
- **Đóng gói `.exe` độc lập tiếng Việt (`scripts/build_exe.ps1`):** Hỗ trợ PyInstaller (`sys.frozen` / `sys._MEIPASS`) đồng thời ưu tiên thư mục `recipes/` và `payloads/` đặt ngoài nếu có.
- **Cập nhật `scripts/run.sh` (Linux/macOS):** Mặc định dùng `--recipes auto` và hỗ trợ đủ các chế độ `menu`, `quick`, `undo`, `doctor`, `verify`, `gui`.
