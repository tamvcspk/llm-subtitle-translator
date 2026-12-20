# Handoff

Ghi đè toàn bộ file mỗi lần chuyển tool. Tối đa 30 dòng.

- Thời điểm: 2026-12-20
- Từ: Claude Code (P21 triển khai và thử thật) → Sang: người dùng / phiên kế
- Nhánh: `main`, đã push, CI xanh. Production `llm-translator` chạy `sha-19c7380`; `speaker-engine` chạy `sha-d14a934` (cả hai trong `~/stack/compose.yml`, namespace gluetun).

## Đã xong
- P21a-c trong repo, deploy và thử thật trên Malcolm: tốt ở trường hợp bình thường.
- Sửa lỗi breaker `half_open` kẹt (worker chết giữa lần thử): sweep gỡ lại, có test và sự kiện `breaker.trial_released`.
- Image engine build được (pin `mediapipe` 0.10.21, `onnxruntime` 1.20.1); README engine có link tải model và cấu trúc thư mục.
- Ca hỏng đã biết (không phân biệt giọng nam/nữ, điện thoại): ghi ở `docs/design/P21-NOTES.md` mục 12 và `docs/DECISIONS.md` D-15; không sửa.

## Chưa làm
1. Đo thời gian engine trên VM (3 nhân) và đặt `speaker_wait_minutes` theo số đo.
2. Đo lại judge xưng hô O10 với nhãn engine thật (cần khoá Gemini).
3. Thử nhiều tập và series khác; tab Speakers cho phim lẻ chưa mở trên trình duyệt.
4. `gemini-3.8-flash` từng lỗi 208 lần liên tiếp: nếu còn lỗi thì đặt model dự phòng trong Settings.

## Lưu ý cho người nhận
- Mật khẩu console không ở trong repo; đừng đăng nhập thay người dùng. Việc đụng homeserver cần người dùng đồng ý (xem skill `homeserver`); ghi chú ở `C:\Src\homeserver` (chỉ commit cục bộ, không push).
- Bash đi qua rtk: khi hook đổi input, chạy lại đúng input một lần; lệnh ssh nhiều dấu nháy nên ghi thành file script rồi `scp` lên chạy.
- Model engine ở `~/stack/appdata/speaker-engine/models` (bản staging `local-state/models`, git-ignored). Giấy phép ArcFace/InsightFace: phi thương mại.
