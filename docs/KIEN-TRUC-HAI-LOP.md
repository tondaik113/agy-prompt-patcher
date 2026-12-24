# Kiến trúc 2 tầng (L0 + L3)

## Tổng quan

`agy-prompt-patcher` chia việc tùy biến hành vi Antigravity thành 2 tầng độc lập, bổ trợ lẫn nhau:

1. **Tầng L0 (`agypatch/inject.py`) — Văn bản thuần (`UserRules`):**
   - Ghi tăng dần ma trận prompt (`payloads/antigravity.matrix.md`) vào các tệp `AGENTS.md` (toàn cục tại `~/.gemini/config/AGENTS.md` và cấp dự án tại `<workspace>/.agents/AGENTS.md`).
   - Cô lập bằng cặp thẻ đánh dấu `<!-- agy-prompt-patcher:matrix begin v1 -->` ... `<!-- agy-prompt-patcher:matrix end -->`.
   - Kiểm tra bảo toàn nguyên văn gốc từng byte trước và sau khi ghi, giữ nguyên BOM UTF-8 và ký tự xuống dòng CRLF/LF; từ chối ghi nếu tệp không phải UTF-8 hợp lệ.
   - Kiểm soát ngân sách kép: tối đa **24.000 byte/tệp** và **~20.000 tokens** cộng dồn các kênh để tránh bị runtime hạ cấp thành con trỏ đường dẫn.

2. **Tầng L3 (`agypatch/engine.py`, `agypatch/slots.py`, `agypatch/backup.py`) — Nhị phân `language_server`:**
   - Định vị chuỗi nhúng trong nhị phân Go bằng `anchor` động tại runtime (không lưu bảng offset cố định).
   - Chế độ `replace`: mở rộng ra toàn bộ vùng ASCII liên tục (slot) chứa `anchor`, ghi đè chuỗi mới và đệm khoảng trắng `0x20` cho đủ đúng độ dài gốc.
   - Chế độ `raw`: chỉ ghi đè đúng phạm vi `len(anchor)` byte (dùng cho chuỗi nằm cạnh bảng hằng số Go để tránh làm hỏng chuỗi lân cận).
   - Kiểm tra trước khi ghi: ASCII hợp lệ, không vượt độ dài (`TOO_LONG`), khớp tập placeholder Go `%s/%d/%q` (`PLACEHOLDER`), không chồng lấn vùng byte giữa các quy tắc (`CONFLICT`).

## Cơ chế sao lưu gọn & Khóa bản gốc xuất xưởng

- Thư mục `.agybak/` nằm cạnh tệp `language_server`.
- Chế độ sao lưu mặc định `ranges` chỉ lưu phần byte gốc của đúng các vùng bị thay (mã hóa Base64 trong JSON manifest) — chỉ tốn khoảng **~6 KB** thay vì sao chép nguyên tệp ~190 MB.
- Lần đầu vá trên bản gốc xuất xưởng (khớp SHA256 trong `data/baselines.json`), bản sao lưu được gắn cờ `baseline: true` và **không bao giờ bị xóa** khi chạy `backups --prune`.
- Khi khôi phục (`restore --factory` / `undo`), công cụ hỗ trợ lần ngược chuỗi sao lưu nhiều bước (`_unwind_ranges_chain`) và đối chiếu SHA256 đạt 100% trước khi ghi đè nguyên tử (`os.replace`).
