# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-11-29
- Từ: Antigravity (đã push `main`, CI xanh, đóng P20a `[x]`) → Sang: phiên kế tiếp
- Nhánh / worktree: `main` (`d445a43` đã push lên `origin/main`, CI `46252502049` và Docker `46252502045` đều `success`).

## Đã xong
- **P20a đóng `[x]`** trong `PLAN.md` sau khi:
  - Browser test (`local-state/handoff/TEST-PLAN.md`, Edge 820×1180, mode fake): 7 PASS (S1–S6, S8) / 1 NOT TRIED (S7 phim lẻ chưa có `unit_id` trong seed; có `MovieGlossary.test.tsx`).
  - Push `main` (`82c58bf..d445a43`) và CI xanh: `CI` (`46252502049`, `success`), `Docker image` (`46252502045`, `success`).

## Việc tiếp theo (theo thứ tự)
1. **P20b — `Triage` Flashcard Deck** theo `PLAN.md` và `docs/design/P20-GLOSSARY-WORKSPACE.md`: nâng `Triage` thành chế độ Flashcard ưu tiên *Characters → Address → Terms*, 4 nút ngón cái ≥ 48 px + phím tắt `A/E/R/Space/Z`, chuyển đổi `Deck | List | History` và `Accept all`.
2. **P20c — `Timeline` Swimlane & Landscape `Matrix Grid`**: `GET …/memory/events`, `3. Timeline`, chế độ `Matrix Grid` ≥ 1024 px.
3. **Finding F1 [ux] (từ P20a browser test, không chặn):** Trong Relations, bấm `Add partner` tạo cặp mới chưa có `a_to_b`/`b_to_a` khiến `dry_run: true` gửi `PUT .../glossary/bulk` bị server trả `400` cho tới khi nhập ít nhất một chiều.
4. Open point (không chặn): S02E04 #10 "mình à" (Hal → Lois) về `speaker`/`addressee` hoặc glossary.

## Lưu ý cho người nhận
- Preview server có thể vẫn đang chạy nền ở `http://127.0.0.1:6790`; ảnh chụp P20a ở `local-state/pw/`.
- Lưu ý kỹ thuật (`D-09` thẻ không có version, `D-08` Scope X-ray, `rtk`/Vitest ổ `C:` viết hoa) giữ nguyên như trước.
