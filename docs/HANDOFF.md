# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (làm mục 1 "Việc tiếp theo": push) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`, trước `origin/main` 3 commit: `129d8ad`, `419b321` (P20a-follow-up, chưa push) và commit handoff này. `bash scripts/check` ra `check: OK` trên `419b321` (10/10 bước).

## Đã xong
- `bash scripts/check` trên `419b321`: server tests, subcore tests, compileall, subcore cli, openapi --check, doccheck, web typecheck/lint/test/build đều ok.
- **Chưa xong: push.** `git push origin main` bị auto mode classifier từ chối (sau khi rtk hook đổi input của lệnh). Chưa push, chưa xem CI.

## Việc tiếp theo (theo thứ tự)
1. **Push** `129d8ad`, `419b321` và commit handoff lên `origin/main` (fast-forward, không force) khi người dùng cho phép. Có thể thêm rule Bash vào settings hoặc push tay. Sau đó xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`.
2. **P20b — `Triage` Flashcard Deck** theo `PLAN.md` và `docs/design/P20-GLOSSARY-WORKSPACE.md`.
3. **P20c — `Timeline` + `Matrix Grid`**.
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Id IMDb chỉ có sau lần sync catalog kế tiếp; trước đó dùng TVDB id trong key. X-ray không tự nạp cast TMDB (chỉ job nạp): giới hạn đã ghi trong D-10.
- Test hay trượt khi máy tải: `Glossary.test.tsx` "keeps what was typed…" và vài test timeout 5 s ở `Settings`/`GlossaryDraft`. Chạy `scripts/check` một lần, không chồng.
- Working tree sạch trước khi ghi handoff.
- Giữ nguyên: `D-09` thẻ không có version, `D-08` Scope X-ray, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (xem CLAUDE.md toàn cục).
