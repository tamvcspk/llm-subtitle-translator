# P22: duyệt và sửa phụ đề cạnh hình và tiếng

> Trạng thái: **Hướng đã chốt, chi tiết UX chưa vào UX.md** · 2026-12-21 · Nguồn: phản hồi của admin sau khi dùng thật P21
> trên *Malcolm in the Middle* S02E01–E03 (ảnh chụp tab `Speakers` và form `Add a correction`). Admin đã trả lời các câu hỏi
> mở (mục 9, `docs/DECISIONS.md` D-16). Kiến trúc xử lý hình và tiếng: ADR-20 (đề xuất) ở
> [ARCHITECTURE.md](ARCHITECTURE.md), tóm tắt ở mục 6. Kế hoạch: [PLAN.md](../../PLAN.md) mục P22. Chi tiết UX của từng
> màn hình chuyển vào [UX.md](UX.md) ở bước P22-0. Phần "Học từ người đi trước" viết theo hiểu biết chung về Aegisub,
> OOONA Tools và Subtitle Edit, **chưa kiểm lại tài liệu bản hiện hành**.

## 1. Admin nói gì (2026-12-21)

Ba cách admin muốn làm việc:

| # | Cách làm | Ý |
|---|---|---|
| W1 | **Không chặn** | Bấm Translate rồi quên; chỉ khi muốn xem mới mở phim ra xem. |
| W2 | **Duyệt một lượt rồi dịch** | Chạy một lượt chuẩn bị (pre-translate), duyệt một lần, rồi bấm Translate một lần. |
| W3 | **Sửa khi xem** | Xem đi xem lại, khó chịu với câu sai thì sửa phụ đề. |

Vướng mắc (lời admin, gom lại):

1. **Duyệt mà không có hình và tiếng.** App rõ ràng cần player để duyệt cue, cần hình để duyệt và đối chiếu facts.
2. **Quá nhiều điểm duyệt.** "Duyệt 66 điểm giết chết mọi trải nghiệm." Cần gom nhóm để duyệt ít hơn.
3. **Độ chỉn chu.** Segmented control (`Term · Address · Note · Cue edit`) bị kéo giãn hết bề ngang, chữ trôi giữa ô rộng.
4. **Bắt gõ nguyên văn.** Ví dụ thời gian: bắt gõ cả chuỗi `00:23:10`. "Một app chỉn chu không bao giờ làm thế, trừ khi là SQL query."
5. **Sửa cue nghiệp dư.** Bấm edit từng cue, bật sheet, sửa, save. Người dùng chờ đợi: bấm **Edit** là vào chế độ sửa,
   sửa một lượt hoặc tới đâu thì **Save** tới đó.
6. **Tab Speakers không hiểu được.** `S1 · Not named · THE FACES WERE NOT SURE · Faces: Malcolm ×12, Reese ×12` cộng 30 nút
   tên cast: không thể trông đợi người dùng hiểu đây là gì.

Kết luận của admin: muốn cộng tác dịch hiệu quả thì việc duyệt phải là một trải nghiệm đủ tốt. Cần một cuộc cách mạng UX,
và học từ người đi trước là cách hiệu quả nhất.

## 2. Chẩn đoán: vì sao duyệt là ác mộng

| Gốc | Biểu hiện hiện nay | Hệ quả |
|---|---|---|
| G1. Duyệt bằng chữ, không bằng hình và tiếng | Thẻ đề xuất, bảng cue, phiếu mặt đều là chữ | Câu hỏi "ai đang nói với ai" chỉ trả lời được khi **nghe và nhìn**; đọc chữ thì phải nhớ lại phim |
| G2. Đơn vị duyệt là **điểm**, không phải **mẫu** | Mỗi rule, mỗi cặp, mỗi giai đoạn là một thẻ | 66 thẻ trong khi lỗi thật chỉ có vài mẫu (ví dụ "nhóm giọng S1 là hai người") |
| G3. Mô hình sửa là **form từng mục** | Sheet mỗi cue, Save mỗi cue; form correction tách loại | Sửa 10 câu là 10 lần mở và đóng |
| G4. Nhập liệu kiểu máy | Gõ chuỗi thời gian, gõ khoảng cue | Dễ sai, chậm trên bàn phím iPad |
| G5. Màn hình nói ngôn ngữ của engine | `S1`, `votes`, `share`, `Anonymous` | Người dùng phải hiểu cách engine chạy mới dùng được |
| G6. Thiếu soát chỉn chu | Control giãn hết bề ngang, 30 nút cast cùng cỡ | Cảm giác bản nháp |

