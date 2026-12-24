# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-24
- Từ: Claude Code (P22c2) → Sang: người dùng / phiên kế
- Nhánh: `main` (`6bb6786`, CI và hai image xanh). Production `llm-translator` và `speaker-engine` chạy `sha-6bb6786` từ 2026-12-24.

## Đã xong
- P22c2 (FR-23.8, ADR-21, D-26): đặt tên câu theo giọng từ các câu admin xác nhận; preview, Apply, Undo; schema 2.
- Thử trên trình duyệt với dữ liệu fake: đạt. Deploy: `/login` 200, engine `ready`.

## Chưa làm
1. Thử trên production: `Find voices again` cho một tập, vector pyannote thật, chỉnh ngưỡng khớp (hiện là số đoán).
2. Safari iPad trong Organizr; phần B–D của `VM-TEST-PLAN.md`; các số đo P22b trên VM.
3. P22d → P22f; mốc phát hành là P22d.

## Lưu ý cho người nhận
- Đĩa `/` của VM còn 2,8 GB, trong khi trần cache media là 5 GB: cần dọn image cũ (hỏi người dùng trước).
- Mật khẩu console không ở trong repo; việc đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
