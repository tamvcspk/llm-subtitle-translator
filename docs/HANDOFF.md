# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-30
- Từ: Claude Code (push P20c, sửa R2) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `origin/main` = `c11c003` (người dùng đã push; CI và Docker image của lần push này đang chạy lúc viết, chưa xem kết quả). Cục bộ trước 1 commit **chưa push**: sửa R2 + handoff này. `bash scripts/check` ra `check: OK` trên tree có commit này.

## Đã xong
- P20b + P20c đóng `[x]` trong PLAN.md (lần chạy trình duyệt đã sửa 5 lỗi ở `d6cabc0`).
- R2 xong: `pairsOf` ([relations.ts](../apps/web/src/lib/relations.ts)) giữ thứ tự đối tác theo glossary, còn các stage của một đối tác sắp theo `comparePosition(from)` (rồi theo chỉ số). Thẻ Relations › Cards và Matrix Grid dùng chung hàm này. Có test mới trong `relations.test.ts`. Chưa nhìn lại trên trình duyệt (cửa sổ của thẻ không sửa được ngay trên thẻ, nên thẻ không nhảy chỗ khi gõ).

## Việc tiếp theo (theo thứ tự)
1. Push commit R2 (`git push origin main`, người dùng tự chạy hoặc cho phép), xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3` (xem cả lần chạy của `c11c003`).
2. Chưa làm của P20c: thu phóng đến cấp Tập (chỉ Mùa), dòng "Changing boundary flags SxxEyy" riêng cho từng mốc, `docs/design/UX.md` chưa ghi hành vi Timeline/Matrix như đã làm.
3. Chưa thử được: glossary phim (`Demo Movie` không có `unit_id` trong preview, nên cũng không thấy Matrix Grid cho phim), cảm ứng thật, chiều ngang iPad; sheet của Matrix Grid ở 1100 px hiện toàn màn hình (F9 của lần đầu, chưa xác minh là lỗi).
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Seed: `RelationshipEvent.relation` phải thuộc `subcore.memory.RELATIONS`, không thì `Facts.from_dict` bỏ và Timeline không có pin (có test `test_preview_seed.py` giữ).
- Review (menu trên) giữ `Pending`/`History`; Deck chỉ ở Triage của series.
- Timeline sửa chung một nháp với List/Relations; Save vẫn một route `glossary/bulk`; các `dry_run` là bộ đếm Stale (theo thiết kế).
- Test hay trượt khi máy tải: chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần). `git push` thường bị auto mode chặn.
- Kế hoạch test đã đạt nằm ở `local-state/handoff/TEST-PLAN.md` (git-ignored); chuyển vào `archive/` trước khi viết kế hoạch mới.
