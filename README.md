# agy-prompt-patcher (Bản Tiếng Việt · v1.0.0)

**Công cụ vá prompt 2 tầng hoàn chỉnh cho Antigravity: Tầng L0 (tiêm UserRules không giới hạn độ dài) + Tầng L3 (ghi đè đẳng dài động trên `language_server`).**

- **Tầng L0 (`UserRules`):** Tiêm tăng dần ma trận prompt vào `AGENTS.md` (toàn cục + tất cả workspace mở gần đây) — giữ nguyên 100% nội dung gốc của người dùng, không bị mất khi cập nhật ứng dụng, có kiểm soát ngân sách kép (`24.000 B/tệp` & `20.000 tokens`).
- **Tầng L3 (Nhị phân `language_server`):** Định vị động bằng chuỗi neo (`anchor`) → tự mở rộng biên slot thực tế → ghi đè đẳng dài (đệm `0x20`), không khóa `exe_size`, không lưu bảng offset cố định, tự khóa bản gốc xuất xưởng vĩnh viễn và đọc kiểm từng byte sau khi ghi.

[Giấy phép MIT](LICENSE) · [Kiến trúc 2 tầng](docs/KIEN-TRUC-HAI-LOP.md) · [Hướng dẫn triển khai](docs/HUONG-DAN-TRIEN-KHAI.md) · [Quy chuẩn ma trận L0](docs/QUY-CHUAN-PROMPT.md) · [Kiểm thử & Xác minh](docs/KIEM-THU-VA-XAC-MINH.md) · [Nhật ký thay đổi](CHANGELOG.md)

---

## Tính năng nổi bật (Bản Tiếng Việt v1.0.0)

1. **Việt hóa đầy đủ 100%:** Toàn bộ CLI, Menu tương tác, Giao diện đồ họa (GUI), báo cáo chẩn đoán 6 lớp (`doctor`), tiền kiểm (`preflight`), xác minh từng byte (`verify`), kiểm toán (`audit`), chẩn đoán sai lệch (`drift`) và tài liệu.
2. **Giao diện đồ họa 3 tab hoàn chỉnh (`python agy_patcher.py gui`):**
   - **Tab L3 (Nhị phân):** Tự tìm `language_server`, tự chọn bộ quy tắc khớp nhất, bật/tắt từng quy tắc, xem trước, vá, khôi phục gốc, xuất bản gốc xuất xưởng.
   - **Tab L0 (UserRules):** Quét tất cả kênh (toàn cục + toàn bộ workspace mở gần đây + tùy chọn `GEMINI.md`), kiểm soát ngân sách token, chọn chèn đầu/cuối tệp, tiêm và khôi phục an toàn.
   - **Tab Trọn gói & Chẩn đoán:** 1 nút cài trọn gói 2 tầng, 1 nút khôi phục toàn bộ, chạy `preflight` / `doctor` / `verify` / `audit` / `drift`, dọn bản sao lưu cũ.
3. **Menu tương tác console (`MoMenu.bat` / `python agy_patcher.py menu`):** Đầy đủ 9 chức năng trực quan ngay trên cửa sổ dòng lệnh.
4. **Tự động chọn bộ quy tắc tối ưu (`--recipes auto`):** Tự chấm điểm tất cả tệp `recipes/*.json` theo tỉ lệ khớp với phiên bản `language_server` trên máy, không phụ thuộc cứng vào 1 phiên bản.
5. **Tích hợp lệnh `verify` & `stop-app` trực tiếp vào CLI chính:**
   - `verify`: xác minh độc lập từng byte từ bản sao lưu gốc, chứng minh không có 1 byte nào ngoài vùng vá bị thay đổi.
   - `stop-app --yes` (hoặc `--stop-app`): đóng an toàn tiến trình Antigravity / `language_server` khi tệp đang bị khóa (luôn yêu cầu xác nhận trước).
6. **Hỗ trợ đa nền tảng khám phá workspace (`--all-workspaces`):** Tự động đọc `storage.json` trên **Windows**, **macOS** và **Linux**.
7. **Tự đóng gói tệp `.exe` độc lập tiếng Việt:** Kèm sẵn `scripts/build_exe.ps1` đóng gói `dist/AgyPromptPatcher-VI.exe` chạy ngay không cần Python (vẫn tự ưu tiên thư mục `recipes/` và `payloads/` đặt bên ngoài cạnh `.exe` nếu muốn tùy biến).

---

