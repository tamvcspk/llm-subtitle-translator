# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (review P20a, sửa 4 điểm, commit **chưa push**) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`, trước `origin/main` 2 commit (code P20a-follow-up, handoff). `bash scripts/check` ra `check: OK` trên commit code.

## Đã xong (sau review P20a)
- **Save tự bắn lại sau xung đột** (`OwnerGlossary.tsx`): sau 409 và hợp nhất ra xung đột, chọn xong không còn Save tự gửi (FR-10.6.2). Có test.
- **`delete_cards` được cắt khoảng trắng** trước khi đếm và xoá (`style_service.save_owner_bulk`). Có test.
- **F1 đóng:** cặp mới ở Relations chưa có chiều nào ở lại trong nháp, không bị đếm/gửi (`sendableDoc`, `unfinishedAddresses` trong `lib/glossary.ts`); Save và `Save & open Triage` tắt kèm lý do.
- **Job và Scope X-ray cùng nguồn id** (D-10): `catalog_items.imdb_id` (migration 18), một hàm `_find_tv_id` (TVDB rồi IMDb) cho job và `cached_cast`, job lấy id từ catalog trước khi hỏi Bazarr. `GET …/glossary/scope` có thêm `tmdb_cast` (`cached|partial|not_cached|no_id|no_key|""`), giao diện nói khi cast TMDB chưa nạp.

## Việc tiếp theo (theo thứ tự)
1. **Push** hai commit lên `main` khi người dùng bảo (nhớ `gh -R tamvcspk/llm-subtitle-translator`), xem CI xanh.
2. **P20b — `Triage` Flashcard Deck** theo `PLAN.md` và `docs/design/P20-GLOSSARY-WORKSPACE.md`.
3. **P20c — `Timeline` + `Matrix Grid`**.
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Id IMDb chỉ có sau lần sync catalog kế tiếp; trước đó dùng TVDB id trong key và dòng series của Bazarr như cũ. X-ray không bao giờ tự nạp cast TMDB (chỉ job nạp): đó là giới hạn đã ghi trong D-10, không phải lỗi.
- Test hay trượt khi máy tải: `Glossary.test.tsx` "keeps what was typed…" (đã đổi sang `waitFor`, chưa chứng minh hết trượt) và vài test timeout 5 s ở `Settings`/`GlossaryDraft` khi chạy hai lần `check` song song. Chạy `scripts/check` một lần, không chồng.
- Giữ nguyên: `D-09` thẻ không có version, `D-08` Scope X-ray, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (xem CLAUDE.md toàn cục).
