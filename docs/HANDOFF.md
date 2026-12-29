# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-29
- Từ: Claude Code (P22) → Sang: phiên kế
- Nhánh: `main`. Đã push đến `721109c`. Local chưa push: `9075acd` (fix F1, F3), `36ee423` (revert D-30, trả lại handoff này).
- Production `llm-translator` chạy `sha-966a5cf` (P22c2), `speaker-engine` `sha-6bb6786`. Chưa deploy P22c3.

## Quyết định
- Người dùng muốn làm **hết P22** (P22d, P22e, P22f) rồi test một lượt. Lý do: P22c2 chưa test nên giá trị chưa rõ, nên làm đủ rồi mới test. Không dừng P22 (đã hoàn tác D-30).

## Đã xong
- P22c2, P22c3: code, unit test, `check: OK`; `/web-test` S1–S8 đạt (fake); F1, F3 đã sửa (commit `9075acd`, chưa push).
- D-29: ngưỡng khớp đo trên track thật, đề xuất sim 0.35 lead 0.05; chưa đổi.

## Chưa làm (theo thứ tự)
1. P22d (UX 6.10.3, PLAN.md): lối vào `Review first, then translate`, Estimate chuẩn bị, chuỗi job `media → speakers → extract → suggest`, trang duyệt Voices → Who talks to whom → New names and terms → Translate.
2. P22e (UX 6.10.4): tab Watch với video, phụ đề, dải thời gian, `Flag line`.
3. P22f (UX 6.10.4): Edit mode cạnh video, `Set from player`, "Make this a rule".
4. Một lượt test trình duyệt sau khi xong cả ba (`test-plan`, fake, không gọi model).
5. Quyết ngưỡng khớp (D-29). Push, deploy (schema 3, sao lưu `/state` trước): chỉ khi người dùng yêu cầu.

## Lưu ý cho người nhận
- Đây là khối việc lớn (ba phase, có server và console). Nên làm từng phase, commit từng phase, và `implement-phase` cho mỗi phase.
- Test plan cũ đã lưu ở `local-state/handoff/archive/`.
- Đĩa `/` của VM còn 7,8 GB; image rollback: app `sha-6bb6786`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
