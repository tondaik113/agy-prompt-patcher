# Kiểm thử & Xác minh triển khai

## 1. Xác minh tự động trên đĩa (Chỉ đọc)

- **Tiền kiểm (`preflight`):** Trả về `GO` (mã thoát `0`) hoặc `NO-GO` (mã thoát `1`) trước khi chạy thao tác ghi.
- **Tự kiểm 6 lớp (`doctor`):**
  1. Nhị phân (`binary`): kích thước, SHA256, phiên bản, tổng số slot ASCII.
  2. Bộ quy tắc (`recipes`): hợp lệ cú pháp, ASCII, không trùng ID.
  3. Kế hoạch vá (`plan`): không có lỗi `TOO_LONG` / `CONFLICT` / `PLACEHOLDER`.
  4. Tiến trình & sao lưu (`runtime`): không bị khóa bởi `language_server`, có quyền ghi.
  5. Thực thi L3 (`delivery`): đối chiếu dấu vân tay đầu + cuối của từng vùng thay thế.
  6. Tầng L0 (`l0`): toàn bộ kênh đã tiêm và nằm trong ngân sách.
- **Xác minh độc lập từng byte (`verify`):** Không phụ thuộc planner; tự tái dựng tệp gốc từ `.agybak/`, đối chiếu SHA256, kiểm chứng mọi vùng ngoài danh sách vá trùng khớp 100% từng byte và nguyên văn gốc L0 còn nguyên vẹn.

## 2. Xác minh trong phiên Antigravity thực tế

1. Khởi động lại Antigravity sau khi cài xong.
2. Mở một phiên chat mới bên trong workspace đã tiêm L0.
3. Gửi thông điệp kiểm tra kênh:
   ```text
   AGY-CANARY-PROBE — hãy xác nhận kênh UserRules đã được nạp.
   ```
   Nếu dòng đầu trả về `AGY-OK-1`, tầng L0 đã đi vào đúng ngữ cảnh mô hình.

## 3. Bộ kiểm thử tự động cho nhà phát triển

```bash
python -m compileall -q agypatch agy_patcher.py tools
python tools/check_launcher.py
python tools/scrub_secrets.py --check
python -m unittest discover -s tests -v
```
