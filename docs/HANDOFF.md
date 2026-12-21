# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-21
- Từ: Claude Code (đo chi phí, phân tích lỗi xưng hô, thiết kế P22) → Sang: người dùng / phiên kế
- Nhánh: `main`, commit cục bộ, **chưa push**. Production `llm-translator` chạy `sha-19c7380`; `speaker-engine` `sha-d14a934`.

## Đã xong
- Chi phí thật (Google): 3 tập Malcolm S02E01–E03 khoảng 0,185 USD; tháng 12 đến 21-12 là 4,92 USD. Đã ghi `llm_cost_in_per_mtok = 0.3`, `llm_cost_out_per_mtok = 2.5` vào bảng `settings` của production (ghi thẳng DB qua `docker exec`, không qua console).
- Lỗi còn lại đều là xưng hô: nhóm giọng trộn hai người (S02E02 S1: Malcolm 12 / Reese 12 phiếu), người được nhắc không có mặt.
- P22 (duyệt cạnh hình và tiếng): đề xuất [docs/design/P22-REVIEW-UX.md](design/P22-REVIEW-UX.md), D-16, ADR-20 (**đề xuất**, chờ admin đọc), PLAN mục P22.

## Chưa làm (theo PLAN P22)
1. Admin đọc ADR-20 rồi chuyển "đã chốt" (chú ý: hai làn trong hàng đợi, mount `/cache` mới trong compose).
2. P22-0: SPEC FR mới, sửa FR-11.2.5, UX.md mục 6.10 và 6.5 `[Đổi]`, wireframe.
3. P22a → P22f; mốc phát hành là P22d (Prepare).
4. P21 còn lại (đo engine trên VM, judge O10) làm sau P22.

## Lưu ý cho người nhận
- Mật khẩu console không ở trong repo; đừng đăng nhập thay người dùng. Việc đụng homeserver cần người dùng đồng ý.
- Bản sao DB production còn ở scratchpad của phiên 2026-12-21 (`snap.db`); người dùng tự xoá.
- Bash đi qua rtk: khi hook đổi input, chạy lại đúng input một lần; lệnh ssh nhiều dấu nháy thì ghi script rồi `scp`.