Quyết định cũ phải xem lại: UX.md mục 6.5 ghi "**không sửa inline trong bảng** (bàn phím iOS che nửa màn hình)". Đó đúng là
một vấn đề, nhưng lời giải "mỗi cue một sheet" tạo ra G3. Lời giải đúng là **chế độ sửa** với vùng soạn dính trên bàn phím (mục 5.3).

## 3. Học từ người đi trước

| Mẫu | Aegisub | OOONA Tools | Subtitle Edit | Lấy gì cho app này (iPad, cảm ứng) |
|---|---|---|---|---|
| Bố cục | Video, sóng âm, ô soạn, lưới cue trên cùng một màn hình | Video và hai cột source/target đồng bộ | Video, sóng âm, lưới | **Player là trung tâm**, danh sách cue cuộn theo thời gian phát (mục 5.1) |
| Nghe một câu | Phím phát câu hiện tại, phát 0,5 s trước/sau | Phát đoạn quanh cue | Phát lựa chọn | Chạm cue là **lặp đúng câu đó**; nút ±2 s |
| Sửa liên tục | Ô soạn luôn mở; Enter là ghi và sang câu kế | Gõ thẳng vào ô target | Như Aegisub | **Edit mode**: ô target sửa được ngay, `Next` trên bàn phím sang câu kế, một nút Save (mục 5.3) |
| Thời gian | Kéo mốc trên sóng âm; ô thời gian có mặt nạ (gõ đè số, không gõ dấu `:`) | Đặt mốc bằng phím khi phát | Kéo trên sóng âm | **Không gõ chuỗi**: `Set from player`, nút ±0.1 s / ±1 s, kéo trên dải thời gian; gõ số chỉ là đường phụ, có mặt nạ |
| Duyệt của người thứ hai | (không có) | Review mode: track changes, comment, **loại lỗi và mức nặng**, báo cáo | (không có) | Lý do khi đánh dấu là **chip chọn** (Address, Meaning, Name, Timing), không phải ô chữ |
| Kiểm lỗi hàng loạt | Có công cụ kiểm | Danh sách QC gom theo **loại lỗi**, sửa cả nhóm | "Fix common errors": danh sách xem trước có ô tick, áp một lần | **Duyệt theo mẫu**: một thẻ cho cả nhóm, ghi số câu nó sửa, tick bỏ ngoại lệ (mục 5.4) |
| Dịch | Translation Assistant: hiện bản gốc, gõ bản dịch, Enter sang câu kế | Template source → target | Chế độ dịch hai cột | Bố cục "source trên, target dưới" của ô soạn |

Không lấy: typesetting, karaoke, style ASS, phím tắt dày đặc (máy chính là iPad cảm ứng). Phím tắt chỉ là phần thêm cho khổ ngang có bàn phím.

## 4. Nguyên tắc mới (đề xuất thêm vào UX.md mục 3)

1. **Duyệt cạnh hình và tiếng.** Mọi câu hỏi về người nói, xưng hô hay thời gian đều trả lời bằng một nút phát, không bằng chữ.
2. **Duyệt theo mẫu, không theo điểm.** Một quyết định sửa nhiều câu; thẻ luôn ghi "fixes N lines". Mục tiêu: một tập
   cần **dưới 10 quyết định**, không phải 66.
3. **Sửa như soạn văn bản.** Bấm `Edit` là vào chế độ sửa; sửa bao nhiêu cũng được; một `Save` (kèm số thay đổi) hoặc `Discard`; có Undo.
4. **Chọn, không gõ.** Thời gian lấy từ player, người lấy từ khuôn mặt, lý do lấy từ chip. Gõ chỉ để viết bản dịch.
5. **Nói ngôn ngữ người dùng.** "Who is this voice?" kèm mặt và nút nghe, không phải `S1 · votes`.
6. **Ba chế độ cho ba cách làm** (W1, W2, W3), không bắt ai đi qua chế độ mình không cần.
7. **Chỉn chu là tiêu chí nghiệm thu.** Danh sách soát ở mục 7 nằm trong việc của mỗi màn hình mới.

## 5. Màn hình đích: trang Watch trong trang tập

