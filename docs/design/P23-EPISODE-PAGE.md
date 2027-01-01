# P23: trang tập xoay quanh player, và chỗ theo dõi việc vừa bắt đầu

> Trạng thái: **Đã duyệt 2027-01-01 (D-34); P23a đã code, P23b–c chưa.** Checklist: [PLAN.md](../../PLAN.md) mục P23. Yêu cầu: SPEC FR-24, tiêu chí 34.
> Wireframe: 12 ảnh ở [p23/](p23/) (tên ảnh ghi trong ngoặc ở dưới); bản bấm được, riêng của người dùng: https://claude.ai/artifact/9vPdzvmD2FTLS7EQPBFcq6
> Nền: D-33 (player), D-28 (luồng giọng), D-22/D-30 (`Review first`), UX.md mục 6.5, 6.10. Khi ảnh và tài liệu này khác nhau, tài liệu này thắng.

## 1. Vấn đề

- Trang tập có 8 tab; Watch, Subtitles (Edit) và Speakers mỗi tab có một thẻ video riêng, đổi tab là mất chỗ đang xem.
- Bấm `Confirm` xong chỉ thấy "1 job is in line". Muốn biết tới đâu phải vào Activity và đọc theo job; một tập có thể có nhiều job.
- `Review` có hai nghĩa: hộp đề xuất trên menu, và lượt duyệt trước khi dịch của một tập.

## 2. Người dùng đã chốt (2027-01-01)

1. **Giữ `Activity` trên menu.** `In progress` là lối xem nhanh theo tập, không thay trang Activity.
2. **Hai chức năng duyệt, hai tên:** `Review` là duyệt **một tập** trước khi dịch; `Suggestions` (menu, trước là `Review`) là xem **mọi đề xuất** của mọi series.
3. **Thứ tự:** theo dõi việc (P23a) trước, trang tập (P23b) sau.

Menu: `Library · Suggestions · Activity · Insights · Settings`, nút `In progress` ở góc phải.

## 3. Theo dõi việc

### 3.1 Thanh bước trên trang tập (Started, ReadyForReview, StepStates)

Chỉ hiện khi có việc đang mở, cần người dùng, lỗi, hoặc vừa xong chưa xem. **Chỉ vẽ bước có trong yêu cầu:**

| Yêu cầu | Các bước |
|---|---|
| `Review first, then translate` | `Get ready` → `Find voices` → `Your review` → `Translate` → `Watch` |
| `Translate now`, dịch lại | `Find voices` → `Translate` → `Watch` |

Không có engine, hoặc track đã có: bỏ `Find voices`.

| Bước | Tính từ |
|---|---|
| Get ready | job `media`, `extract`, `suggest` nằm trong `preparations.job_ids` |
| Find voices | job `speakers` của tập |
| Your review | dòng `preparations`: mọi job của nó đã kết thúc thì cần người dùng; xong khi có job `publish` tạo sau `started_at` |
| Translate | job `publish`: `progress_done/total`, `wait_reason`, `retry_at`, `missing_units` |
| Watch | đã dịch; job `media` (xếp sau khi dịch) còn chạy thì "Making the preview video"; xong thì "Ready to watch" |

- Dòng dưới thanh nói **đang làm gì và cần làm gì**. Chỉ dùng số có thật (số câu, phần trăm video); không đoán thời gian còn lại.
- Hai bước có thể cùng chạy (làn CPU và làn model).
- Nút theo trạng thái: chạy → `Stop`; chờ → `Cancel`, riêng chờ `context` → `Request S02E01…` (Estimate); cần duyệt → `Review`, `Skip and translate…` (Estimate);
  lỗi → `Retry…` (Estimate), và `Go on without` nếu lỗi ở bước chuẩn bị; xong → `Watch` và nút đóng.
- "Vừa xong chưa xem" nhớ bằng `localStorage` theo (tập, ngôn ngữ, version); bấm phát hoặc nút đóng là hết.

### 3.2 Danh sách `In progress` (InProgress)

- Nút ở góc phải mọi trang, **thay dòng `Running / Requested / Waiting`** (`StatusStrip`): `2 need you · 2 running`; có việc cần người dùng thì chấm cam; không có gì thì `No work running`.
- Mở tấm trượt, **một dòng mỗi (tập, ngôn ngữ)**, bốn nhóm: `Needs you` (chờ duyệt, lỗi) · `Working` · `Waiting` (gộp theo series khi cùng lý do) · `Finished today` (24 giờ qua).
- Cuối tấm: tuổi catalog, provider hết quota (trước nằm ở `StatusStrip`), và `Open Activity`. Banner lỗi toàn cục giữ nguyên.
- Job không thuộc tập nào (`suggest`, `research` cấp series) và `judge`, `variant`: chỉ ở Activity.

### 3.3 Trang chủ và sau Confirm (Home)

- Trang chủ: khối `In progress` ở đầu, tối đa 3 dòng, việc cần người dùng đứng trước; không có gì thì ẩn cả khối.
- `Confirm` cho một tập: mở trang tập đó. Cho nhiều tập: đóng hộp và mở tấm `In progress`. Nơi gọi đang ở trong lượt khác (Settings, Insights) thì giữ câu báo như hiện nay.

