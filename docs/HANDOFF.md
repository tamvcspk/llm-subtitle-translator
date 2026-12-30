# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-31
- Từ: Claude Code (bản thử player) → Sang: người dùng thử / phiên kế
- Nhánh: `main`. Đã push đến `c94563e`; CI và Docker image xanh, image `sha-c94563e`.
- Production `llm-translator` chạy `sha-c94563e` (deploy 2026-12-31, schema 5), `speaker-engine` `sha-6bb6786`.

## Quyết định
- D-33: bản thử player toàn màn hình (`media-chrome`) trong tab Watch.
- Bố cục mới của trang tập phim (xoay quanh player) và theo dõi tiến trình: mới đề xuất, chưa duyệt. Cần wireframe và người dùng duyệt trước khi code.

## Đã xong
- P22 (d, e, f) và player: code, unit test, `check: OK`, đã deploy.

## Chưa làm (theo thứ tự)
1. Người dùng thử player: iPad qua Organizr (toàn màn hình hay `Theater`, phụ đề và hộp lý do, chạm một lần), Windows.
2. Sau khi thử: wireframe trang tập phim mới và thanh tiến trình, rồi thêm phase vào PLAN.md.
3. Player còn thiếu: chạm đúp để tua, đặt người nói khi đang toàn màn hình.
4. Còn lại của P22 ngoài code: đo "dưới 10 quyết định" trên một tập thật.

## Lưu ý cho người nhận
- Đĩa `/` của VM còn 5,6 GB; rollback: tag `sha-0f4dc25`, backup `state.bak-20261231-pre-c94563e`. Xoá image phải hỏi người dùng.
- Mật khẩu console không ở trong repo; đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