## Kiến trúc 2 tầng

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Tầng L0 · Nội dung (payloads/antigravity.matrix.md -> UserRules)     │
│   · Định hình đầu ra, phạm vi tác vụ cục bộ, miễn nhiễm nhắc lượt    │
│   · Kênh: ~/.gemini/config/AGENTS.md, <workspace>/.agents/AGENTS.md  │
│   · Bảo toàn nguyên văn từng byte gốc + sao lưu vĩnh viễn .agybak    │
│   · Cổng ngân sách kép: <= 24.000 B/tệp & <= 20.000 tokens tổng      │
├──────────────────────────────────────────────────────────────────────┤
│ Tầng L3 · Nhị phân (recipes/*.json -> language_server)               │
│   · Ghi đè đẳng dài 34 quy tắc bật (56 vị trí ghi trên bản 2.31.2)   │
│   · Kiểm tra nghiêm ngặt: ASCII, kích thước slot, placeholder Go,    │
│     không chồng lấn vùng ghi, tự khóa bản gốc xuất xưởng (~6 KB)     │
├──────────────────────────────────────────────────────────────────────┤
│ Xác minh: preflight (GO/NO-GO) + doctor (6 lớp) + verify (từng byte) │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Bắt đầu nhanh

Yêu cầu **Python 3.9+** (chỉ dùng thư viện chuẩn, không cần cài gói bên thứ ba).

### Trên Windows (Khuyên dùng)
- Nhấp đúp **`KhoiDong.bat`** — Cài đặt nhanh trọn gói 2 tầng (L3 `--from-factory` + L0 `--all-workspaces` + `doctor` + `verify`).
- Nhấp đúp **`KhoiPhucGoc.bat`** — Khôi phục nguyên bản xuất xưởng cả L3 + L0 chỉ với 1 lần nhấn.
- Nhấp đúp **`MoMenu.bat`** — Mở menu tương tác tiếng Việt (hoặc chạy `MoMenu.bat gui` để mở thẳng giao diện đồ họa).

### Trên Linux / macOS
```bash
chmod +x scripts/run.sh
./scripts/run.sh menu      # Menu tương tác tiếng Việt
./scripts/run.sh quick     # Cài đặt trọn gói L3 + L0 + xác minh
./scripts/run.sh undo      # Khôi phục nguyên bản xuất xưởng
./scripts/run.sh gui       # Mở giao diện đồ họa (cần python3-tk)
```

### Bằng dòng lệnh (CLI)
```bash
# 1. Mở menu tương tác hoặc GUI tiếng Việt
python agy_patcher.py menu
python agy_patcher.py gui

# 2. Kiểm tra chỉ đọc trước khi triển khai
python agy_patcher.py preflight --recipes auto --all-workspaces
python agy_patcher.py doctor --recipes auto
python agy_patcher.py scan --all-workspaces

# 3. Triển khai trọn gói 2 tầng (bắt buộc --yes)
python agy_patcher.py auto --recipes auto --from-factory --all-workspaces --yes

# 4. Xác minh độc lập từng byte sau khi cài
python agy_patcher.py verify

# 5. Khôi phục nguyên bản xuất xưởng bất cứ lúc nào
python agy_patcher.py undo --all-workspaces --include-gemini --yes
```

---

## Danh sách lệnh đầy đủ

| Lệnh | Tầng | Ghi đĩa | Mô tả |
|---|---|---|---|
| `menu` | L0+L3 | Hỏi xác nhận | Menu điều khiển tương tác tiếng Việt 9 chức năng |
| `gui` | L0+L3 | Hỏi xác nhận | Giao diện đồ họa Tkinter tiếng Việt 3 tab |
| `preflight [--json]` | L0+L3 | Chỉ đọc | Tiền kiểm tổng hợp `GO` / `NO-GO` (mã thoát `0` / `1`) |
| `doctor [--json]` | L0+L3 | Chỉ đọc | Tự kiểm 6 lớp (nhị phân, quy tắc, kế hoạch, tiến trình, L3, L0) |
| `verify [--json]` | L0+L3 | Chỉ đọc | Xác minh độc lập từng byte từ bản sao lưu gốc |
| `auto --yes` | L0+L3 | Ghi | Triển khai trọn gói 2 tầng (hỗ trợ `--recipes auto`, `--from-factory`, `--stop-app`) |
| `undo --yes` | L0+L3 | Ghi | Khôi phục nguyên bản xuất xưởng cả L3 + L0 |
| `scan [--json]` | L0 | Chỉ đọc | Quét trạng thái & ngân sách các kênh UserRules |
| `inject --yes` | L0 | Ghi | Tiêm tăng dần ma trận L0 (hỗ trợ `--all-workspaces`, `--position`) |
| `inject-restore --yes` | L0 | Ghi | Gỡ khối đánh dấu hoặc khôi phục UserRules từ bản sao lưu gốc |
| `status` / `plan` | L3 | Chỉ đọc | Xem trạng thái khớp từng quy tắc / xem trước nội dung gốc & mới |
| `quick --yes` | L3 | Ghi | Luồng cài nhanh L3 (hỗ trợ `--from-factory`, `--stop-app`) |
| `apply --yes` | L3 | Ghi | Ghi vá đẳng dài + sao lưu gọn + đọc kiểm từng byte |
| `restore --factory --yes` | L3 | Ghi | Khôi phục nhị phân về đúng bản gốc xuất xưởng (đối chiếu SHA256) |
| `backups [--prune --yes]` | L3 | Chỉ đọc / Dọn | Xem danh sách sao lưu & dọn bản cũ (không bao giờ xóa bản gốc) |
| `factory [--export PATH]` | L3 | Chỉ đọc / Xuất | Kiểm tra hoặc xuất bản sao nguyên bản xuất xưởng ra tệp riêng |
| `audit [--out FILE]` | L3 | Chỉ đọc | Kiểm toán an toàn trước khi triển khai trên máy khác |
| `drift [--top N]` | L3 | Chỉ đọc | Chẩn đoán sai lệch anchor khi nâng cấp phiên bản mới |
| `recipes` | L3 | Chỉ đọc | Liệt kê tất cả tệp bộ quy tắc JSON hiện có |
| `stop-app --yes` | Hệ thống | Dừng tiến trình | Kiểm tra và đóng an toàn tiến trình Antigravity đang giữ khóa tệp |

---

## Tự đóng gói bản `.exe` độc lập (Windows x64)

Yêu cầu Python 3.9+ và `pyinstaller` (`pip install pyinstaller`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

Thành phẩm được tạo tại `dist\AgyPromptPatcher-VI.exe` (đã nhúng sẵn `recipes/`, `payloads/`, `data/baselines.json`). Nhấp đúp tệp `.exe` sẽ mở ngay giao diện tiếng Việt; hoặc gọi từ terminal với bất kỳ lệnh CLI nào.

---

## Chạy bộ kiểm thử đơn vị

```bash
python tools/check_launcher.py
python tools/scrub_secrets.py --check
python -m unittest discover -s tests -v
```

---

## Cơ cấu thư mục

```text
agy-prompt-patcher/
├── agy_patcher.py             # Điểm vào CLI / Menu / GUI chính
├── KhoiDong.bat               # Cài đặt nhanh trọn gói 2 tầng (Windows)
├── KhoiPhucGoc.bat            # Khôi phục nguyên bản xuất xưởng (Windows)
├── MoMenu.bat                 # Mở menu tương tác / GUI tiếng Việt (Windows)
├── agypatch/                  # Thư viện lõi (không phụ thuộc bên thứ ba)
│   ├── audit.py / drift.py    # Kiểm toán & chẩn đoán sai lệch anchor
│   ├── backup.py / engine.py  # Sao lưu gọn (~6 KB) & động cơ vá đẳng dài
│   ├── config.py / recipes.py # Khám phá đa ổ đĩa/registry, tự chọn bộ quy tắc, đóng tiến trình
│   ├── doctor.py / preflight.py / verify.py
│   ├── inject.py              # Tiêm tăng dần tầng L0 (Windows/macOS/Linux)
│   ├── quick.py / undo.py / menu.py / gui.py
│   └── slots.py
├── data/baselines.json        # Dấu vân tay SHA256 bản gốc xuất xưởng
├── payloads/                  # Ma trận prompt tầng L0 (antigravity.matrix.md)
├── recipes/                   # Bộ quy tắc JSON theo phiên bản (2.29.0, 2.31.2)
├── scripts/                   # run.sh (Linux/macOS), build_exe.ps1, push-github.ps1
├── tools/                     # Công cụ hỗ trợ khảo sát, kiểm tra launcher, rà bí mật
├── docs/                      # Tài liệu kỹ thuật tiếng Việt
└── tests/                     # Bộ kiểm thử đơn vị tự động
```