## 4. Trang tập

- **Một player, ba chế độ (Main, Fix, Voices, Landscape):** `Watch` · `Fix` · `Voices`. Chỉ có **một** thẻ `<video>` trên trang; đổi chế độ giữ nguyên vị trí và câu đang phát.
  Watch dùng player to; Fix, Voices và lượt duyệt dùng player nhỏ, bên cạnh là chỉnh thời gian hoặc tiến độ. Mọi nút Listen phát ở player này.
- **Fix:** player ở đầu trang nên bàn phím không che; ô soạn và `Save` dính trên bàn phím. Giữ nguyên quy tắc Edit mode (UX 6.10.1): nháp, Undo, 409, lọc, hỏi khi rời trang.
- **Nút bút trong player:** mở Fix đúng câu đang xem; đang toàn màn hình thì thoát ra trước.
- **Voices:** luồng D-28 không đổi, chỉ đổi chỗ phát. Câu mẫu của tập khác: tạm phát video tập đó trong cùng player, xong trả về chỗ cũ.
- **Lượt duyệt (ReviewStep)** nằm trên trang tập, cùng player.
- **Nút ⋯ (More, History):** `Retranslate…`, `History`, `Corrections`, `Style for this episode`, `What the translator knew` (Context cũ, không có với phim),
  `Movie glossary` (chỉ phim), `Remove subtitle…`. Mở thành tấm trượt, đóng lại về đúng chỗ. Compare và Movie glossary vẫn là trang riêng.
- **Nút chính ở header** chỉ hiện khi có việc: `Translate…` (Missing), `Retranslate…` (Stale). Ảnh vẽ tập đã dịch, không stale nên không có nút.
- **Header giữ** bộ chọn ngôn ngữ (khi có hơn một), cảnh báo file đổi bên ngoài, nguồn mất, `missing_units`; chi tiết version chuyển vào History.

| Trạng thái | Trang tập hiện |
|---|---|
| Chưa dịch | Player với lời gốc; `Watch` và `Voices`, không có `Fix` |
| Chưa có video | Khung player nói lý do và `Prepare video`; danh sách, Fix vẫn dùng được |
| Không có speaker engine và không có track | Không có `Voices` |
| Số cue nguồn và đích lệch | Như hiện nay: báo, không cho Fix |
| Còn câu chưa lưu mà đổi chế độ | Giữ nháp, nút `Fix` ghi số câu; rời trang thì hỏi như hiện nay |

**Địa chỉ:** `#/unit/:id?mode=watch|fix|voices|review&panel=history|corrections|retranslate|context|style`, giữ `lang`. Địa chỉ cũ chuyển hướng:
`watch`, `subtitles` → `mode=watch`; `speakers` → `mode=voices`; `review` → `mode=review`; `history`, `corrections`, `retranslate`, `context`, `style` → `panel=…`.
`#/review` → `#/suggestions` (giữ query như `?tab=history`).

## 5. Ghi chú để bắt đầu code (đã đọc code ngày 2027-01-01)

### P23a, backend

- Service mới `services/progress.py` (chỉ đọc), route `GET /api/progress` (cả danh sách) và `GET /api/units/{id}/progress?lang=`; đặt theo skill `backend-dev`, nối ở `worker.py` và `runtime.py` cạnh `prepare`.
- Hình dạng đề xuất: `{"counts": {"needs_you", "working", "waiting", "finished"}, "rows": [{"unit_id", "lang", "title", "label", "group", "steps": [{"id", "state"}], "stage", "progress_done", "progress_total", "wait_reason", "retry_at", "missing_units", "error", "version", "asked_at", "finished_at", "job_ids"}]}`.
  Trả mã trạng thái, không trả câu chữ: câu chữ ở web (`lib/progress.ts`). `error` qua `redaction.py`. Có trần số dòng và `counts` là số thật, như `/api/queue`.
- **Bẫy:**
  - Job `speakers` và `media` không có ngôn ngữ đích; gắn vào (tập, ngôn ngữ) qua `preparations.job_ids` hoặc job `publish` của cùng tập.
  - `preparations.job_ids` chứa cả job `extract` của **tập trước**: chúng thuộc dòng của tập đang chuẩn bị, không tạo dòng riêng. Cùng job có thể nằm trong nhiều `preparations`.
  - Dòng `preparations` không bị xoá khi dịch xong; `PrepareService.view` coi là `none` khi có `publish` mới hơn `started_at`. `Your review` chỉ tính là một bước của job `publish` **đầu tiên** sau `started_at`, không của lần dịch lại về sau.
  - `Translate now` không có job `extract` riêng (facts đọc ngay trong job dịch) và video được xếp **sau** khi dịch (`MediaService.after_translation`, khi `media_prep = on_translate`).
  - `media_prep` là `on_open`/`off` hoặc không có ffmpeg: không có job `media`, bước `Watch` xong ngay khi dịch xong.
  - `view()` của job không trả `finished_at`; cột có sẵn trong bảng `jobs`.
  - Đừng gọi `PrepareService.view` cho từng dòng: nó đọc phụ đề để tính cặp. Hỏi theo lô vì web gọi vài giây một lần (`JobStore.for_units`, `ReportMixin._unit_names`).
