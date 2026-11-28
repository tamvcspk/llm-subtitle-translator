# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (chốt W1–W3 của P20, chỉ sửa docs) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `82c58bf` đã push và CI xanh (`46167198828`). `ee86bb2` (handoff cũ) và commit chốt W1–W3 **chưa push**. Cây làm việc sạch sau commit. Chưa chạy `scripts/check` vì chỉ đổi docs; `doccheck` pass.

## Đã xong
- **D-09 ([docs/DECISIONS.md](DECISIONS.md)) chốt W1–W3 của P20:** (W1) thêm route lưu hàng loạt (glossary + `cards[]` + `delete_cards[]`, một transaction, `dry_run` hợp tập stale), nên P20a có đổi API. (W2) không bắt người dùng tải lại: nháp giữ `base`, khi glossary đổi thì hợp nhất ba bên ở client theo khoá từng mục (Term `source`, Character `name`, AddressRule `(a,b,start)`, thẻ `name`); không đụng nhau thì tự làm mới và giữ thay đổi của người dùng; đụng nhau thì thẻ `Keep mine`/`Take theirs`. **Còn xung đột thì không Save được**, bất kể nguồn (auto accept, Triage, tab khác, chính người dùng). Route hàng loạt có `base_version` + 409, client bắt 409 và hợp nhất lại trong im lặng. (W3) Timeline hiện timecode, đọc SRT chỉ của tập có pin, cache theo mtime.
- Cập nhật: PLAN.md (dòng review P20), `docs/design/REVIEW-P19-P20.md`, `docs/design/P20-GLOSSARY-WORKSPACE.md` (mục 3).

## Việc tiếp theo (theo thứ tự)
1. Giao agent `designer` vẽ vào UX.md và `wireframe-v2.md`: thông báo "đã làm mới", thẻ xung đột, và nháp đủ thông tin trong một phiên (Scope X-ray, số đề xuất đang chờ, dòng impact nằm ngay trong nháp để không phải rời nháp). Wireframe 4.0 của P20 cần sửa cho khớp.
2. Ghi FR trong SPEC.md (route hàng loạt, `base_version`/409, hợp nhất, Timeline), rồi mới làm P20a. Unit test đi cùng code, gồm test hợp nhất ba bên và 409.
3. Push `main` khi người dùng cho phép, rồi `gh run list -R tamvcspk/llm-subtitle-translator` đến khi CI xanh.
4. Open point (không chặn P20): S02E04 #10 "mình à" (Hal → Lois) chấp nhận về xưng hô nhưng không nhất quán với cả series; xử lý ở `speaker`/`addressee` hoặc glossary.
5. Cân nhắc `test-plan` (browser) cho: xoá nhân vật chỉ có Voice, nhãn alias ở Glossary, sửa đề xuất `Mom` ở Review, hộp Bootstrap hai ngôn ngữ.

## Lưu ý cho người nhận
- Giới hạn đã biết của D-09: thẻ nhân vật không có bộ đếm version, nên với thẻ vẫn còn khe hẹp giữa hợp nhất và Save (người lưu sau thắng).
- Container `llm-translator` trên homeserver (`192.168.1.60`) chạy image cũ, không có `build_tmdb_cast` (P19b). Cast TMDB chưa chạy ở production.
- Khoá TMDB và Gemini nằm ở bảng `api_keys` trong `/state/app.db` của container. Chỉ đọc bằng `sqlite3` `mode=ro`, không in giá trị, không ghi vào file commit.
- Hook `rtk` đôi khi chặn Bash ("a hook changed this call's input"): chạy lại đúng input được báo một lần, hoặc dùng Read/Grep/Edit. `rtk proxy <cmd>` khi cần đủ nội dung.
- Vitest cần shell có ổ `C:` viết hoa; `bash scripts/check` chạy được trên máy này.
