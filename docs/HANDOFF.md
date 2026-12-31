# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-31 (đóng phiên)
- Từ: Claude Code (player) → Sang: người dùng thử / phiên kế
- Nhánh: `main`. Đã push đến `c53d50a` (CI, image xanh); sau đó chỉ có commit tài liệu, chưa push.
- Production `llm-translator` chạy `sha-c53d50a` (schema 5), `speaker-engine` `sha-6bb6786`.

## Quyết định
- D-33: player toàn màn hình (`media-chrome`) trong tab Watch; mặc định phát từng câu (`Line`), có `Repeat`, `All`; câu trước/sau phát ngay.
- Người dùng dùng cả Windows và iPad; toàn màn hình là cách xem chính; thông báo chỉ cần trong app.

## Đã xong
- P22 (d, e, f) và player: code, unit test, `check: OK`, đã deploy.

## Chưa làm (theo thứ tự)
1. Người dùng thử player trên phim thật: iPad qua Organizr (toàn màn hình hay `Theater`, hộp lý do, hàng nút ở khổ dọc), Windows; câu dừng có cụt tiếng cuối không.
2. Thiết kế (đã đề xuất, chưa duyệt; vẽ wireframe cho người dùng duyệt rồi mới code, thêm phase vào PLAN.md):
   - Trang tập phim xoay quanh player (xem, sửa, giọng) thay cho nhiều tab; History, Context, dịch lại thành action.
   - Theo dõi việc vừa bắt đầu: thanh bước trên trang tập (chuẩn bị, nhận giọng, cần duyệt, dịch, xem lại), danh sách "Đang làm" chung; đổi tên một trong hai `Review`.
3. Player còn thiếu: chạm đúp để tua, đặt người nói khi toàn màn hình, nhớ chế độ phát.
4. Còn lại của P22 ngoài code: đo "dưới 10 quyết định" trên một tập thật.

## Lưu ý cho người nhận
- VM: đĩa `/` 70% (còn 12 GB). Rollback: tag `sha-ba12016`, backup `state.bak-20261231-pre-c53d50a`.
- Mật khẩu console không ở trong repo; đụng homeserver hay xoá image cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