Tên tạm **Watch**: một tab mới đầu trang tập (trước `Subtitles`). Khổ dọc 820 px.

### 5.1 Bố cục

```
+--------------------------------------------------------------+
| < Malcolm in the Middle · S02E02           [ Watch | Fix ]   |
+--------------------------------------------------------------+
|                                                              |
|                     VIDEO (820 x 461)                         |
|              phụ đề tiếng Việt vẽ đè ở cuối khung             |
|                                                              |
+--------------------------------------------------------------+
| |<< -2s |  > Play  | +2s >>|   12:41 / 22:23   [ Flag line ] |
+--------------------------------------------------------------+
| dải thời gian: khối cue tô màu theo người nói, cờ đỏ ở câu đã |
| đánh dấu; kéo để tua                                          |
+--------------------------------------------------------------+
| 211  12:39  [Malcolm]  You said you'd cover for me!           |
|             Anh đã hứa sẽ bao che cho em mà!                  |
|>212  12:41  [Reese]    I said maybe.            <- đang phát  |
|             Tao nói là có thể thôi.                           |
| 213  12:43  [? voice]  ...                                    |
+--------------------------------------------------------------+
```

- Danh sách cue cuộn theo player; chạm một cue là tua tới và lặp câu đó.
- Mỗi cue có chip người nói. Chip `? voice` là nhóm giọng chưa chắc; chạm chip mở thẻ "Who is this voice?" (mục 5.5).
- Khổ ngang: video bên trái, danh sách bên phải; dải thời gian hiện sóng âm.

### 5.2 Watch (W1, W3): xem và đánh dấu, không tốn gì

- `Flag line` (nút ngón cái, ≥ 48 px) đánh dấu câu đang phát. Một hàng chip lý do hiện ra trong 3 giây: `Address ·
  Meaning · Name · Timing`. Không chọn cũng được.
- Không có model call, không có Save: mỗi cờ lưu ngay. Thanh trên ghi `3 flagged`.
- Người chỉ muốn xem (W1) không bao giờ phải mở Fix.

### 5.3 Fix (W3): chế độ sửa

- `Edit` bật chế độ sửa cho cả danh sách: ô target của mọi cue sửa được tại chỗ.
- Khi bàn phím mở, vùng soạn dính ngay trên bàn phím: source ở trên, target ở dưới, `Prev · Next · Done`. Video thu nhỏ
  thành dải cao 120 px và lặp câu đang sửa. Đây là lời giải cho chuyện bàn phím iOS che màn hình.
- Thanh đáy dính: `4 changes · Undo · Discard · Save`. Save một lần tạo đủ các correction (khoá cue như bây giờ); bản cũ
  vẫn giữ thành version trước (bất biến không đổi).
- Lọc nhanh: `All · Flagged (3) · Edited`.
- Sửa thời gian một cue: hai mốc `Start` / `End` dạng nút, mỗi mốc có `Set from player`, `−0.1s`, `+0.1s`. Không có ô gõ chuỗi.
- **Từ một câu sửa thành một rule** (lỗi xưng hô): khi câu đã sửa có người nói và người nghe đã biết, app đề xuất
  `Make this a rule: Reese → Malcolm: tao–mày · applies to 14 lines in this episode`. Áp rule là sửa glossary, và
  dịch lại khoảng câu bị ảnh hưởng đi qua Estimate/Confirm như hiện nay.

### 5.4 Prepare (W2): một lượt chuẩn bị, một lượt duyệt, một lần dịch

> Cập nhật 2026-12-23 (D-22): vào từ nút Translate → `Review first, then translate`, không có nút `Prepare` riêng; enrollment giọng nằm
> trong bước Voices. Bản mới nhất: [UX.md](UX.md) mục 6.10.3 và 6.10.5.

1. `Prepare` (Estimate: `Detect speakers ~20 min CPU · Extract facts 1 call`) chạy speakers và facts, chưa dịch.
2. Màn hình duyệt gom theo mẫu, theo thứ tự và mỗi bước là một trang:
   - **Voices** (thường 2 đến 5 thẻ): chỉ những nhóm giọng chưa chắc, mỗi thẻ là "Who is this voice?" (mục 5.5).
   - **Who talks to whom**: các cặp nói chuyện trong tập, mỗi cặp một thẻ với cách xưng hô sẽ dùng (`Malcolm → Reese: em–anh`)
     và 2 câu mẫu có nút nghe. Cặp đã có rule và không đổi thì không hiện.
   - **New names and terms**: chỉ mục mới của tập này.
