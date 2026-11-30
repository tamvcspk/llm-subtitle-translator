# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-30
- Từ: Claude Code (CI xanh, seed hai mùa, viết kế hoạch test) → Sang: phiên test (`/web-test`, model nhẹ), rồi phiên nặng đọc kết quả
- Nhánh / worktree: `main`. `origin/main` = `1e21c63` (CI và Docker image xanh). Cục bộ trước 1 commit, **chưa push**: `2cd24b6` (seed Forms Demo hai mùa + test) và commit handoff này. `bash scripts/check` ra `check: OK`.

## Đã xong
- P20b + P20c đóng `[x]`. Đã push: R2 (thẻ Relations theo thứ tự câu chuyện), thu phóng Mùa → Tập, dòng cờ Stale khi dời mốc, UX.md 6.8.
- Seed: `Forms Demo` giờ có 10 tập mùa 1 và 6 tập mùa 2 trong catalog (`FORMS_SEASONS` trong `preview_seed.py`, có test `test_preview_seed.py`), nên ô `Zoom` và `Episode` hiện ở đó. Không có phụ đề, không có pin.
- Kế hoạch test viết xong: `local-state/handoff/TEST-PLAN.md` (fake, 5 kịch bản, status `pending`; kế hoạch cũ ở `archive/TEST-PLAN-2026-11-30-p20bc-deck-timeline-matrix.md`). Bao: zoom Mùa → Tập, dòng cờ Stale khi dời mốc (liệt kê ≤4 tập, rút gọn khi nhiều hơn), thẻ Relations sau khi tách, Arcane Demo (một mùa, không có `Zoom`).

## Việc tiếp theo (theo thứ tự)
1. Push commit cục bộ (`git push origin main`, người dùng tự chạy hoặc cho phép), xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`.
2. Phiên nhẹ gõ `/web-test` (chạy `scripts/preview.ps1 -Reset`; Forms Demo cần seed mới). Xong thì phiên nặng: "đọc kết quả test" (`test-plan` phần B), sửa lỗi hoặc sửa kế hoạch.
3. Chưa thử được: glossary phim (`Demo Movie` không có `unit_id` trong preview, nên cũng không thấy Matrix Grid cho phim), cảm ứng thật, chiều ngang iPad; sheet của Matrix Grid ở 1100 px hiện toàn màn hình (F9 của lần đầu, chưa xác minh là lỗi).
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.
5. Sau khi test xong: chọn phase kế trong PLAN.md.

## Lưu ý cho người nhận
- Dòng cờ Stale chỉ nêu các tập giữa mốc cũ và mốc mới (tính ở máy khách từ trục tập), không nói số cuộc gọi; số của cả nháp vẫn ở thanh đáy. Khi giai đoạn trước không kết thúc đúng chỗ giai đoạn sau bắt đầu (như `Mira ⇄ Kyber` trong seed) thì dời mốc không đổi `until` của giai đoạn trước.
- Seed: `RelationshipEvent.relation` phải thuộc `subcore.memory.RELATIONS`, không thì `Facts.from_dict` bỏ và Timeline không có pin (có test giữ).
- Review (menu trên) giữ `Pending`/`History`; Deck chỉ ở Triage của series.
- Timeline sửa chung một nháp với List/Relations; Save vẫn một route `glossary/bulk`; các `dry_run` là bộ đếm Stale (theo thiết kế).
- Test hay trượt khi máy tải: chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần). `git push` thường bị auto mode chặn.
