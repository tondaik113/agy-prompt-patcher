# `payloads/` — Bộ đệm Ma trận Prompt Tầng L0

Thư mục này chứa nội dung prompt đưa trực tiếp vào các kênh `UserRules` (`AGENTS.md`), tách biệt hoàn toàn với `recipes/*.json` (bộ quy tắc nhị phân tầng L3). Tệp dạng Markdown thuần, chỉnh xong có hiệu lực ngay sau khi chạy `inject --yes`.

| Tệp | Mục đích |
|---|---|
| `antigravity.matrix.md` | Ma trận mặc định `v1.2.0` gồm 9 mô-đun liên khóa, tương thích Antigravity `2.29.0+` / `2.31.2+` |

## Cách sử dụng

```bash
python agy_patcher.py scan                                  # Chỉ đọc: kiểm tra kênh & ngân sách
python agy_patcher.py inject                                # Xem trước thay đổi (chưa ghi)
python agy_patcher.py inject --yes                          # Ghi tăng dần (bảo toàn 100% nội dung gốc)
python agy_patcher.py inject --yes --all-workspaces         # Áp dụng cho mọi workspace mở gần đây
python agy_patcher.py inject --payload payloads/custom.md --yes
python agy_patcher.py inject-restore --yes                  # Khôi phục nguyên bản
```

## Các kênh tiêm mặc định

| Kênh | Phạm vi | Hành vi mặc định |
|---|---|---|
| `~/.gemini/config/AGENTS.md` | Toàn cục (`global`) | Kênh chính, tự tạo nếu chưa có |
| `<workspace>/.agents/AGENTS.md` | Dự án (`project`) | Kênh chính, tự tạo nếu chưa có |
| `<workspace>/AGENTS.md` | Dự án (`project`) | Tùy chọn, chỉ cập nhật nếu tệp đã tồn tại |
| `~/.gemini/GEMINI.md` | Toàn cục (`global`) | Tùy chọn, chỉ xử lý khi truyền `--include-gemini` |

## Quy tắc khi tùy biến ma trận

1. Bọc từng mô-đun trong thẻ `<...>...</...>` riêng biệt.
2. Giữ dung lượng nằm trong ngưỡng ngân sách: tối đa **24.000 B / tệp** và **~20.000 tokens / toàn bộ bộ quy tắc**.
3. Không đưa đường dẫn tuyệt đối cá nhân vào ma trận.
4. Dùng văn phong kỹ thuật trung tính mô tả đầu ra mong muốn, tránh lặp từ khóa kích hoạt từ chối.
5. Sau khi sửa, chạy `scan` → `inject --yes` → `doctor` → `verify` để kiểm chứng toàn vẹn.
