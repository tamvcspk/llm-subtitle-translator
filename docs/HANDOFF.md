# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2027-01-01 (đóng phiên thiết kế P23)
- Từ: Claude Code (thiết kế) → Sang: phiên kế, **bắt đầu code P23a**
- Nhánh: `main`. Đã push đến `c53d50a` (CI, image xanh); sau đó chỉ có commit tài liệu, chưa push. Phiên này không đổi code.
- Production `llm-translator` chạy `sha-c53d50a` (schema 5), `speaker-engine` `sha-6bb6786`.

## Bắt đầu từ đâu
1. Đọc `docs/design/P23-EPISODE-PAGE.md` (mục 5 có file cần sửa, hình dạng API và các bẫy), xem ảnh `docs/design/p23/`.
2. Làm theo checklist `PLAN.md` mục P23: **P23a server → P23a web → deploy khi người dùng bảo → P23b → P23c**.
3. Skill: `implement-phase`, `backend-dev`, `frontend-dev`. SPEC FR-24 và tiêu chí 34; UX 6.11.

## Quyết định (D-34, người dùng chốt)
- Giữ `Activity` trên menu. `Review` = duyệt một tập; `Suggestions` = mọi đề xuất (đổi tên mục menu). Theo dõi việc làm trước trang tập.
- Người dùng dùng cả Windows và iPad; toàn màn hình là cách xem chính; thông báo chỉ cần trong app.

## Còn lại ngoài P23
- Player còn thiếu: chạm đúp để tua, đặt người nói khi toàn màn hình, nhớ chế độ phát.
- P22 ngoài code: đo "dưới 10 quyết định" trên một tập thật.

## Lưu ý cho người nhận
- VM: đĩa `/` 70% (còn 12 GB). Rollback: tag `sha-ba12016`, backup `state.bak-20261231-pre-c53d50a`.
- Mật khẩu console không ở trong repo; đụng homeserver hay xoá image cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
