# Hướng dẫn đóng góp (CONTRIBUTING)

## Thêm hoặc cập nhật bộ quy tắc L3 mới

1. Tìm chuỗi prompt mục tiêu trong tệp nhị phân `language_server` bằng `python agy_patcher.py status` hoặc `python agy_patcher.py drift`.
2. Bổ sung khai báo quy tắc trong `tools/gen_recipes.py` (hoặc tệp JSON trong `recipes/`):
   - `anchor`: tiền tố duy nhất của chuỗi gốc (**thuần ASCII**). Giữ nguyên lỗi chính tả gốc nếu có (vd: `commmands`) vì đó là anchor rất ổn định.
   - `replacement`: chuỗi thay thế **thuần ASCII**, có độ dài nhỏ hơn hoặc bằng độ dài slot (hoặc độ dài `anchor` với `mode="raw"`).
   - `mode`: ưu tiên `replace` hoặc `raw`; chỉ dùng `blank` khi chắc chắn slot không dính chuỗi hằng số khác.
   - `match_all`: đặt `true` nếu chuỗi xuất hiện hợp lệ ở nhiều vị trí.
3. Kiểm tra bằng lệnh:
   ```bash
   python agy_patcher.py audit --recipes recipes/<phien-ban>.json
   python agy_patcher.py plan --recipes recipes/<phien-ban>.json
   python -m unittest discover -s tests -v
   ```

## Nguyên tắc thiết kế bắt buộc

- Không hardcode đường dẫn tuyệt đối của máy cá nhân trong mã nguồn.
- Mọi lệnh mặc định phải là **chỉ đọc**; mọi đường dẫn ghi tệp đều bắt buộc xác nhận tường minh (`confirm=True` / `--yes`).
- Bảo toàn tuyệt đối quy tắc **đẳng dài** cho nhị phân L3 — không bao giờ thay đổi kích thước tệp `language_server`.
- Các tệp `.bat` trên Windows bắt buộc thuần ASCII + kết thúc dòng CRLF (`python tools/check_launcher.py`).
- Chỉ dùng thư viện chuẩn Python 3.9+ ở runtime (không phụ thuộc gói ngoài).
