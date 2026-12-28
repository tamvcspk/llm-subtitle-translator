# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-28
- Từ: Claude Code (P22c3, gọt màn Speakers) → Sang: người dùng / phiên kế
- Nhánh: `main`, đã push; CI và Docker image xanh (`721109c`). Chưa deploy.
- Production `llm-translator` chạy `sha-966a5cf` (P22c2), `speaker-engine` `sha-6bb6786`, từ 2026-12-25.

## Đã xong
- P22c3 (D-28, UX 6.10.5, wireframe 3g): một luồng People → Check → Result; nghe được câu mẫu của tập trước. `bash scripts/check`: `check: OK`. Đã đi thử luồng bằng Playwright, không lỗi console.

## Chưa làm (theo thứ tự)
1. Chạy `/web-test` (`local-state/handoff/TEST-PLAN.md`, fake, S1–S8), rồi iPad trong Organizr.
2. Người dùng quyết ngưỡng khớp (D-29 đề xuất sim 0.35, lead 0.05); đổi thì sửa `domain/speakers.py` và test.
3. Deploy: schema DB lên 3, sao lưu `/state` trước; chưa kiểm image cũ có chạy trên schema mới (rollback).
4. Đã đo ngưỡng trên track thật (D-29). Mức 5 người / 5 câu hỏi vẫn chưa đo.
5. Chưa được xác nhận riêng: ảnh TMDB, ảnh mặt thật đúng người, tiếng `▶`, `Find voices again`; phần B–D của `VM-TEST-PLAN.md`; số đo P22b.
6. Sau P22c3: P22d → P22f; mốc phát hành là P22d.

## Khác với wireframe
- Giọng admin đã đặt tên mà có câu nghe như người khác không còn được báo.

## Lưu ý cho người nhận
- Đĩa `/` của VM còn 7,8 GB; image rollback: app `sha-6bb6786`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; việc đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
