# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-28
- Từ: Claude Code (P22c3, gọt màn Speakers) → Sang: người dùng / phiên kế
- Nhánh: `main`, P22c3 đã commit (`284fe88`, `69f090e`, `f4f288a` và commit handoff này), **chưa push**, chưa deploy.
- Production `llm-translator` chạy `sha-966a5cf` (P22c2), `speaker-engine` `sha-6bb6786`, từ 2026-12-25.

## Đã xong
- P22c3 (D-28, UX 6.10.5, wireframe 3g): một luồng People → Check → Result; nhãn `S9` không đứng cạnh câu đã có tên; code và unit test. `bash scripts/check`: `check: OK`.

## Chưa làm (theo thứ tự)
1. Thử P22c3 trên trình duyệt (chưa mở lần nào; skill `test-plan`), rồi iPad trong Organizr.
2. Push để CI chạy (hỏi người dùng); chỉ tick P22c3 trong `PLAN.md` khi CI xanh.
3. Deploy: schema DB lên 3, sao lưu `/state` trước; chưa kiểm image cũ có chạy trên schema mới (rollback).
4. Đo ngưỡng khớp 0.25/0.05 trên track thật (cần người dùng cho phép vào homeserver). Mức 5 người / 5 câu hỏi cũng là số chọn, chưa đo.
5. Chưa được xác nhận riêng: ảnh TMDB, ảnh mặt thật đúng người, tiếng `▶`, `Find voices again`; phần B–D của `VM-TEST-PLAN.md`; số đo P22b.
6. Sau P22c3: P22d → P22f; mốc phát hành là P22d.

## Khác với wireframe
- Người đã nhận ra từ tập trước: xem và gỡ câu mẫu được, chưa nghe được.
- Giọng admin đã đặt tên mà có câu nghe như người khác không còn được báo.

## Lưu ý cho người nhận
- Đĩa `/` của VM còn 7,8 GB; image rollback: app `sha-6bb6786`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; việc đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
