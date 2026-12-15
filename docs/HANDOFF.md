# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-15
- Từ: Claude Code (phiên thiết kế Node-RED và thử speaker) → Sang: người dùng / phiên kế
- Nhánh / worktree: `main`, chưa push. `bash scripts/check` ra `check: OK` sau khi sửa `jobs.py`.

## Đã xong
- Hai luồng thử trong `docs/design/node-red/`: `whisperx-srt.flow.json` (WhisperX → SRT gốc, không Gemini) và `speaker-tag.flow.json` (còn dùng Gemini, cần bỏ theo yêu cầu người dùng). README có quy tắc gán tên đã chốt.
- Sửa test lỗi `UNIQUE constraint` trong `apps/server/subserver/jobs/jobs.py`: hậu tố job_id dùng uuid thay cho `time.time_ns()`.
- Thử diarization S01E01 (WhisperX small, float16, GPU RTX 4060): 465 đoạn, 13 nhãn, có khả năng tách quá mức. Báo cáo chi tiết nằm trong chat, không có file.

## Chưa làm
1. Chạy lại S01E01 với `--min_speakers 3 --max_speakers 8`; đo thời gian GPU và CPU.
2. Gán tay một số cue để đo độ đúng của speaker.
3. Chọn chip iGPU (Intel hay AMD): WhisperX không chạy trên iGPU Windows; cân nhắc whisper.cpp (Vulkan) hoặc OpenVINO.
4. Bỏ Gemini khỏi `speaker-tag.flow.json`; ArcFace + TMDB chưa làm (để sau).

## Lưu ý cho người nhận
- Môi trường: `local-state/tools/whisperx-gpu` (torch 2.11+cu128); `whisperx-venv` là bản CPU. Cài lại whisperx kéo torch CPU về, phải `--reinstall torch torchaudio torchvision` với index cu128.
- Lỗi `WinError 1314` khi tải model: cần bật Developer Mode trên Windows (symlink của HF cache).
- Token HF đọc từ `.env` (`HF_TOKEN`); không in ra, không ghi vào file commit.
- Video S01 nằm trên homeserver (`admin@192.168.1.60`, `/mnt/pool/data/torrents/complete/tv/`); chỉ đọc qua scp.
- Bash đi qua rtk: khi hook đổi input, chạy lại đúng input một lần rồi báo người dùng nếu vẫn chặn.
- `PLAN.md` đang sửa dở và `docs/design/P21-NOTES.md` chưa track: không thuộc phiên này, không commit.
