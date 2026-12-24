# Hướng dẫn triển khai & Nâng cấp phiên bản

## 1. Triển khai trên máy cá nhân

1. Đóng Antigravity hoàn toàn (hoặc để công cụ hỏi xác nhận đóng tự động).
2. Chạy tiền kiểm chỉ đọc:
   ```bash
   python agy_patcher.py preflight --recipes auto --all-workspaces
   ```
3. Khi kết luận là `GO`, chạy cài đặt trọn gói:
   ```bash
   python agy_patcher.py auto --recipes auto --from-factory --all-workspaces --yes
   ```
   *(Hoặc nhấp đúp `KhoiDong.bat` trên Windows / `./scripts/run.sh quick` trên Linux & macOS.)*
4. Xác minh lại bằng bộ kiểm chứng độc lập:
   ```bash
   python agy_patcher.py doctor --recipes auto
   python agy_patcher.py verify
   ```
5. Khởi động lại Antigravity.

## 2. Xử lý khi Antigravity nâng cấp phiên bản mới

Mỗi lần Antigravity cập nhật sẽ ghi đè `language_server.exe` (tầng L0 vẫn giữ nguyên):

1. Kiểm tra mức độ khớp của bộ quy tắc hiện có:
   ```bash
   python agy_patcher.py audit --recipes recipes/2.31.2.json
   ```
2. Nếu có mục báo `MISSING`, chạy chẩn đoán sai lệch anchor để tìm vị trí & câu chữ mới:
   ```bash
   python agy_patcher.py drift --recipes recipes/2.31.2.json --top 3
   ```
3. Cập nhật `anchor` (và độ dài `replacement` nếu slot đổi kích thước) vào tệp bộ quy tắc mới trong `recipes/`.
4. Kiểm toán lại cho tới khi đạt `GO`:
   ```bash
   python agy_patcher.py audit --recipes recipes/<phien-ban-moi>.json
   ```
5. Áp dụng bản vá mới và chạy `verify`.

## 3. Khôi phục nguyên bản xuất xưởng

- Windows: nhấp đúp `KhoiPhucGoc.bat`.
- Dòng lệnh: `python agy_patcher.py undo --all-workspaces --include-gemini --yes`.
- Xuất bản gốc xuất xưởng ra tệp riêng để lưu trữ: `python agy_patcher.py factory --export ./backup-goc/`.
