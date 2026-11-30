# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-30
- Từ: Claude Code (đọc kết quả chạy lại, đóng P20c) → Sang: phiên kế tiếp
- Nhánh / worktree: `main`. `origin/main` = `05d74b6` (CI xanh). Cục bộ trước 3 commit, **chưa push**: `e76eecd` (seed pin), `d6cabc0` (sửa lỗi sau lần chạy trình duyệt đầu), và commit đóng P20c này. `bash scripts/check` ra `check: OK` trên tree có commit này.

## Đã xong
- **P20b + P20c đóng `[x]` trong PLAN.md.** Lần chạy trình duyệt đầu (fake, `e76eecd`) tìm 5 lỗi thật, đã sửa ở `d6cabc0`; chạy lại S4, S5, S7 và hai kiểm tra mới (S1, S2) trên `d6cabc0`: đều đạt, console 0 lỗi, 0 cảnh báo. Pin hiện đủ ba cái, không có pin cue 7.
- Lần chạy lại ghi 3 điều không phải lỗi: R1 (pin S01E02 hiện `professional`, kế hoạch cũ ghi `allies`: chỉ khác chữ trong kế hoạch), R3 (Enter ở `S01E03` bị từ chối vì đã có stage bắt đầu ở đó: đúng, Enter hoạt động với `S01E03 00:00:07` và tiêu điểm về tên lane).
- R2 chưa sửa (xem dưới).

## Việc tiếp theo (theo thứ tự)
1. **Push** (`git push origin main`, người dùng tự chạy hoặc cho phép), xem CI: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`.
2. R2 [ux nhỏ]: thẻ trong Relations › Cards liệt kê các stage của một cặp theo thứ tự lưu, không theo thứ tự câu chuyện (Timeline và List thì đúng). Sau khi lưu một stage chen giữa, thẻ hiện `until S01E02`, `from S01E03`, `from S01E02 until S01E03`. Cân nhắc sắp theo `comparePosition(from)` trong `RelationsView`/`pairsOf`.
3. Chưa làm của P20c: thu phóng đến cấp Tập (chỉ Mùa), dòng "Changing boundary flags SxxEyy" riêng cho từng mốc, `docs/design/UX.md` chưa ghi hành vi Timeline/Matrix như đã làm.
4. Chưa thử được: glossary phim (`Demo Movie` không có `unit_id` trong preview, nên cũng không thấy Matrix Grid cho phim), cảm ứng thật, chiều ngang iPad; sheet của Matrix Grid ở 1100 px hiện toàn màn hình (F9 của lần đầu, chưa xác minh là lỗi).
5. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Seed: `RelationshipEvent.relation` phải thuộc `subcore.memory.RELATIONS`, không thì `Facts.from_dict` bỏ và Timeline không có pin (có test `test_preview_seed.py` giữ).
- Review (menu trên) giữ `Pending`/`History`; Deck chỉ ở Triage của series. Kế hoạch test cũ ghi sai chỗ này.
- Timeline sửa chung một nháp với List/Relations; Save vẫn một route `glossary/bulk`; các `dry_run` là bộ đếm Stale (theo thiết kế).
- Test hay trượt khi máy tải: chạy `scripts/check` một lần, không chồng. Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần). `git push` thường bị auto mode chặn.
- Kế hoạch test đã đạt nằm ở `local-state/handoff/TEST-PLAN.md` (git-ignored); chuyển vào `archive/` trước khi viết kế hoạch mới.
