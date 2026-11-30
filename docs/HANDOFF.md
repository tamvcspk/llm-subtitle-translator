# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-30
- Từ: Claude Code (CI xanh, đóng các mục còn lại của P20c) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `origin/main` = `5a3a951` (R2), CI và Docker image của `5a3a951` xanh. Cục bộ trước 1 commit, **chưa push**: thu phóng Tập, dòng cờ Stale khi dời mốc, UX.md, PLAN.md, handoff này. `bash scripts/check` ra `check: OK` trên tree có commit này.

## Đã xong
- P20b + P20c đóng `[x]`; R2 (thẻ Relations theo thứ tự câu chuyện) đã push.
- Mới (chưa push): Timeline có ô `Episode` sau khi chọn mùa (`segmentsOf(..., episode)`, `episodesOf`); dời mốc để lại dòng "Moving the start of stage N from X to Y flags … Stale when you save" (`flaggedByMove` trong [timeline.ts](../apps/web/src/lib/timeline.ts), tính từ trục tập của catalog, không gọi server; mất khi làm thao tác khác trong làn). `docs/design/UX.md` 6.8 ghi hành vi Timeline và Matrix Grid như đã làm. Test: `timeline.test.ts`, `GlossaryTimeline.test.tsx`.
- **Chưa nhìn trên trình duyệt:** ô `Episode` (cần preview có ≥ 2 mùa; seed hiện một mùa nên ô `Zoom` không hiện) và dòng cờ Stale. Dòng này không nói "0 calls" như bản vẽ: số cuộc gọi vẫn là số của thanh đáy.

## Việc tiếp theo (theo thứ tự)
1. Push commit này (`git push origin main`, người dùng tự chạy hoặc cho phép), xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`.
2. Nếu muốn thử trình duyệt: thêm mùa 2 vào seed preview (`apps/server/tests/preview_seed.py`) rồi viết kế hoạch bằng `test-plan` (zoom Mùa → Tập, dời mốc thấy dòng cờ, ghim không đổi).
3. Chưa thử được: glossary phim (`Demo Movie` không có `unit_id` trong preview, nên cũng không thấy Matrix Grid cho phim), cảm ứng thật, chiều ngang iPad; sheet của Matrix Grid ở 1100 px hiện toàn màn hình (F9 của lần đầu, chưa xác minh là lỗi).
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.
5. Các góc nhìn của P20 đã xong; xem PLAN.md để chọn phase kế trước khi bắt đầu.

## Lưu ý cho người nhận
- Seed: `RelationshipEvent.relation` phải thuộc `subcore.memory.RELATIONS`, không thì `Facts.from_dict` bỏ và Timeline không có pin (có test `test_preview_seed.py` giữ).
- Review (menu trên) giữ `Pending`/`History`; Deck chỉ ở Triage của series.
- Timeline sửa chung một nháp với List/Relations; Save vẫn một route `glossary/bulk`; các `dry_run` là bộ đếm Stale (theo thiết kế).
- Test hay trượt khi máy tải: chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần). `git push` thường bị auto mode chặn.
- Kế hoạch test đã đạt nằm ở `local-state/handoff/TEST-PLAN.md` (git-ignored); chuyển vào `archive/` trước khi viết kế hoạch mới.
