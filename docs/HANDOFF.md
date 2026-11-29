# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (P20a xong về code) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. Toàn bộ P20a **chưa commit, chưa push**. `bash scripts/check` thoát 0 (`check: OK`, gồm web typecheck/lint/test/build).

## Đã xong (P20a, chờ CI và test trình duyệt mới đóng `[x]`)
- **Server:** `PUT …/glossary/bulk` (series và movie; `base_version`/409 trong transaction; `cards[]`, `delete_cards[]`; một số `would_stale`), `source` trong lịch sử glossary, `GET …/glossary/scope` (`StyleService.glossary_scope`, `scope.explain_rules`, `StoryMemory.stored_cast`, `Metadata.cached_cast`).
- **Web:** một tab `Glossary` (`?view=list|relations|triage`, `?section=characters|terms|address`, `?scope=S02E04`), một nháp gồm glossary và thẻ trong `components/OwnerGlossary.tsx`; views ở `components/glossary/` (`ListView`, `CharactersSection`, `RelationsView`, `rows`); `lib/glossaryMerge.ts` (hợp nhất ba bên cho glossary và thẻ, `differences`, `cardChanges`), `lib/relations.ts`, `lib/scope.ts`; `ScopeBar.tsx`; hộp ba nút khi rời nháp sang Triage; tự gửi lại Save một lần sau 409; phim lẻ có List và Relations. `Characters.tsx` và `SuggestionsTab.tsx` đã xoá, `/characters` và `/suggestions` redirect.
- Test: `GlossaryDraft.test.tsx`, `GlossaryWorkspace.test.tsx`, `Glossary.test.tsx`, `glossaryMerge.test.ts`, `relations.test.ts`, `scope.test.ts`, `test_glossary_workspace.py`, `test_answer_contract.py`. Docs: API, ARCHITECTURE, CONTEXT, CHANGELOG, PLAN, UX (ghi chú "Đã cài"), `openapi.json`, `schema.gen.ts`.

## Việc tiếp theo (theo thứ tự)
1. Chạy `test-plan` (browser, web-test) cho P20a: đổi glossary từ tab khác khi nháp mở (dải + thẻ xung đột + Undo), sửa nhân vật rồi Save một lần, Relations (preset, Auto-mirror, thêm cặp), Scope X-ray và làm mờ, hộp ba nút, redirect bookmark cũ, phim lẻ. Sửa lỗi nếu có.
2. Push `main` khi người dùng cho phép, `gh run list -R tamvcspk/llm-subtitle-translator` đến khi CI xanh, rồi đóng P20a `[x]` trong PLAN.md.
3. P20b (Triage Flashcard) theo PLAN.md: nâng `Triage` thành Flashcard; P20c (Timeline, Matrix Grid, `GET …/memory/events`) sau đó.
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Khác bản vẽ (đã ghi ở UX.md): List chia ba phần theo `?section=` thay vì một danh sách lọc; `Auto-mirror` điền ngay vào ô trống kèm dòng "Suggested" (không xem trước); badge `New/Edited` hiện cả khi chưa chọn Scope; khoá hợp nhất Term theo `source` + thứ tự lần xuất hiện, AddressRule theo cặp không thứ tự + `from`. `Matrix Grid` và `Timeline` là P20c.
- Thẻ nhân vật không có bộ đếm version (giới hạn D-09): ghi nền vào thẻ chỉ bị phát hiện khi so lúc hợp nhất. Trigger hợp nhất là `version` của glossary đổi hoặc thẻ trên server khác `base.cards`.
- Scope X-ray đọc glossary đã lưu, cast từ facts và cache TMDB (`tvdb-<id>`); memory tắt thì `scope_known: false` (D-08).
- Container `llm-translator` trên homeserver chạy image cũ (không có P19b, P20a). Khoá TMDB và Gemini ở `api_keys` trong `/state/app.db`: chỉ đọc `mode=ro`, không in giá trị.
- Hook `rtk` đôi khi chặn Bash: chạy lại đúng input được báo một lần, hoặc dùng Read/Grep/Edit. Heredoc python nhiều dấu nháy và `\0` hỏng dưới rtk (sinh byte NUL): ghi script vào scratchpad rồi chạy. Vitest cần shell có ổ `C:` viết hoa; test chờ chuyển trang dùng `waitFor` (`findByRole` trả ngay khi phần tử đã có).