- **Dừng cả yêu cầu:** `POST /api/units/{id}/stop` `{"lang"}` gọi `JobQueue.stop` cho các job đang mở của dòng đó, bỏ qua job mà `preparations` khác đang mở còn cần. `DELETE …/prepare` hiện cố ý để job chạy tiếp: giữ nguyên.
- `EstimateSheet` cần biết `unit_id` để mở trang tập: `/api/prepare` đã trả `unit_ids`; `/api/jobs` chưa trả, thêm `unit_ids` vào câu trả lời thật.
- Không bảng mới, không trạng thái job mới, 0 model call. Route mới: `docs/API.md`, `docs/ARCHITECTURE.md`, `openapi.json`, `npm run gen:api`.

### P23a, web

- Mới: `api/queries/progress.ts`, `lib/progress.ts` (bước, nhóm, câu chữ; test ở đây), `components/StepBar.tsx`, `shell/InProgress.tsx`. Hỏi lại 5 giây khi có việc mở, 15–30 giây khi không.
- Sửa: `shell/Shell.tsx` (menu, nút, bỏ `StatusStrip`; `lib/strip.ts` dùng lại cho cuối tấm), `pages/Unit.tsx` (thanh bước thay `PreparationBanner`), `pages/Home.tsx`, `EstimateSheet.tsx`, `routes.tsx`,
  `pages/Review.tsx` (tiêu đề `Suggestions`), `ResearchTerms.tsx` (`Open Review →`), `lib/activity.ts` (`proposals are in Review`), các chuỗi khác nhắc `Review` theo nghĩa cũ (grep), `scripts/smoke/smoke.mjs`.
- Menu `Suggestions` vẫn ẩn cho tới khi có đề xuất, badge giữ nguyên. Ở 820 px menu và nút phải nằm một hàng; dưới 600 px nút xuống hàng riêng.
- Trong P23a trang tập còn nguyên 8 tab: `Watch`, `Review` trên thanh bước trỏ tới các tab hiện có.

### P23b–c, web (không cần backend)

- `pages/unit/Watch.tsx` đang giữ cả logic phát (chế độ `Line/Repeat/All`, `held`, `playLine`, `endLine`, `onSeeking`): tách thành hook `usePlayer` và một context ở trang tập. `Player.tsx` (media-chrome) thêm cỡ nhỏ.
  `play()` phải nằm trong cú chạm (iOS). Lớp phủ trong toàn màn hình phải nằm trong `MediaController`, không dùng portal của Mantine.
- Thẻ `<video>` cần gộp: `Player.tsx`, `FixTools.tsx`, `Speakers.tsx`, `unit/Review.tsx`. Đổi cỡ bằng CSS, **không** dựng lại thẻ (dựng lại là mất chỗ và tải lại).
- `Subtitles.tsx` phân trang và tìm kiếm phía server; `Watch.tsx` tải mọi cue. Danh sách chung dùng bản tải hết, tìm kiếm phía client; nháp Edit (`sessionStorage`) và `rebase` khi 409 giữ nguyên.
- `useBlocker` của Edit so `pathname`: chế độ giờ nằm ở query nên đổi chế độ không bị hỏi, đúng ý.
- Test hiện có mở `/unit/7/subtitles`, `/watch`, `/speakers`…: chuyển hướng giữ chúng chạy; sửa dần theo chế độ mới, không xoá test hành vi.

## 6. Kiểm tra khi nghiệm thu

- **Phải thấy (P23a):** `Confirm` xong thấy thanh bước, không cần mở Activity; tập có nhiều job vẫn là một dòng; menu có cả `Suggestions` và `Activity`; `#/review` cũ mở Suggestions; `Translate now` không có `Your review`.
- **Phải thấy (P23b, c):** đổi Watch → Fix → Voices, video không nhảy chỗ; `/unit/1/history` cũ mở đúng History; đóng tấm trượt thì video ở nguyên chỗ; bàn phím iPad không che player.
- **Không được thấy:** hai thẻ video cùng lúc; tên job nội bộ (`extract`, `suggest`) trong `In progress`; thời gian còn lại do app đoán; nút tốn model call mà không qua Estimate; cuộn ngang ở 820 px.
- Mỗi bước: unit test cùng diff, `bash scripts/check`, test plan trình duyệt ở 820 và 1180 px. Dữ liệu preview (`preview_seed.py`) cần thêm: một tập đang chuẩn bị, một chờ duyệt, một chờ quota, một lỗi, một vừa xong.

## 7. Không làm trong P23

Chạm đúp để tua, đặt người nói khi toàn màn hình, nhớ chế độ phát (HANDOFF mục "Player còn thiếu"); thông báo ngoài app; đổi nội dung trang Activity; duyệt nhiều tập một lượt.
