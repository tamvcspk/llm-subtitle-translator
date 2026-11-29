# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Claude Code (review P20b + P20c) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `origin/main` = `c296d2d`. Các commit sau **chưa push**: P20b (`3e09e35`), sửa review P20b (`1d336e4`), P20c (commit cuối). `bash scripts/check` ra `check: OK` trên tree có P20c.

## Đã xong
- **Review P20b:** sửa phím giữ (`event.repeat`), `Z` sau thẻ cuối (có thêm nút Undo ở deck trống), `Space` trên nút đang focus, số `Accept all` lấy từ summary, ẩn thẻ sau bulk. Test trong `SuggestionsTab.test.tsx`.
- **P20c:** `GET /api/series/{id}/memory/events[?unit_id=]` (`MemoryService.story_events`, `EVENT_CONFIDENCE=0.8`, không `unit_id` thì chỉ cue, có thì đọc SRT một tập + cache mtime, W3/D-09); `TimelineView.tsx` + `lib/timeline.ts` (làn giai đoạn, `Split stage`, `Move boundary…`, `Remove stage`, pin `📍`); `MatrixGrid.tsx` (≥ 1024 px, trong Relations); `PairEditor.tsx` tách từ Relations. Test: `GlossaryTimeline.test.tsx`, `timeline.test.ts`, `SeriesEventsTests` (test_story_memory), `test_answer_contract`.
- `docs/API.md`, `docs/openapi.json`, `schema.gen.ts`, `CHANGELOG.md`, `PLAN.md` (P20c đánh `[~]`) đã cập nhật.

## Việc tiếp theo (theo thứ tự)
1. **Push** khi người dùng cho phép (`git push origin main`), xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`; CI xanh thì đánh P20c `[x]` trong PLAN.md.
2. Kịch bản test trình duyệt cho Deck, Timeline và Matrix Grid (`test-plan`, "viết kịch bản test"): phím tắt, cảm ứng 48 px, Matrix Grid ở 1024 px, pin mở thời gian.
3. Chưa làm của P20c: thu phóng đến cấp Tập (chỉ Mùa), dòng "Changing boundary flags SxxEyy" riêng cho từng mốc (thanh đáy đếm chung nháp), `docs/design/UX.md` chưa ghi hành vi Timeline/Matrix như đã làm.
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Timeline sửa chung một nháp với List/Relations: `Split` thêm rule cuối `address_rules`, `Remove stage` nối cửa sổ lân cận; Save vẫn một route `glossary/bulk`.
- Pin không chứa timecode ở danh sách (W3); chỉ khi mở một pin mới gọi `?unit_id=`. Pin tách theo `position` (`S01E06 00:32:10`) hoặc đầu tập.
- Matrix Grid lấy tối đa 8 nhân vật nhiều cặp nhất; ô có nhiều giai đoạn hiện form của giai đoạn cuối + `×n`.
- Deck chưa hiện "Affected translations" trên từng thẻ. `gone` của Review không bao giờ được dọn trong một lần xem (hiếm).
- Test hay trượt khi máy tải (`Glossary.test.tsx`, `Settings`, `GlossaryDraft`): chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash.
