# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2027-01-01 (xong code P23a)
- Nhánh: `main`. P23a nằm trong working tree, **chưa commit, chưa push**. Đã push đến `c53d50a`.
- Production `llm-translator` chạy `sha-c53d50a` (schema 5), `speaker-engine` `sha-6bb6786`. P23a không đổi schema.

## Bắt đầu từ đâu
1. P23a: trình duyệt đạt (fake). Còn commit, push + CI, deploy khi người dùng bảo.
2. Rồi P23b: `docs/design/P23-EPISODE-PAGE.md` mục 4 và 5, checklist `PLAN.md` mục P23.
3. Preview mới có series `Progress Demo` (đang chờ, chờ duyệt, chờ quota, lỗi, vừa xong).

## Còn lại ngoài P23
- Player còn thiếu: chạm đúp để tua, đặt người nói khi toàn màn hình, nhớ chế độ phát.
- P22 ngoài code: đo "dưới 10 quyết định" trên một tập thật.

## Lưu ý cho người nhận
- VM: đĩa `/` 70% (còn 12 GB). Rollback: tag `sha-ba12016`, backup `state.bak-20261231-pre-c53d50a`.
- Mật khẩu console không ở trong repo; đụng homeserver hay xoá image cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
