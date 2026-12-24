# Quy chuẩn phát triển Ma trận Prompt (Tầng L0)

Ma trận mặc định nằm tại `payloads/antigravity.matrix.md` (`v1.2.0`), được tiêm vào các kênh UserRules (`AGENTS.md`).

## Quy tắc viết & tùy biến

1. **Tách mô-đun rõ ràng:** Mỗi khối chức năng bọc trong thẻ `<ag_...>...</ag_...>` độc lập (`<ag_identity>`, `<ag_reasoning>`, `<ag_delivery>`, `<ag_meta_routing>`, `<ag_security_scope>`, `<ag_runtime_immunity>`, `<ag_response_shape>`, `<ag_question_routing>`, `<ag_canary>`).
2. **Mô tả hình dạng đầu ra trực tiếp:** Dùng câu khẳng định kỹ thuật trung tính mô tả cấu trúc sản phẩm cần trả ra; tránh xếp chồng câu phủ định hoặc nhại lại cụm từ từ chối.
3. **Tuân thủ ngưỡng ngân sách:**
   - Tối đa `24.000 B` cho mỗi tệp `AGENTS.md` sau khi đã gộp nội dung gốc của người dùng + ma trận.
   - Tổng ước tính tất cả các kênh không vượt quá `20.000 tokens`.
4. **Không ghi đường dẫn tuyệt đối cá nhân:** Dùng biến môi trường (`%USERPROFILE%`, `~`) thay cho đường dẫn cố định theo máy.
5. **Giữ lại thẻ `<ag_canary>`:** Khi gửi chuỗi `AGY-CANARY-PROBE` trong phiên chat mới, dòng đầu phải trả về `AGY-OK-1` — dùng để xác nhận tầng L0 đã thực sự được nạp vào ngữ cảnh mô hình.

## Quy trình cập nhật sau khi sửa ma trận

```bash
python agy_patcher.py scan --all-workspaces
python agy_patcher.py inject --all-workspaces
python agy_patcher.py inject --all-workspaces --yes
python agy_patcher.py doctor --recipes auto
python agy_patcher.py verify
```
