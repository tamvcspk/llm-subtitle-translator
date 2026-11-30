# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-30
- Từ: Claude Code (đọc kết quả test P20b/P20c và sửa lỗi) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `origin/main` = `05d74b6` (CI xanh). Cục bộ có `e76eecd` (seed) và một commit sửa lỗi sau đó, **chưa push**. `bash scripts/check` ra `check: OK` trên tree có các sửa này.

## Đã xong
- Đọc kết quả test (`local-state/handoff/TEST-PLAN.md`, commit `e76eecd`, S1-S3, S6, S8 PASS; S4, S5-pin, S7 FAIL) và phân loại:
  - F1 (không có pin): lỗi seed, không phải app. `relation` phải là một từ trong `subcore.memory.RELATIONS` (`friend`, `romantic`, `rival`...); `Facts.from_dict` bỏ từ khác. Đã sửa seed + `tests/test_preview_seed.py`.
  - F2 (Review không có Deck): đúng thiết kế (Review giữ `Pending`/`History`, Deck chỉ ở Triage của series); lỗi nằm ở kế hoạch test và một comment trong `Deck.tsx`. Đã sửa cả hai.
  - F3: `beforeStory` (lib/timeline.ts) từ chối Split/Move ở hoặc trước tập đầu (kể cả `S00E01`). F6: Enter trong ô vị trí = bấm nút; sau Split/Move tiêu điểm về tên lane.
  - F4: `forgetUndo` ở `Review.tsx` gỡ nút Undo của thông báo cũ khi thẻ được quyết định lại. F5: `EditSheet` liệt kê các giai đoạn sau giai đoạn đầu (`Later stages`).
  - Không phải lỗi: F7 (stage 2 của Mira ⇄ Kyber không có `until`, tách ở S01E10 là bình thường), F8 (các dry-run là đếm Stale, theo thiết kế), F9 (`Delete` cho lane một giai đoạn, `↔` và `⇄` — chưa thống nhất, không chặn).
- Test mới: `timeline.test.ts` (beforeStory), `GlossaryTimeline.test.tsx` (S00E01, Enter, tiêu điểm), `Review.test.tsx` (Undo cũ, Later stages), `test_preview_seed.py`. CHANGELOG đã ghi.

## Việc tiếp theo (theo thứ tự)
1. Push khi người dùng cho phép; xem CI (`gh run list -R tamvcspk/llm-subtitle-translator -L 3`).
2. Chạy lại kịch bản test: phiên nhẹ gõ `/web-test` (plan đã đặt `pending`, ghi rõ "Rerun: S4, S5, S7"). Sau đó "đọc kết quả test"; nếu pin hiện đủ ba cái và S5 đạt thì đánh P20c `[x]` trong PLAN.md.
3. Chưa làm của P20c: thu phóng đến cấp Tập (chỉ Mùa), dòng "Changing boundary flags SxxEyy" riêng cho từng mốc, `docs/design/UX.md` chưa ghi hành vi Timeline/Matrix như đã làm.
4. Chưa thử: sheet của Matrix Grid ở 1100 px hiện toàn màn hình thay vì sheet dưới (ghi ở F9, chưa xác minh); glossary của Movie không mở được trong preview (`Demo Movie` không có `unit_id`).
5. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Seed: khi thêm `RelationshipEvent` vào seed, dùng đúng từ trong `RELATIONS`, không thì Timeline không có pin (có test giữ).
- Timeline sửa chung một nháp với List/Relations; Save vẫn một route `glossary/bulk`. Pin chỉ có timecode khi mở một pin (`?unit_id=`).
- Test hay trượt khi máy tải: chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần). `git push` thường bị auto mode chặn; người dùng tự push.
