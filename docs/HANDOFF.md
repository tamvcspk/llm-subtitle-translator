# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (P20b Deck) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `origin/main` = `c296d2d` (đã push, CI và Docker image xanh). Commit P20b ở trên, **chưa push**. `bash scripts/check` ra `check: OK` trên tree có P20b.

## Đã xong
- Push `129d8ad`, `419b321`, `c296d2d` (người dùng push); CI `46275250048` xanh.
- **P20b — Triage Flashcard Deck** (chỉ Triage của series, `?rtab=`): `components/review/Deck.tsx`, `deckOrder` trong `lib/suggestions.ts`. Thứ tự Characters → Form of address → Terms; nút A/E/R/Space/Z; Skip chỉ là chuyển thẻ trong lượt này, không gọi server; Z hoàn tác accept gần nhất; `Accept all (n)` mở BulkSheet cũ. Chuyển `Deck | List | History`. Unit test trong `SuggestionsTab.test.tsx` (6 test pass).
- Trang Review chung (`/review`) giữ nguyên Pending/History, không có Deck.

## Việc tiếp theo (theo thứ tự)
1. **Push** commit P20b khi người dùng cho phép; xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`.
2. Kịch bản test trình duyệt cho Deck (`test-plan`, "viết kịch bản test"): phím tắt, cảm ứng 48 px, phím khi đang gõ trong ô.
3. **P20c — `Timeline` + `Matrix Grid`** (theo `docs/design/P20-GLOSSARY-WORKSPACE.md` §4.5 và §5).
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Deck chưa hiện "Affected translations" (dry-run) trên từng thẻ như PendingCard; đang để ở Edit/List. Thêm nếu thiết kế yêu cầu.
- Id IMDb chỉ có sau lần sync catalog kế tiếp; trước đó dùng TVDB id trong key. X-ray không tự nạp cast TMDB (chỉ job nạp): D-10.
- Test hay trượt khi máy tải: `Glossary.test.tsx` "keeps what was typed…", vài test timeout 5 s ở `Settings`/`GlossaryDraft`. Chạy `scripts/check` một lần, không chồng.
- Giữ nguyên: `D-09` thẻ không có version, `D-08` Scope X-ray, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (xem CLAUDE.md toàn cục).
