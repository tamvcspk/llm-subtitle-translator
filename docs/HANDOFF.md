# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-29
- Từ: Claude Code (P22, Speakers) → Sang: phiên sau
- Nhánh: `main`. Đã push đến `721109c` (P22c3 + D-29). Commit `fix(P22c3)` (sửa F1, F3 của test) **chưa push**.
- Production `llm-translator` chạy `sha-966a5cf` (P22c2), `speaker-engine` `sha-6bb6786`, từ 2026-12-25. Chưa deploy P22c3.

## Quyết định
- Người dùng dừng P22 ở đây (D-30): không làm P22d, P22e, P22f. Lý do: giá trị sử dụng không cao.
- Tập đang có trạng thái P22c2/P22c3 (màn Speakers People → Check → Result) giữ nguyên trong code.

## Đã xong
- P22c3: code, unit test, `bash scripts/check`: `check: OK`.
- `/web-test` S1–S8 đạt (2026-12-28, fake). Đã sửa F1 (nút `Remove sample` ở 390 px) và F3 (dòng `Done` còn sau `Undo matching`).
- D-29: đo ngưỡng khớp trên track thật. Đề xuất 0.35 (lead 0.05), chưa đổi.

## Chưa làm
1. Quyết ngưỡng khớp: 0.25 hay 0.35 (D-29). Đổi thì sửa `domain/speakers.py` và test.
2. Push commit `fix(P22c3)` (hỏi người dùng).
3. Deploy P22c2/P22c3 (schema DB lên 3, sao lưu `/state` trước). Chỉ khi người dùng yêu cầu.
4. Chưa thử trên iPad trong Organizr; chưa xác nhận ảnh TMDB và tiếng `▶`.

## Lưu ý cho người nhận
- Test plan đã lưu trữ ở `local-state/handoff/archive/`; plan hiện tại trong `local-state/handoff/TEST-PLAN.md` là của P22c3.
- Đĩa `/` của VM còn 7,8 GB; image rollback: app `sha-6bb6786`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; việc đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