3. `Translate` (Estimate/Confirm như hiện nay).

Mục tiêu đo được: S02E02 hiện có 66 điểm, theo mẫu thì còn khoảng 3 thẻ Voices, vài cặp, vài term.

### 5.5 "Who is this voice?" (thay thẻ cụm trong tab Speakers)

> Cập nhật 2026-12-28 (D-28): thẻ này lùi về mục phụ `Voices we couldn't place`. Bản mới nhất: [UX.md](UX.md) mục 6.10.5.

```
+--------------------------------------------------------------+
| Who is this voice?                         80 lines · 1:43    |
| This voice may be two people.                                 |
|  [face] Malcolm  12 times      [face] Reese  12 times         |
|                                                              |
|  > Listen 1   > Listen 2   > Listen 3    (mỗi nút phát 1 câu) |
|                                                              |
|  ( Malcolm )  ( Reese )  ( Both: split by line )  ( Not sure )|
|  Other cast...                                                |
+--------------------------------------------------------------+
```

- Chỉ hiện những người có trong phiếu (mặt của họ), không phải 30 nút cast. `Other cast...` mở danh sách có ô tìm.
- `Both: split by line` mở các câu của nhóm, mỗi câu một nút nghe và hai nút tên. Đây là chỗ sửa ca Malcolm và Reese.
- `Not sure` giữ nhóm giọng không có tên, và câu của nhóm không mang nhãn vào prompt (không khẳng định "cùng một người").
- Nhóm đã chắc (ví dụ `Hal`, 35 trên 39 phiếu) không hiện, gói vào một dòng `9 voices named automatically · Review`.

## 6. Kiến trúc xử lý hình và tiếng (ADR-20, chốt 2026-12-22)

Admin chọn bản proxy riêng của app (phương án A) và yêu cầu: **engine người nói không được thành bắt buộc**, phần xử lý
hình và tiếng chuyển sang app chính. Bản đầy đủ là ADR-20 ở [ARCHITECTURE.md](ARCHITECTURE.md); dưới đây là bản tóm tắt.

### 6.1 Ai làm gì

```
                     app chính (llm-translator)                         tuỳ chọn
 /media (đọc) --> [job `media`: ffmpeg, CPU, 0 call] --> /cache/media/<unit>/<key>/   [speaker-engine]
                    review.mp4  H.264 540p + AAC, fMP4, keyframe 2 s       ^            pyannote + mặt
                    peaks.json  sóng âm 50 điểm/s                          |            đọc /media như cũ
                    thumbs/     1 ảnh nhỏ mỗi cue (cho thẻ duyệt)          |            trả thêm ảnh mặt
                    manifest.json                                          |            mỗi người mỗi cụm
                         |                                                 |
                         v                                                 |
   GET /api/units/{id}/media/{review.mp4|peaks|thumb/{n}|face/{label}/{name}} (Range, cùng cookie phiên)
                         |
                         v
           console: Watch, Fix, Prepare, "Who is this voice?"  (nút Listen = phát đoạn [start, end] của review.mp4)
```

- **App chính sở hữu media để duyệt.** Mọi thứ người dùng nhìn và nghe đến từ job `media` của app chính. Không có engine thì
  Watch, Fix, sóng âm, chỉnh thời gian, ảnh từng cue và Prepare (bước Who talks to whom và New terms) vẫn chạy đủ; chỉ bước
  Voices của Prepare và chip người nói là không có.
- **Engine chỉ làm phần nó giỏi**: nhóm giọng và phiếu mặt, như ADR-19. Thêm vào hợp đồng: trả 1–2 ảnh mặt nhỏ (JPEG,
  base64) cho mỗi người được bầu ở mỗi cụm; app chính lưu vào cùng thư mục cache. Engine vẫn đọc file gốc, vì phát hiện
  mặt ở 540p chưa được đo (đo ở P22b; nếu đủ tốt thì engine đọc proxy để chỉ giải mã HEVC một lần).
- **Nút Listen không cần file đoạn tiếng riêng**: trình duyệt phát `review.mp4` từ `start` tới `end` của cue (keyframe 2 s
  nên tua nhanh).

### 6.2 Các quyết định trong ADR-20

