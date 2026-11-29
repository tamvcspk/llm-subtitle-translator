# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (UX nháp P20 rồi ghi FR-10.6, chỉ sửa docs) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `82c58bf` đã push, CI xanh. Các commit sau nó (handoff, D-09, UX P20, FR-10.6) **đã commit, chưa push**. `bash scripts/check` thoát 0 (`check: OK`, gồm doccheck).

## Đã xong
- **UX nháp P20a theo D-09** (agent `designer`): [UX.md](design/UX.md) v0.26 mục 6.8, [wireframe-v2.md](design/wireframe-v2.md) v2.5 mục 2f; `P20-GLOSSARY-WORKSPACE.md` mục 2–4.0, 6 và `REVIEW-P19-P20.md` dòng 51 khớp D-09.
- **FR cho P20** ([SPEC.md](design/SPEC.md) v0.27): FR-10.6 (10.6.1 route `PUT /api/series/{id}/glossary/bulk`, 10.6.2 `base_version`/409, 10.6.3 hợp nhất ba bên, 10.6.4 `GET …/glossary/scope`, 10.6.5 `source` của lịch sử glossary, 10.6.6 thanh đáy và ba nút khi rời nháp, 10.6.7 timecode Timeline, 10.6.8 Auto-mirror chỉ gợi ý), tiêu chí 28 (a–i), quyết định #34, Non-goals thêm `Solo / audience self-pronoun`. `docs/design/ARCHITECTURE.md` v0.27 mục "Quyết định P20". PLAN.md (dòng review P20 và P20a) cập nhật.

## Việc tiếp theo (theo thứ tự)
1. (Đã duyệt 2026-11-29, không còn việc) Người dùng duyệt 10 điểm mở của designer (kiểm định kỳ 60 s bằng GET glossary đầy đủ; impact tạm dừng khi còn xung đột; tự thử lại Save một lần sau 409; một lựa chọn cho mỗi mục xung đột; thông báo không dính, v.v.), tên route `…/glossary/bulk` (`doc` vắng = giữ glossary, 409 áp cả `dry_run`) và W5/W6 của REVIEW. Không có thay đổi nào cần ghi thêm vào `docs/DECISIONS.md`.
2. Làm P20a (`implement-phase`): route hàng loạt + `base_version`, `source` trong lịch sử glossary (hiện Research auto accept và Triage accept cùng ghi `note = suggestion`), `GET …/glossary/scope` kèm lý do, rồi giao diện (một tab Glossary, thanh đáy dính, hợp nhất ba bên, thẻ xung đột). Unit test đi cùng code (tiêu chí 28a–h): hợp nhất ba bên, vòng đời thông báo, luật khoá Save, 409, `would_stale` hợp tập. Ranh giới xem ARCHITECTURE "Quyết định P20".
3. Push `main` khi người dùng cho phép, rồi `gh run list -R tamvcspk/llm-subtitle-translator` đến khi CI xanh.
4. Open point (không chặn P20): S02E04 #10 "mình à" (Hal → Lois) chấp nhận về xưng hô nhưng không nhất quán với cả series; xử lý ở `speaker`/`addressee` hoặc glossary.
5. Cân nhắc `test-plan` (browser) cho: xoá nhân vật chỉ có Voice, nhãn alias ở Glossary, sửa đề xuất `Mom` ở Review, hộp Bootstrap hai ngôn ngữ.

## Lưu ý cho người nhận
- Giới hạn đã biết của D-09: thẻ nhân vật không có bộ đếm version, nên với thẻ vẫn còn khe hẹp giữa hợp nhất và Save (người lưu sau thắng, UI không báo).
- ARCHITECTURE "Quyết định P20" nêu tên `impact_units`, `mapped_errors`, `draft.ts`, `subcore.translate.scope` theo trí nhớ từ AGENTS.md và SPEC, chưa đối chiếu từng tên với code; kiểm khi vào P20a.
- Container `llm-translator` trên homeserver (`192.168.1.60`) chạy image cũ, không có `build_tmdb_cast` (P19b). Cast TMDB chưa chạy ở production.
- Khoá TMDB và Gemini nằm ở bảng `api_keys` trong `/state/app.db` của container. Chỉ đọc bằng `sqlite3` `mode=ro`, không in giá trị, không ghi vào file commit.
- Hook `rtk` đôi khi chặn Bash ("a hook changed this call's input"): chạy lại đúng input được báo một lần, hoặc dùng Read/Grep/Edit. `rtk proxy <cmd>` khi cần đủ nội dung.
- Vitest cần shell có ổ `C:` viết hoa; `bash scripts/check` chạy được trên máy này.
