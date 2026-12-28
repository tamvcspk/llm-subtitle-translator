# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-28
- Từ: Claude Code (P22c2, ảnh đi với tên) → Sang: người dùng / phiên kế
- Nhánh: `main` (`966a5cf`, CI và image xanh). Production `llm-translator` chạy `sha-966a5cf`, `speaker-engine` `sha-6bb6786`, từ 2026-12-25.

## Đã xong
- P22c2 (FR-23.8, ADR-21): đặt tên câu theo giọng. Mỗi câu hỏi đưa tối đa 3 người có ảnh, `Someone else…` mở bảng ảnh (D-27).
- Thử trên trình duyệt với dữ liệu fake: 6/6 PASS; sau đó sửa chiều cao bảng. Deploy: `/login` 200.
- Người dùng đã thử trên production: giao diện chạy được.

## Chưa làm
1. **UX duyệt người nói còn vấn đề** (người dùng báo 2026-12-28, chưa mô tả cụ thể): hỏi người dùng trước khi sửa; phiên kế làm tiếp.
   Chưa được xác nhận riêng: ảnh TMDB, ảnh mặt thật đúng người, tiếng `▶`, `Find voices again`, ngưỡng khớp (còn là số đoán).
2. Safari iPad trong Organizr; phần B–D của `VM-TEST-PLAN.md`; các số đo P22b trên VM.
3. Chưa kiểm: `ConfirmSheet` cũng dùng `size="auto"`, có thể cao hơn cần thiết.
4. P22d → P22f; mốc phát hành là P22d.

## Lưu ý cho người nhận
- Đĩa `/` của VM còn 7,8 GB; image rollback: app `sha-6bb6786`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; việc đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