| Chủ đề | Chọn | Lý do và đánh đổi |
|---|---|---|
| ffmpeg | Cài **mặc định** trong image chính (`INSTALL_FFMPEG` thành `true`). Không có ffmpeg thì trạng thái `media_unavailable`, app chạy như cũ | Image nặng thêm (đo khi build, Debian `ffmpeg` cỡ vài trăm MB); đổi lại không có container phụ thứ hai |
| Định dạng | MP4 phân mảnh, H.264 Main 540p, AAC 96 kbps, keyframe 2 s, `+faststart`; khoảng 1 Mbps, **~150–170 MB mỗi tập 22 phút** | Safari iPad phát được trong thẻ `<video>`, tua bằng Range; không cần HLS. Phụ đề vẽ bằng app trên video, không đốt vào hình |
| Nơi lưu | Mount mới `/cache` (mặc định `/state/cache` nếu không mount), **ngoài** backup của `/state` | Backup không phình theo video; mất cache chỉ tốn CPU tạo lại |
| Khoá cache | `(unit, media_fingerprint, media_prep_version)` như `speaker_tracks` | Video đổi bản phát hành thì tạo lại |
| Dọn | FR-13: `media_cache_days` (mặc định 14, tính từ lần mở cuối) và trần `media_cache_max_gb` (mặc định 20, dọn cái cũ nhất trước); `Clean up now` đếm cả cache | Admin đã chấp nhận ~150 MB mỗi tập đang duyệt |
| Khi nào tạo | `media_prep`: `on_translate` (mặc định: tạo sau mỗi job dịch, ưu tiên thấp, để Watch sẵn khi admin mở), `on_open` (chỉ khi mở Watch hoặc bấm Prepare), `off` | W1 không phải chờ khi muốn xem |
| Hàng đợi | Job `media` và `speakers` sang **làn CPU** riêng (một job một lúc); làn model giữ một job một lúc như hiện nay | Một lần chuyển mã vài phút không chặn việc dịch, và việc dịch không chặn chuyển mã. Đây là đổi lớn nhất của scheduler: hai làn, mỗi làn một slot, cùng bảng `jobs` |
| Phục vụ | `FileResponse` của Starlette (bản 1.10 trong `uv.lock`, có Range); route sau cùng lớp xác thực; không `blob:`; header `Cache-Control: private` | Thẻ `<video>` trong iframe gửi cookie cùng site (UX.md mục 7) |
| Tách lớp | Phần thuần (lệnh ffmpeg, khoá cache, tính peaks, chọn thời điểm ảnh) ở `subserver/domain/media.py`; port `MediaPrep` và adapter ffmpeg (subprocess) ở `adapters/`; adapter giả cho test ghi file nhỏ | `subcore` không biết media (ADR-2); test không chạy ffmpeg thật |
| Thời gian CPU | Đo ở P22b trên VM 3 nhân; ước đoán vài phút mỗi tập; Estimate hiện `Prepare media ~N min CPU · 0 calls` | Có iGPU (đang lên kế hoạch ở homeserver) thì sau này dùng QSV, ngoài phạm vi P22 |

**Đã loại:** luồng Jellyfin (phụ thuộc dịch vụ và khoá ngoài, ID media khác); chuyển mã trực tiếp khi đang xem (CPU tăng vọt
lúc duyệt, khó tua); container `media` phụ thứ hai (admin muốn ở app chính); để engine tạo proxy (engine là tuỳ chọn).

### 6.3 Phần backend khác

| Cần | Cho | Cách làm |
|---|---|---|
| Cờ đánh dấu | 5.2 | Bảng `flags` (unit, lang, cue, lý do, lúc tạo, lúc xử lý); 0 model call |
| Lưu nhiều câu một lần | 5.3 | Route lưu hàng loạt correction: một transaction, **một version mới** (bản cũ giữ trước), có `base_version`/409 như glossary |
| Gom theo mẫu | 5.4 | Server tính nhóm: cụm giọng chưa chắc; cặp người nói → người nghe (nhãn của hai lượt thoại liền nhau trong một lô); term mới của tập |
| `Not sure` | 5.5 | `speaker_names` nhận giá trị "không chắc": `cue_labels` không gắn nhãn cho các câu của cụm đó |
| Tách theo câu | 5.5 `Both: split by line` | Bảng mới tên theo từng cue (`speaker_cue_names`), thắng tên của cụm |
| Prepare | 5.4 | Một yêu cầu tạo chuỗi job: `media` → `speakers` (nếu engine `ready`) → `extract` → `suggest` (của tập); không có job dịch |

