# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-29
- Từ: Claude Code (P22) → Sang: phiên test / phiên kế
- Nhánh: `main`. Đã push đến `721109c`. Local chưa push: `9075acd` và các commit sau nó (P22d, P22e, P22f, docs).
- Production `llm-translator` chạy `sha-966a5cf` (P22c2), `speaker-engine` `sha-6bb6786`. Chưa deploy P22c3 trở đi.

## Quyết định
- Người dùng muốn làm hết P22 (P22d, P22e, P22f) rồi test một lượt. D-31: những chỗ chọn của P22f.

## Đã xong
- P22c2, P22c3: code, test, `/web-test` S1–S8 đạt (fake); F1, F3 đã sửa.
- P22d, P22e, P22f: code, unit test, `bash scripts/check` → `check: OK`. Chỉ có trong repo, chưa thử trên trình duyệt.

## Chưa làm (theo thứ tự)
1. Test trình duyệt 2026-12-29 xong (fake): không lỗi chặn; đã sửa nhãn giờ lặp và vùng soạn ở màn ngang. Chưa thử: tab Watch của phim lẻ, khổ 390 px, huỷ job chuẩn bị (preview tắt memory nên không có job).
2. Ngưỡng khớp giọng đã đổi thành sim 0.35, lead 0.05 (D-32); kiểm ở S7 của test plan.
3. Push, deploy (DB lên schema 5, sao lưu `/state` trước): chỉ khi người dùng yêu cầu.
4. Còn lại của P22 ngoài code: iPad thật, CI GitHub, đo "dưới 10 quyết định" trên một tập thật. Chưa có wireframe cho màn P22d–f.

## Lưu ý cho người nhận
- Đĩa `/` của VM còn 7,8 GB; image rollback: app `sha-6bb6786`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
