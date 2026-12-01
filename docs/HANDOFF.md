# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-02
- Từ: Claude Code (review code P20c, sửa, chạy lại trình duyệt) → Sang: người dùng chọn việc kế
- Nhánh / worktree: `main`, commit review nằm trên `b90082a`, **chưa push**. `bash scripts/check` ra `check: OK` trước commit.

## Đã xong
- Review P20c (phần chưa review của P20): sửa 5 điểm lớn và vài điểm nhỏ. Zoom Mùa → Tập có cả khi series một mùa; ghi chú dời mốc nói "changes the forms in …, those already translated are flagged Stale" (không hứa mọi tập bị Stale); giờ của pin chỉ có khi `source_sha256` của facts còn khớp file nguồn (`story_events`), có `.mmm` khi cue lệch giây; lỗi đọc giờ có câu riêng; `axisOf` bỏ nhãn trùng; tên nút pin chứa chữ hiển thị.
- Từ chạy trình duyệt (fake, 2 đợt): ghi chú dời mốc mất khi Discard (nhớ vị trí mốc, `TimelineView.tsx`); nút xoá lane một giai đoạn tên `Delete the only stage of …`; pin đóng rồi mở lại không gọi lại server (`staleTime` 5 phút cho query theo tập, `memory.ts`); `×` của panel pin và ghi chú rộng 44 px (`CLOSE_44`).
- Plan test `local-state/handoff/TEST-PLAN.md` (đợt 2): S1–S4 đạt. Các bản trước ở `archive/`.

## Chưa làm / chưa chạy lại
1. Vùng chạm `×` 44 px chưa đo lại trên trình duyệt (chỉ có typecheck và Vitest). Chạy `-Reset -Rebuild`, mở Arcane Demo > Timeline > mở một pin, đo nút `Close pin` (820 và 390 px).
2. Commit review chưa push; CI chưa chạy trên nó. Push khi người dùng nói.
3. Các `Alert` khác có `×` 20 px (`Review.tsx` 236/248, `unit/Subtitles.tsx` 192) cùng lỗi vùng chạm, ngoài phạm vi P20c; để quyết định riêng.
4. Giữ từ trước: glossary phim chưa thử (preview không có `unit_id` cho `Demo Movie`), cảm ứng thật và iPad ngang, sheet Matrix Grid ở 1100 px; open point S02E04 #10 "mình à"; chưa có phase kế sau P20 trong PLAN.md (P15f còn `[ ]`).
5. Ảnh `s1-start.png` ở gốc repo (do session test) cần người dùng xoá nếu còn; Docker image chưa xem.

## Lưu ý cho người nhận
- Ghi chú dời mốc phía client nêu cả tập catalog chưa dịch; số Stale thật là số ở thanh dưới (`dry_run`).
- `RelationshipEvent.relation` phải thuộc `subcore.memory.RELATIONS`; pin chỉ hiện ở lane của cặp mà glossary có luật.
- Save thử (`dry_run`) là `PUT /api/series/{id}/glossary/bulk`. Giữ: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (chạy lại đúng input một lần). Chạy `scripts/check` một lần, không chồng; `test_console_login` có thể lệch 1 giây khi máy bận (chạy lại riêng thì qua).
