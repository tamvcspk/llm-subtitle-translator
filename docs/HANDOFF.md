# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-30
- Từ: Claude Code (push xong, viết kịch bản test P20b/P20c) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. Người dùng đã push `05d74b6` lên `origin/main`; CI và Docker image trên `05d74b6` xanh (`gh run list`, 2026-11-30). Sau đó thêm 1 commit cục bộ (seed + handoff), chưa push.

## Đã xong
- **P20b + P20c** đã lên `origin/main`, CI xanh. `PLAN.md` vẫn để P20c `[~]` có chủ đích: còn thu phóng cấp Tập, dòng stale riêng cho từng mốc, `UX.md`, và chưa chạy thử trình duyệt.
- **Kịch bản test trình duyệt** `local-state/handoff/TEST-PLAN.md` (id `2026-11-30-p20bc-deck-timeline-matrix`, mode fake, 8 kịch bản S1-S8: Deck phím/Skip/Undo/gõ chữ/Accept all, Timeline lane + pin + split/move/remove + Save, Matrix Grid ở 1100 px, quét List/Relations/Review/Movie, Forms Demo không pin). Kế hoạch cũ P20a đã chuyển vào `archive/`.
- **Seed:** `apps/server/tests/preview_seed.py` thêm `EVENTS` (3 sự kiện Zed-Vi ≥ 0.8 ở S01E01 cue 3, S01E02 cue 10, S01E03 cue 4, và 1 sự kiện 0.5 ở S01E03 cue 7 không được hiện thành pin). Seed chạy được; chưa chạy `scripts/check` sau khi sửa seed (chỉ file test-helper, CI không import khi `facts=False`).

## Việc tiếp theo (theo thứ tự)
1. Người dùng mở phiên nhẹ (`/model`) gõ `/web-test`; sau đó gõ "đọc kết quả test" ở phiên nặng (`test-plan` phần B).
2. Chưa làm của P20c: thu phóng đến cấp Tập (chỉ Mùa), dòng "Changing boundary flags SxxEyy" riêng cho từng mốc, `docs/design/UX.md` chưa ghi hành vi Timeline/Matrix như đã làm. Xong cùng kết quả test thì đánh P20c `[x]`.
3. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Plan S3 (Accept all) tạo `Zed ⇄ Vi`, `Zed ⇄ Mira` trong glossary; S4-S6 cần chúng. Plan đã nói cách làm tay nếu bỏ S3.
- Timeline sửa chung một nháp với List/Relations; Save vẫn một route `glossary/bulk`. Pin không có timecode ở danh sách (W3); chỉ khi mở một pin mới gọi `?unit_id=`.
- Matrix Grid lấy tối đa 8 nhân vật nhiều cặp nhất; ô nhiều giai đoạn hiện form của giai đoạn cuối + `×n`.
- Deck chưa hiện "Affected translations" trên từng thẻ.
- Test hay trượt khi máy tải (`Glossary.test.tsx`, `Settings`, `GlossaryDraft`): chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần).
- `git push` bị auto mode chặn; người dùng tự push.
