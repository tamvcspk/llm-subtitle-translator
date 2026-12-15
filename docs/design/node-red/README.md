# Node-RED flow thử nghiệm (nháp, không phải code sản phẩm)

Hai luồng để thử nghiệm, nằm trong thư mục này. Chúng không thuộc app và không sửa `subcore`, worker hay SPEC. Theo P21-NOTES mục 7, đây là phòng thử trước khi chốt code.

| File | Việc làm |
|---|---|
| `whisperx-srt.flow.json` | Âm thanh/video → WhisperX → `.json` → SRT theo ngôn ngữ gốc |
| `speaker-tag.flow.json` | SRT → một lần gọi Gemini → `speakers.json` (mỗi cue có nhãn người nói) |

Thứ tự dùng: WhisperX trước (tạo SRT gốc), rồi đưa SRT đó vào luồng speaker.

## Cách import

1. Cài Node-RED, mở menu → Import → chọn file `.flow.json`.
2. Speaker flow cần biến môi trường `GEMINI_API_KEY`. Đặt trước khi chạy Node-RED, ví dụ:
   `GEMINI_API_KEY=... node-red`. Không ghi khoá vào file flow hay vào repo.
3. WhisperX cần đã cài và chạy được lệnh `whisperx` trong PATH của máy chạy Node-RED. Nên có GPU CUDA; không có thì đổi `--device cpu --compute_type int8`.
4. Sửa đường dẫn trong nút **Cấu hình, dựng đối số** (WhisperX) hoặc **Cấu hình và kiểm khoá** (speaker). Đặt file đầu vào và đầu ra trong `local-state/` (git-ignored).

## Luồng 1: WhisperX → SRT gốc

`Chạy` → `Cấu hình, dựng đối số` → `whisperx` (exec) → `Kiểm mã thoát` → `Đọc JSON` → `JSON -> SRT gốc` → `Ghi SRT gốc` → `Tóm tắt`.

- WhisperX ghi `episode01.json` (có `segments`), flow đổi sang SRT `episode01.<lang>.srt`.
- `--language` được truyền khi `msg.lang` khác rỗng. Khai báo ngôn ngữ khi biết để tránh nhận nhầm; để trống thì tự nhận.
- Cue lấy theo segment của WhisperX; dòng dài hơn 42 ký tự được ngắt đôi.
- **Chưa làm:** word-level alignment (dùng để cắt cue đẹp hơn), diarization (cần token Hugging Face, sẽ nối với luồng speaker), kiểm tra ngôn ngữ nhận nhầm.

## Luồng 2: SRT → người nói (qua model)

`Cấu hình và kiểm khoá` → `Đọc SRT` → `Parse SRT, kiểm ngân sách` → `Dựng request Gemini` → `Gọi model` → `Đọc JSON trả về` → `Gộp và ghi báo cáo` → `speakers.json`.

Quyết định thiết kế:

- **Một lần gọi cho cả tập**, không chia cửa sổ. Lý do: nhãn `S1`, `S2` cần nhất quán trong toàn tập. Khi chia cửa sổ, mỗi cửa sổ tự đặt nhãn lại và phải ghép thủ công. Một tập 600–1000 cue vừa trong ngữ cảnh của Gemini.
- **Nhãn, không tên.** Model chỉ dùng `S1`, `S2`, `NARRATOR`, `UNKNOWN`. Tên nhân vật chỉ được gán khi `msg.characters` (từ TMDB sau này) có và văn bản nói rõ; không có thì không bịa tên.
- **temperature 0** và `responseSchema` để JSON có cấu trúc cố định.
- **Ngân sách:** tối đa 20 lần gọi mỗi ngày (đếm trong flow context, mất khi Node-RED khởi động lại). Chạy `Ước lượng` (không gọi model) trước để xem số cue và token ước tính.
- **Model:** mặc định `gemini-3.1-flash-lite`, cùng model nhẹ của production. Theo P21-NOTES mục 7, kết quả phải kiểm lại trên đúng model đích.
- **Không debug nguyên `msg`:** `msg.headers` chứa khoá API. Nút `Che thông tin nhạy cảm` lọc trước khi hiện lỗi.

## Giới hạn đã biết (cần kiểm khi chạy thật)

- Các nút `exec` trong Node-RED đọc đối số từ `msg.args`. Nếu bản Node-RED của bạn không làm vậy, mở nút `whisperx` và điền trường Append thủ công.
- Luồng speaker không kiểm được độ đúng; nó chỉ tạo nhãn để so với golden set tay làm.
- `flow.set` của trần ngày không bền qua lần khởi động lại.
- Đây là thử nghiệm. Đưa speaker vào output dịch là Non-goal trong SPEC §1 (dòng speaker/addressee); luồng này không đổi điều đó.

## Quy tắc gán tên cho speaker (đã chốt, phòng thử)

Nguồn: danh sách nhân vật từ TMDB (`aggregate_credits`), ảnh diễn viên làm tham chiếu khuôn mặt (ArcFace). Người dùng chỉ duyệt nhân vật chính.

1. Nhân vật chính có ảnh và khớp khuôn mặt với đủ bằng chứng: gán tên, người dùng xác nhận một lần.
2. Nhân vật phụ, khách mời, hoặc không có ảnh: để `UNKNOWN`. Không bắt duyệt.
3. Tên nhân vật phụ được nhắc trong thoại: chỉ gán cho người nói khi người nói tự nhắc đến mình ("Tôi là Hal", "This is Dewey") hoặc khi tên đó đã được xác nhận gắn với `SPEAKER_xx`. Tên xuất hiện như người được gọi (vocative: "Reese, ra đây!") thì **không** gán cho người nói; chỉ dùng để suy ra người nghe.

## Bước tiếp

1. Chạy WhisperX trên 1 tập có SRT nguồn đã sửa tay để so chất lượng (golden set).
2. Chạy luồng speaker trên SRT đó, so nhãn với tay làm.
3. Quyết định có nối hai luồng vào P21a hay không (qua `design-docs`).
