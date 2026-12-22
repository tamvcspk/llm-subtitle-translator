# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-22
- Từ: Claude Code (P22-0, P22a, P22b, P22c) → Sang: người dùng / phiên kế
- Nhánh: `main` (`8e1aefd`, CI và hai image xanh). Production `llm-translator` và `speaker-engine` chạy `sha-8e1aefd` từ 2026-12-22.

## Đã xong
- Tài liệu P22: SPEC FR-23 + tiêu chí 30, UX 6.10, wireframe 3a, D-17.
- P22a: Edit mode + lưu một lần (`base_sha256`, 409), picker thay ô gõ thời gian/vị trí, segmented control, tìm cast.
- P22b (ADR-20 đã chốt, D-18): job `media`, làn CPU, ffmpeg mặc định, `/cache`, route Range, ảnh mặt từ engine.
- P22c: thẻ "Who is this voice?" (`Not sure`, tách theo câu, `speaker_cue_names`, `speaker_cue_names`). Schema gộp thành baseline 1 (D-19). Test plan: `local-state/handoff/TEST-PLAN.md`.

## Chưa làm
1. Chạy `TEST-PLAN.md` (trình duyệt), rồi phần B–D của `VM-TEST-PLAN.md` (phần A đã làm một phần khi deploy).
2. P22b đo trên VM: thời gian chuyển mã, cỡ file, Safari iPad trong Organizr, mặt trên proxy 540p (image app 361 → 989 MB).
3. P22d → P22f; mốc phát hành là P22d. P21 còn lại làm sau P22.

## Lưu ý cho người nhận
- Mật khẩu console không ở trong repo; việc đụng homeserver cần người dùng đồng ý.
- Trên Windows chạy `npm test` từ đường dẫn có chữ ổ đĩa viết hoa (`C:/...`).