SPEC: không có Non-goal nào loại trừ player hay trình sửa (đã tìm `player`, `video`, `editor` ngày 2026-12-21). FR-11.2.5
(đang ghi "nhập `00:23:10`" để tìm cue) đổi thành tua trên player. FR mới cho media duyệt và Prepare viết ở P22-0.

## 7. Danh sách soát chỉn chu (cho mọi màn hình mới, và sửa ngay ở màn hình cũ)

- Segmented control ôm theo nội dung (bề rộng tối đa 480 px), không giãn hết hàng; khổ dọc mà quá 4 lựa chọn thì dùng menu.
- Không ô gõ chuỗi máy (thời gian, khoảng cue, mã): dùng player, stepper, picker. Ô gõ thời gian (nếu còn) có mặt nạ.
- Danh sách chọn quá 8 mục thì có ô tìm và hiện trước các mục liên quan.
- Mỗi màn hình có trạng thái trống, đang tải, lỗi; chữ trạng thái nói việc kế tiếp, không nói tên nội bộ.
- Ảnh chụp ở 820 px và 1180 px trong bàn giao test, so với wireframe.

## 8. Kế hoạch (chi tiết và checklist ở PLAN.md mục P22)

Thứ tự admin đã nhận (sửa chỉn chu, rồi Voices, rồi Watch) giữ nguyên. Hai điều chỉnh do các câu trả lời khác:
kiến trúc media (câu 1) phải có trước Voices, và Prepare (câu 4, blocker của bản phát hành) lên trước Watch.

| Bước | Nội dung | Phụ thuộc | Phát hành |
|---|---|---|---|
| P22-0 | Chốt tài liệu: ADR-20, FR mới trong SPEC (media duyệt, Prepare, Edit mode, cờ), UX.md mục 6.10 và wireframe, sửa FR-11.2.5 | — | |
| P22a | Chỉn chu (mục 7) trên màn hình hiện có; `Edit` mode cho bảng Subtitles với lưu hàng loạt; bỏ ô gõ thời gian | Route lưu hàng loạt | |
| P22b | Media trong app chính: ffmpeg trong image, job `media`, làn CPU, `/cache`, route có Range, peaks, ảnh cue, dọn; engine trả ảnh mặt | ADR-20 | |
| P22c | Thẻ "Who is this voice?": ảnh mặt, Listen, `Not sure`, `Both: split by line` | P22b | |
| P22c2 | Few-shot enrollment giọng: admin xác nhận vài câu, khớp phần còn lại (ADR-21, D-21, D-22); đo E01 → E02/E03 trước | P22c | |
| P22d | **Prepare (W2)**: một yêu cầu, chuỗi job, duyệt theo mẫu (Voices → Who talks to whom → New terms), rồi Translate | P22b, P22c, P22c2, gom nhóm | **Mốc phát hành** |
| P22e | Watch: player, dải thời gian, Flag | P22b | |
| P22f | Fix trên player: Edit mode cạnh video, chỉnh thời gian từ player, "Make this a rule" | P22a, P22e | |

Phần còn lại của P21 (đo engine trên VM, đo lại judge O10, thử nhiều series) làm sau P22, trên kiến trúc mới.

## 9. Câu trả lời của admin (2026-12-21, D-16)

1. **Phương án A** (proxy riêng của app), nhưng xem lại kiến trúc: engine người nói không được thành bắt buộc; xử lý hình
   và tiếng chuyển sang app chính. → Mục 6 và ADR-20.
2. **Chấp nhận** khoảng 150 MB mỗi tập đang duyệt. → Trần và thời hạn dọn ở mục 6.2.
3. **Chấp nhận** thứ tự triển khai. → Mục 8.
4. **W2 cần ngay**, đang là blocker của bản phát hành sắp tới. → Prepare là P22d, mốc phát hành.
5. **Làm P22 trước phần còn lại của P21**, vì kiến trúc thay đổi.

Còn đo, không hỏi lại: thời gian chuyển mã trên VM 3 nhân, cỡ image khi có ffmpeg, độ đúng của phát hiện mặt trên proxy
540p (P22b).
