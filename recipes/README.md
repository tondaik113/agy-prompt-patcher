# Bộ quy tắc Tầng L3 (`recipes/`)

Mỗi tệp JSON trong thư mục này là một bộ quy tắc khai báo độc lập theo phiên bản Antigravity. Công cụ **không lưu offset cố định hay khóa kích thước `exe_size`**, mà định vị động tại thời điểm chạy bằng chuỗi neo (`anchor`).

```bash
# Tự động chọn bộ quy tắc phù hợp nhất với nhị phân hiện tại
python agy_patcher.py status --recipes auto

# Dùng bộ quy tắc chỉ định
python agy_patcher.py status --recipes recipes/2.31.2.json

# Khảo sát & sinh lại bộ quy tắc cho bản build mới
python tools/gen_recipes.py --report-only
python tools/gen_recipes.py --out recipes/<phien-ban-moi>.json
```

## Cấu trúc các trường

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `id` | string | Mã định danh duy nhất của quy tắc |
| `group` | string | Nhóm hiển thị trên CLI và GUI |
| `title` | string | Mô tả ngắn bằng tiếng Việt |
| `anchor` | string | Tiền tố duy nhất của chuỗi prompt gốc trong nhị phân (**bắt buộc ASCII**) |
| `replacement` | string | Chuỗi thay thế mới (**bắt buộc ASCII**, bỏ qua khi `mode=blank`) |
| `mode` | `replace` \| `raw` \| `blank` | `replace`: ghi đè đẳng dài toàn slot; `raw`: chỉ ghi đúng độ dài `anchor`; `blank`: phủ `0x20` cả slot |
| `match_all` | bool | `true` để vá toàn bộ vị trí xuất hiện thay vì chỉ vị trí đầu tiên |
| `enabled` | bool | Bật/tắt mặc định khi chạy `status` / `plan` / `apply` |
| `scope` | `in-scope` \| `excluded` | Mục `excluded` luôn bị khóa tắt khi nạp để giữ nguyên endpoint chuẩn |
| `note` | string | Ghi chú kỹ thuật & cảnh báo |

## Ràng buộc an toàn do engine kiểm tra tự động

- `anchor` và `replacement` bắt buộc thuần ASCII.
- Độ dài `replacement` không được vượt quá dung lượng slot (hoặc độ dài `anchor` với `mode=raw`); nếu vượt sẽ báo `TOO_LONG` và từ chối ghi.
- Số lượng và kiểu placeholder Go (`%s`, `%d`, `%q`, `%[1]q`, ...) phải khớp tuyệt đối, nếu lệch sẽ báo `PLACEHOLDER` và từ chối ghi.
- Hai quy tắc không được ghi đè lên cùng một khoảng byte (`CONFLICT`).
- Tuyệt đối không đặt `anchor` vào tên định danh trần nằm trong bảng hằng chuỗi Go (như `vet_destruction`, `vet_irreversible`, `vet_remy_policy`), vì sẽ làm hỏng tra cứu chuỗi runtime.
