# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-01
- Từ: Claude Code (đọc kết quả test P20c đợt 3, sửa seed, push) → Sang: người dùng chọn việc kế
- Nhánh / worktree: `main` = `origin/main` = `03dea54` (cộng commit handoff này). CI xanh trên `03dea54` (run `46663130627`); workflow Docker image còn chạy lúc ghi. `bash scripts/check` ra `check: OK`.

## Đã xong
- Kịch bản test của P20c đợt 3 (`local-state/handoff/TEST-PLAN.md`, fake, 5 kịch bản) đạt 5/5. Lần 1 S5 trượt vì seed: pin gắn vào cặp `Zed ⇄ Vi`, mà glossary Arcane Demo chỉ có `Kyber ⇄ Zed` (`Zed ⇄ Vi` ở đó là đề xuất chờ duyệt, các test P18 dựa vào đó). Sửa: `EVENTS` trong `preview_seed.py` giờ ở cặp `Kyber ⇄ Zed`, kèm `test_preview_seed.PreviewSeedPinsTests` (mọi cặp có pin phải có làn). Lần 2 S5 đạt.
- Plan test lưu ở `local-state/handoff/TEST-PLAN.md` (status `done`); chưa lưu vào `archive/`.
- PLAN.md: hàng P20 đã ghi P20a–c xong, `[~]` vì còn các mục chưa thử (dưới).

## Việc tiếp theo (người dùng chọn)
1. Xem Docker image: `gh run list -R tamvcspk/llm-subtitle-translator -L 3`.
2. Quyết định đóng P20 `[x]` hay còn gì: phần review thiết kế (`[~]` ở đầu mục P20 trong PLAN.md) và các mục chưa thử.
3. Chưa thử được: glossary phim (`Demo Movie` không có `unit_id` trong preview, nên cũng không có Matrix Grid cho phim), cảm ứng thật, chiều ngang iPad; sheet Matrix Grid ở 1100 px hiện toàn màn hình (chưa xác minh là lỗi; code là `Drawer` dưới, `size="auto"`, `MatrixGrid.tsx:89`).
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.
5. Trong PLAN.md chưa có phase kế sau P20; chọn phase hoặc việc treo (`Việc treo của P8..P12`, P15f còn `[ ]` chờ tick).

## Lưu ý cho người nhận
- Pin chỉ hiện trong làn của cặp mà glossary có luật; seed phải giữ điều đó (có test).
- Dòng cờ Stale chỉ nêu các tập giữa mốc cũ và mốc mới (tính ở máy khách); khi giai đoạn trước không kết thúc đúng chỗ giai đoạn sau bắt đầu thì dời mốc không đổi `until` của giai đoạn trước.
- `RelationshipEvent.relation` phải thuộc `subcore.memory.RELATIONS`, không thì pin biến mất (có test giữ).
- Save lưu thử (`dry_run`) là `PUT /api/series/{id}/glossary/bulk`, không phải POST.
- Giữ nguyên: `D-09`, `D-08`, Vitest cần ổ `C:` viết hoa, `rtk` đổi lệnh Bash (lỗi "a hook changed this call's input": chạy lại đúng input một lần). Chạy `scripts/check` một lần, không chồng.
