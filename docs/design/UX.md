# UX — luồng dùng và nguyên tắc giao diện

> Trạng thái: **Draft v0.31** · 2027-01-01 · Nền cho dựng giao diện. Nguồn: lời mô tả của admin ngày 2026-11-16 (mục 1–2), các bất biến trong `AGENTS.md`, và các quyết định ở SPEC #26. Quyết định: SPEC #25, #26, #29, #31, #32, #35, #36, FR-10.4, FR-10.5, FR-22; ADR-17, ADR-19; `docs/DECISIONS.md` D-09, D-11, D-12. Wireframe: [wireframe-v2.md](wireframe-v2.md) (v2.5); prompt vẽ: [wireframe-prompt.md](wireframe-prompt.md). **Khi wireframe và tài liệu này khác nhau, tài liệu này thắng.**
> v0.31 (D-34, SPEC v0.35, đích chưa code): thêm 6.11 (theo dõi việc theo tập, trang tập một player); menu `Review` thành `Suggestions`. Mục 4.2, A.1, A.2 đã theo P23a; mục 4, 6.5, A.4 tả bản trước P23b cho tới khi P23 xong.
> v0.30 (D-28, SPEC v0.34, đích chưa code): viết lại 6.10.5 thành một luồng có điểm dừng (hỏi theo người → một lượt kiểm → kết quả); thẻ giọng của 6.10.2 lùi về mục phụ; 6.10.3 theo luồng đó.
> v0.29 (D-25): 6.10.5 mẫu giọng dùng chung cả series; thêm duyệt nhiều tập và chỉ hỏi người mới.
> v0.28 (P22c2, P22d, SPEC #38, D-22, đích chưa code): viết lại 6.10.3 (lối vào `Review first, then translate`, sửa giọng rồi dịch lại cả tập) và 6.10.5 (enrollment hỏi theo người).
> v0.27 (P21, SPEC #36, D-12, thiết kế đích chưa cài): thêm mục 6.9 cho nhận diện người nói (phương án B): `Detect speakers` là công tắc trong Settings (tự bật mặc định khi engine `ready`, tắt kèm lý do khi thiếu điều kiện; không nút thủ công trên trang Tập), hộp Estimate của Translate/Retranslate hiện thêm dòng thời gian CPU (`0 calls`) cho tập chưa có track, Activity thêm job `speakers` và nhãn `Waiting · speakers`, việc sửa tên cụm (P21b) đặt trực tiếp trên trang Tập/Unit và không đẩy vào `Review`/`Glossary → Triage`; cập nhật §5 và Phụ lục B.
> v0.26 (P20, D-09, thiết kế đích chưa cài): thêm mục 6.8 cho tab `Glossary` hợp nhất: một bản nháp chung cho List, Relations và Timeline với thanh đáy dính nói đủ trong một phiên (dòng impact trực tiếp từ route lưu hàng loạt, số xung đột còn lại, số đề xuất đang chờ), Scope X-ray ngay trong tab, thông báo không chặn "Glossary updated" khi glossary đổi lúc nháp đang mở mà hợp nhất không xung đột, thẻ xung đột (`Keep mine` / `Take theirs`) khoá Save cho tới khi giải hết, ca 409 hẹp, giới hạn của thẻ nhân vật; thêm hàng "Glossary workspace" ở Phụ lục A.3 và liên kết ở mục 8.
> v0.24 (P19d, SPEC #32, D-05): hộp vàng Bootstrap trên trang Series đồng nhất số tập với nút dịch cả series (chỉ đếm và chỉ chọn tập có phụ đề nguồn theo ngôn ngữ đích đang mở, ghi chú phụ số tập chưa có phụ đề nguồn), nói đúng trạng thái thật khi `pending = 0` (đang chạy job, Story memory tắt, hay 0 đề xuất), đổi nút `Continue` thành `Auto-request remaining N…` bắt buộc qua hộp Estimate/Confirm (có cảnh báo cam khi glossary rỗng) và chạy `auto_request` ngay khi xác nhận; thêm dải `Hold again` kèm tuỳ chọn mặc định bật huỷ các job `origin = policy` đang chờ của series. v0.23 (P19a, P19b, SPEC #31, D-04): nhóm `2. Translation` của Settings gom mọi ô chọn model (chuyển `memory_model` và `summarize_model` từ nhóm 5 lên nhóm 2), hiện placeholder động nêu tên model đang kế thừa, bảng tóm tắt chỉ đọc `Active models by task` (7 vai trò) và cảnh báo khi đổi `gst_model` mà còn ô phụ trống hoặc trùng `gst_fallback_model`; `EstimateSheet` và `ExtractSheet` ghi tên model thực chạy cạnh từng nhóm lời gọi (`Translate (est.)` / `Judge (est.)`, `Extract facts`, `Condense story`) kèm `Total calls (est.)` khi có ≥ 2 nhóm; trang `Characters` chuyển `Aliases` từ `Voice` lên `Name` (một ô duy nhất, lưu `glossary.characters[].aliases` và đồng bộ `card.aliases` khi có Voice), chặn danh xưng chung (`Mom`, `Dad`, `Sir`…) lúc sửa nhưng hiện cảnh báo cam không chặn trên các rule `Forms of address` cũ; `Forms of address` gom nhóm và `Clean up duplicates` gộp các giai đoạn liền kề cùng chữ qua `aliases`. v0.22 (P18, SPEC #29): phản hồi UX đợt 1–2 — Review không tự gọi `dry_run` trên mọi thẻ (tính khi mở "Affected translations", Edit hoặc Accept all), accept song song không mất thao tác, thẻ `address_rule` theo cặp có thể nhiều giai đoạn hoặc đề xuất đổi (`change_from`); Translate selected dùng `mode: auto` tách Dịch mới / Dịch lại kèm xác nhận ghi đè; Glossary tách `Terms | Forms of address` bằng SegmentedControl có ô lọc, gom cặp theo `from`, nút dọn trùng, thanh Save/Discard dính đáy (sticky safe-area); Characters gom xưng hô theo cặp kèm `from–until`; điều hướng Library nhớ chỗ cuối, Home lưu lọc trên URL và khôi phục cuộn, trang Series có tab Suggestions. v0.14: sau review wireframe v1: giao diện React, bỏ Stale khỏi Home, bỏ nút Check, Estimate/Confirm, banner toàn cục, Inherit và Style cấp tập, Settings 7 nhóm. v0.15: các mặc định đã vẽ thành quy tắc (SPEC #26 điểm 12). v0.16: iPad cầm dọc nên khổ chính là dọc (SPEC #26 điểm 13); Import YAML chốt; wireframe v2.1 đã sửa các sai lệch của v2 nên bỏ Phụ lục C. v0.17: đã kiểm code cho sáu điểm còn mở (kết quả ở PLAN P12b); mục 8 chỉ còn ý tưởng chưa quyết; Memory và Specials after không có dòng impact ở v1 (SPEC #26 điểm 14). v0.18: ghi lại nút **Download golden set** của trang Insights (đã có trong code): mục 6.6 và Phụ lục A.6b; không đổi hành vi. v0.19: nút **Golden set** trên mỗi dòng ngôn ngữ mở một bottom sheet có **Download** và **Copy** (giống Export YAML), để dòng ngôn ngữ không bị chật; thêm wireframe Insights (mục 5b của wireframe-v2.md). v0.20: Insights có một cửa sổ thời gian, mũi tên so kỳ trước và số cue đã sửa theo ngôn ngữ; mục 6.7 Research terms (P16): nút trên Glossary, hộp Estimate riêng, thẻ Review có nguồn, Auto kèm Undo, ngân sách theo series; thêm wireframe Review (mục 5c). v0.21 (SPEC #28): research tự chạy khi bật `research_enabled`, không theo `auto_request`; ô auto-accept của Estimate là `auto_accept_terms`; Estimate của Translate tách dòng lời gọi extract (6.4); Phụ lục B thêm `research_enabled`.
> Giao diện viết bằng **tiếng Anh** (khớp arr stack); tài liệu này bằng tiếng Việt, các nhãn UI giữ nguyên tiếng Anh.

## 1. Người dùng và bối cảnh

Một admin duy nhất (chủ homelab). Mở console **trong Organizr, trong một iframe, trên iPad** (cảm ứng, không hover, không dùng thanh địa chỉ), cùng các app arr khác. Không muốn một trang riêng cho nó. Bazarr chỉ cho biết một mục đang *missing*, không cho biết vì sao (không tìm thấy, đang tải, hết hạn mức), nên admin chuyển việc kiểm tra sang console này.

## 2. Việc cần làm, theo tần suất

| # | Việc | Tần suất | Ghi chú |
|---|---|---|---|
| 1 | "Series hay phim này đã có phụ đề tiếng Việt chưa?" | Thường nhất, trước mỗi lần xem | Trả lời bằng **một màn hình**, theo tên. Hiện chỉ đến được bằng Library → series → tập. |
| 2 | Chưa có thì bấm **Translate** (cả tập, mùa hay series) | Khi cần | Không có hàng đợi request cần duyệt. Việc bấm *là* sự chấp thuận. |
| 3 | Xem phim, thấy phụ đề dở, quay lại **cải thiện** | Sau khi xem | Lỗi thường gặp: dịch sai, dịch dở, sai idiom, máy móc. Đây là lỗi **cấp style**, không phải vài câu lẻ. |
| 4 | Thiết lập series mới: glossary, style, thẻ nhân vật | Khi có series mới | Làm một lần cho mỗi series. |
| 5 | Theo dõi việc đang chạy, xử lý job lỗi hoặc chờ quota | Thỉnh thoảng | Là việc theo dõi, không phải điểm bắt đầu. |
| 6 | Duyệt đề xuất glossary và thẻ nhân vật (P13) | Khi có đề xuất | Chỉ duyệt đề xuất, không duyệt job. |

## 3. Nguyên tắc

1. **Hỏi theo tên, không theo hàng đợi.** Trang vào là danh mục series và phim lấy từ Bazarr, có ô tìm. Dashboard và Queue lùi xuống vai trò theo dõi.
2. **Mỗi trạng thái đi kèm đúng một việc kế tiếp.** Một dòng không bao giờ chỉ là nhãn: nó có nút (Translate, Retry, Improve…) hoặc nói rõ phải chờ gì.
3. **Không có gì tự chạy khi admin chưa bấm.** Không tự ghi đè, không tự dịch lại. Stale chỉ là cờ. `auto_request` là tính năng nâng cao, tắt mặc định, và không nằm trên đường đi chính (không hiện trên Home).
4. **Xem giá trước khi trả.** Chi phí **đã biết thì hiện luôn**, không bắt bấm nút kiểm: số bản dịch sẽ stale hiện thành một dòng cập nhật khi chỉnh form (mục 6). Chi phí **chỉ biết khi hỏi** (số lời gọi) hiện trong hộp Estimate (mục 6.4).
5. **Sửa từ rộng đến hẹp.** Lỗi chất lượng đi từ style của series → thử → so sánh cả tập → tên và xưng hô → từng câu. Công cụ rộng nằm trước, công cụ hẹp là phụ (và vẫn nuôi few-shot).
6. **Cảm ứng là chính.** Không chức năng nào chỉ hiện khi rê chuột; vùng bấm ≥ 44 px; **khổ chính là DỌC** (~820 px, iPad cầm dọc), khổ ngang ≥ 1024 px là khổ phụ cùng bố cục. Dưới 1024 px mọi bảng rộng (cue, address rules, Try 20 lines, Compare, providers) thu về **thẻ xếp dọc**, thân trang không cuộn ngang (thanh tab được cuộn trong chính nó); xác nhận dùng dialog hoặc bottom sheet (không popover, vì chạm ra ngoài là đóng); điều hướng bằng `#hash` chạy trong iframe.
7. **Ít điều khiển, mở dần.** Style hiện bốn lựa chọn chính (Formality, Tone, Swearing, Idioms and wordplay), phần còn lại (giới hạn phụ đề, honorifics, ghi chú) nằm sau "More". Settings là các nhóm gập, hai nhóm đầu mở sẵn.
8. **Từ vựng arr stack, tiếng Anh, ngắn.** Một trạng thái một nhãn trong toàn bộ giao diện (mục 5). Tên trạng thái nội bộ (`pending`, `deferred`, `processing`) không lên giao diện.
9. **Mọi nút tốn quota đi qua Estimate/Confirm** (mục 6.4). Ngoại lệ duy nhất: **Try 20 lines** (≈ 1 lời gọi, ghi ngay trên nút, chạy luôn) vì nó là bước thử rẻ đứng trước mọi thứ đắt.
10. **Điều gì làm mọi job dừng thì phải thấy ngay**, không nằm sâu trong Settings hay Activity: banner toàn cục (mục 4.2).
11. **Duyệt cạnh hình và tiếng** (P22): câu hỏi về người nói, xưng hô, thời gian trả lời bằng một nút phát, không bằng chữ.
12. **Duyệt theo mẫu, không theo điểm:** một quyết định sửa nhiều câu, thẻ ghi "fixes N lines"; mục tiêu một tập dưới 10 quyết định.
13. **Sửa như soạn văn bản:** vào chế độ sửa, sửa bao nhiêu cũng được, một Save hoặc Discard, có Undo.
14. **Chọn, không gõ:** thời gian từ player hoặc picker, người từ khuôn mặt, lý do từ chip. Gõ chỉ để viết bản dịch.
15. **Nói ngôn ngữ người dùng:** "Who is this voice?", không phải `S1 · votes`.
16. **Ba cách làm, ba lối** (không chặn; chuẩn bị rồi dịch; sửa khi xem): không bắt ai đi qua lối mình không cần.
17. **Chỉn chu là tiêu chí nghiệm thu:** segmented control ôm nội dung (≤ 480 px, quá 4 lựa chọn thì dùng menu), danh sách quá 8 mục có ô tìm, mỗi màn hình có trạng thái trống, đang tải, lỗi.

## 4. Cấu trúc trang (đích)

```
Home (search + list of series and movies)          nav: Library · Activity · Insights · Settings   (+ Review khi P13)
 ├─ filter chips: All · Missing Vietnamese · Running · Failed · Ignored
 ├─ [TV] row → Series page
 │    ├─ Episodes     (per-episode status + next action; Translate season / series)
 │    ├─ Style        (axes · Try 20 lines · Compare a whole episode)      ← nút "Improve" ở dòng tập dẫn vào đây
 │    ├─ Glossary     (Terms · Forms of address)
 │    ├─ Characters   (Name · Voice)
 │    ├─ Context      (story memory: which episodes have facts)
 │    └─ Episode page (Subtitles · Corrections · Retranslate · History · Context · Style override)
 └─ [MV] row → Unit page (cùng layout Episode page; không có bộ chọn tập, không có tab Context)
Activity  = Queue + provider health + quota   (dải trạng thái chạy cũng hiện trên Home)
Review    = suggestions inbox (P13, xong 2026-11-17), badge on nav; mục nav ẩn cho tới khi máy đã đề xuất gì đó
Insights  = số đo của worker (P15): chất lượng (tỉ lệ cue bạn phải sửa, repair, dịch lại, CPS, dòng dài), theo model và prompt version,
            điểm A/B theo style, hàng đợi, quota, chi phí mỗi tập, độ tin cậy, từng ngày; cuối trang là "Your corrections":
            Look at my edits và tải bộ golden của từng series. Chỉ đọc, không tốn lời gọi model; khổ dọc, thẻ xếp chồng, không CDN
Settings  = 7 nhóm gập (mục 4.1); Backups và Logs là hai trang riêng, mở từ nhóm Maintenance
Login     = trang tĩnh riêng, ngoài giao diện chính (mục 7)
```

- **Gỡ:** Bazarr wanted và Media scan (đã định gỡ khi Library đủ dùng, PLAN P10 việc treo 2).
- **Hạ cấp:** Dashboard thành dải trạng thái trên Home và trang Activity; `auto_request` vào header của trang series và nhóm Library của Settings.
- **Gộp:** Glossary, Style, Characters và Memory thành các tab của trang series thay vì trang rời; ngôn ngữ đích là một bộ chọn trên trang series, ẩn khi chỉ có một.
- **Phim:** bấm [MV] vào thẳng trang Unit (cùng layout trang tập: Subtitles · Corrections · Retranslate · History · Style override). Glossary và Style cấp phim mở từ trang Unit. Tab Context không hiện vì memory chỉ áp dụng cho tập của series.
- **Tên tab Style / nút Improve:** tab là danh từ (**Style**, giống Glossary, Characters); **Improve** là nút hành động ở dòng tập và trên Home, bấm vào mở tab Style.

### 4.1 Settings: 7 nhóm, Save theo nhóm

Mỗi nhóm là một thẻ gập có nút **Save** riêng, hiện trạng thái *unsaved changes* và chặn rời trang khi còn thay đổi chưa lưu. Cài đặt có hiệu lực ngay khi lưu (không cần khởi động lại). **Connections** và **Translation** mở sẵn; năm nhóm còn lại gập. Kiểu, mặc định và giới hạn từng trường ở Phụ lục B.

Từng trường của mỗi nhóm (nhãn, kiểu, mặc định) ở Phụ lục B. Ở đây chỉ ghi hành vi của nhóm:

| # | Nhóm | Hành vi |
|---|---|---|
| 1 | Connections | `llm_base_url` chỉ hiện khi provider là OpenAI-compatible. Mỗi khoá hiện 4 ký tự cuối và trạng thái `ok`/`invalid`/`exhausted`, có nút **Test**; Test thành công đưa khoá về `ok` (không cần nút "reset" riêng) |
| 2 | Translation | Model chọn từ danh sách `GET /api/gemini-models`. **[Đổi]** (v0.23, P19a) Gom toàn bộ các ô chọn model (`gst_model`, `gst_fallback_model`, `memory_model`, `summarize_model`, `research_model`, `judge_model`) về nhóm này để phân bổ quota và lưu ở một chỗ (*Lý do:* để `memory_model`/`summarize_model` ở nhóm 5 gập mặc định làm admin đổi `gst_model` sang model mạnh mà không thấy các tác vụ đọc phụ trợ bị kéo theo). Mọi ô model phụ để trống hiện placeholder động nêu rõ tên model đang kế thừa (vd `Same as Default (gemini-3.8-flash)`, `Same as Memory (gemini-3.1-flash-lite)`). Ngay dưới cụm chọn model là khối chỉ đọc **Active models by task** liệt kê đủ 7 vai trò (`Translate`, `Strong fallback`, `Extract facts`, `Condense story`, `Suggest from facts`, `Web research`, `LLM judge`) kèm nhãn kế thừa `(uses Default model)` / `(uses Memory model)` / `(uses Extract facts model)` hoặc `Off`. Khi đổi `gst_model` mà còn ít nhất một ô phụ trống (hoặc đang dùng model khác mặc định mà ô phụ trống), hiện `Alert` vàng nêu tên các tác vụ sẽ chạy chung model đó; khi `gst_fallback_model == gst_model`, báo rõ Strong model sẽ được xoá về chế độ một tầng khi lưu |
| 3 | Library | `auto_request` là mục nâng cao, nhãn nói rõ "off by default; translates missing items of chosen series without asking". `media_roots` ở lại (dọn file bỏ qua mọi thư mục media) |
| 4 | Queue and quota | `quota_reset_tz` là múi giờ **nửa đêm của provider** (Gemini: `America/Los_Angeles`), không phải múi giờ của admin; có chú thích |
| 5 | Story and style | |
| 6 | Maintenance | Nút **Clean up now** (xem trước rồi xác nhận); liên kết tới **Backups** và **Logs**, hai trang riêng luôn mở được, không giấu |
| 7 | Security | Là form riêng, không phải cài đặt |

`scan_limit` được gỡ cùng hai trang Media scan và Bazarr wanted (cả hai route `/api/scan` và `/api/wanted` đều đọc nó): PLAN P12b.

### 4.2 Banner toàn cục và dải trạng thái

Dưới thanh nav, trên mọi trang:

| Điều kiện | Banner | Nút |
|---|---|---|
| Một khoá bị từ chối (`invalid`) hoặc model lạ (`ModelNotFound`); job `waiting · provider` | *"Gemini rejected the API key. Jobs are waiting."* (đỏ) | **Open Connections** |
| Danh mục ở trạng thái `kept` (Bazarr không đọc được, trả rỗng hoặc ít hơn bất thường) | *"Bazarr could not be read. Showing the library as of {synced_at}. {warning}"* (vàng) | **Sync now** |
| Phiên hết hạn (một lời gọi `/api/*` trả `401`) | Lớp phủ chặn, không phải banner: *"Your session expired."* Giữ nguyên bản nháp đang sửa | **Sign in** (mục 7) |

**[Đổi]** (v0.31, P23a) Dải trạng thái đếm job không còn; thay bằng nút `In progress` ở góc phải menu (mục 6.11). *Lý do:* số job không nói tập nào tới đâu. Cuối tấm `In progress` giữ tuổi catalog (`Synced 2m ago`), provider đang `exhausted` hoặc breaker mở (kèm `until`) và `Open Activity`. Hết quota ngày là trạng thái bình thường (job `Waiting · quota`), không lên banner.

## 5. Trạng thái và việc kế tiếp (một nhãn một nghĩa)

Nhãn lấy **nguyên văn từ SPEC FR-14.5** và ghép từ ba trục độc lập, như "Missing · Requested" hay "Translated · Waiting". UX chỉ thêm cột "việc kế tiếp". Khi FR-14.5 đổi thì bảng này đổi theo.

**Trục nội dung (phiên bản)**

| Nhãn | Nghĩa | Việc kế tiếp |
|---|---|---|
| Missing | Bazarr liệt kê thiếu và không có phiên bản `current` | **Translate** nếu có phụ đề nguồn; nếu không, ghi "no source subtitle" và chờ Bazarr |
| Translated | `current` do máy dịch | **Improve** |
| Edited | `current` có chỉnh tay | History |
| External | File đích không do hệ thống tạo (Bazarr tải, admin bỏ vào) | **View**; dịch lại sẽ giữ file đó làm một phiên bản |
| Removed | Admin đã xoá phụ đề đích; không tự yêu cầu lại | Hai việc khác nhau, hai nút: **Restore** (revert về phiên bản đã xoá, tức thì, không tốn lời gọi) và **Translate again** (job mới, tốn lời gọi, qua Estimate) |
| Stale | Luật, glossary, style hoặc facts đổi sau lúc dịch | **Retranslate** (qua Estimate). Chỉ hiện ở trang Series và trang tập, **không** hiện số hay chip ở Home |
| Outside profile | Ngôn ngữ đích ngoài profile của Bazarr (FR-14.6, SPEC viết "Ngoài profile") | **Translate** |

**Trục công việc (job)**

| Nhãn | Nghĩa | Việc kế tiếp |
|---|---|---|
| Requested | Có job `queued`, chưa chạy (không có thực thể "request" riêng: Requested chỉ là nhãn của job `queued`, SPEC #13) | Cancel |
| Running | Đang dịch, có tiến độ | Stop |
| Waiting · `quota` | Hết quota ngày; chờ đến mốc reset | Không cần làm gì; hiện giờ chạy lại |
| Waiting · `provider` | Khoá bị từ chối, model lạ hoặc breaker đang mở | Khoá hoặc model bị từ chối: sửa trong Settings, job tự chạy lại. Breaker đang mở: chỉ cần chờ |
| Waiting · `context` | Chờ facts của tập trước | Nút "Request that episode" (qua Estimate nếu có thể tốn lời gọi) |
| Waiting · `speakers` | Chờ job `speakers` gắn nhãn người nói cho tập (P21a) | Không cần làm gì; hiện mốc hết hạn chờ (`speaker_wait_minutes`), quá hạn tự dịch không nhãn |
| Waiting · `settle` | Phụ đề nguồn vừa đổi, chờ ổn định | Không cần làm gì |
| Waiting · `rate` | Provider bận, thử lại sau ít giây | Không cần làm gì |
| Failed | Lần thử gần nhất lỗi do chính job, có lý do | **Retry** (qua Estimate) |

**Trục quyết định**

| Nhãn | Nghĩa | Việc kế tiếp |
|---|---|---|
| Ignored | Admin bảo đừng dịch | Stop ignoring |

**Huy hiệu của phiên bản (không phải nhãn của một mục):** *Candidate* là bản chưa ra đĩa (variant, hoặc kết quả bị chặn ghi đè). Nó hiện trong History và trên trang Compare, với nút **Compare** và **Use this version**. FR-14.5 chưa liệt kê nó vì nó là trạng thái của một phiên bản, không phải của (unit, ngôn ngữ).

**Tên trạng thái của hàng đợi trên Activity** dùng cùng nhãn: *Requested · Running · Waiting · Failed · Done · Cancelled* (không dùng `pending`, `deferred`, `processing`). *Cancelled* gom job admin hủy khi chưa chạy và job Stop khi đang chạy: worker giữ một trạng thái `cancelled` cho cả hai.

**Mục Bazarr không còn liệt kê:** series hoặc phim mà Bazarr ngừng liệt kê vẫn hiện trong Library khi worker còn giữ unit của nó (bản dịch, lịch sử), với nhãn *No longer in Bazarr*. Nó không bao giờ được tính là Missing và không có nút Translate. Mục mà worker chưa giữ gì thì không hiện. Trên trang series, một tập Bazarr không còn liệt kê mà chưa có file ghi *Not translated* (không bao giờ *Missing*) và chú thích *no longer in Bazarr*; trang tập không nhắc điều này (nó chỉ nằm ở danh sách).

Chưa nói được "Missing vì sao" ở phía Bazarr (không tìm thấy, đang tải, vượt hạn mức): worker chưa đọc lịch sử hay trạng thái provider của Bazarr (SPEC #25.6).

**Một dòng Home** gồm: huy hiệu loại ([TV] hoặc [MV]), tên, số tập (series) hoặc nhãn trạng thái (phim), số **Missing** và số **Running/Waiting** nếu có (số **Failed** chỉ khi đếm được rẻ, mục 8), và **một** nút việc kế tiếp. Chọn nút theo thứ tự: có Failed → **View failed**; còn mục Missing **chưa có job mở** → **Translate missing** (qua Estimate); còn lại → **Improve**. Mục đã có job Requested, Running hoặc Waiting thì không có nút Translate (nút đó sẽ tạo job trùng). Không có số Stale, không có `auto_request`.

## 6. Các luồng chính

### 6.1 Luồng "cải thiện" (việc 3)

Tên trục trên giao diện là tên đang dùng trong form Style (`static/js/views/style-form.js` hiện tại); trường API và tài liệu dùng tên ở cột giữa. Không dùng tên thứ ba nào trong UX.

| Nhãn trên giao diện | Trường (API, SPEC FR-18.2) | Giá trị |
|---|---|---|
| Formality | `formality` | casual · neutral · formal |
| Tone | `tone` | chữ tự do |
| Swearing | `profanity` | keep · soften · remove |
| Idioms and wordplay | `localization` | literal · balanced · adapt |
| Dialect | `dialect` | north · south · neutral |
| Honorifics (anime) | `honorifics` | keep · translate |
| Characters per second · Longest line · Lines per cue · Fast dialogue | `max_cps` · `max_line_length` · `max_lines` · `allow_condense` | số · số · số · có/không |
| Notes | `notes` | chữ tự do |

Bốn lựa chọn chính là **Formality, Tone, Swearing, Idioms and wordplay**; phần còn lại nằm sau "More".

**Inherit.** Mọi trường của style đều tuỳ chọn và xếp tầng (language < preset < series < episode < character card). Mỗi Segmented Control có ô **Inherit** ở đầu và là mặc định khi trường chưa đặt; một trục đã đặt thì lưu ở đúng tầng đang sửa. Khi một trục đang Inherit, ô hiện giá trị đang hiệu lực ("Inherit · now Neutral"), lấy từ `effective`. Giao diện **không** biết một giá trị đã đặt đến từ tầng nào (API chỉ trả giá trị gộp), nên không có nhãn "from: Series".

1. Mở series → tab **Style** (hoặc bấm **Improve** ở dòng tập). Thấy preset, các lựa chọn chính, và **dòng impact** (mục 6.2).
2. **Try 20 lines** (nút ghi "≈ 1 call") với lựa chọn đang chỉnh: cạnh nhau **Now** và **With this style** (thẻ xếp dọc ở khổ dọc, bảng ở khổ ngang). Chưa tốn gì ngoài một lời gọi và không ghi gì. Tập mẫu là tập đầu tiên có bản dịch; admin đổi được tập và các cue mẫu.
3. **Series chưa có tập nào được dịch** (series mới, việc 4): Try 20 lines lấy 20 cue đầu của tập đầu tiên có phụ đề nguồn; bảng chỉ có hai cột **Source** và **Preview**, ẩn cột Now.
4. Ưng ý thì **Save** (xác nhận theo mục 6.2).
5. Cần so với cả tập thì **Compare on a whole episode** (qua Estimate): chọn tập, đặt nhãn; job chạy nền và kết quả là bản **Candidate** xuất hiện trong History của tập, mở được trên trang Compare.
6. Trên trang Compare, **Use this version** (cả bản variant): hộp xác nhận có checkbox mặc định bật **[x] Also apply this variant's style to the series** (lấy preset và style từ `params.variant`), kèm dòng impact của chính style đó. Tắt checkbox thì chỉ đổi bản dịch của tập. Chọn từng cue (**Apply picked cues**) không có checkbox này vì bản ghép không thuộc một style nào.
7. Retranslate các tập stale, từng tập một, khi admin muốn (qua Estimate).
8. Còn vài câu sai: vào trang tập, sửa câu (khoá và làm ví dụ cho các tập sau).

**Style cấp tập.** Trang tập có tab **Style** (ghi đè style của series cho riêng tập đó, `GET/PUT /api/units/{id}/style`), cùng form, mọi trục mặc định Inherit, ghi rõ "Overrides the series style for this episode only". Style rỗng thì bỏ ghi đè.

### 6.2 Tác động stale hiện trực tiếp (thay nút Check)

Khi admin chỉnh form Style hoặc Glossary (và khi đổi thẻ nhân vật), giao diện gọi `dry_run` (chỉ đếm, **không tốn lời gọi model**, không ghi) và hiện một dòng cập nhật: *"Saving flags 12 episodes stale."* hoặc *"No translation is affected."* Có debounce; trong lúc tính hiện *"Checking…"*. **Save** chỉ hiện hộp xác nhận (bottom sheet) khi N > 0: *"Saving flags N episodes stale. Nothing is retranslated."*; N = 0 thì lưu luôn. Không còn nút Check riêng.

**Bản nháp chưa lưu** của mọi form (Style, Glossary, Characters, và từng thẻ của Settings) hiện chỉ báo *Unsaved changes* và chặn rời trang bằng bottom sheet *Stay on page / Discard & leave*.

**Chính sách của series (header trang series):** `auto_request` lưu ngay khi chạm (không làm bản dịch nào stale). **Memory** và **Specials after** lưu bằng nút **Apply**, vì đổi chúng có thể làm bản dịch stale (API nói rõ); hai trường này **không có dòng impact ở v1** (API không có `dry_run` và chưa có hàm tính stale theo chính sách ứng viên; để v1.1, SPEC #26 điểm 14). Cạnh nút Apply chỉ ghi "Existing translations are flagged Stale, never redone".

### 6.3 Glossary và Characters: phân biệt khái niệm

Dữ liệu có hai nơi riêng (bảng glossary và bảng thẻ nhân vật); giao diện tách theo **việc admin muốn làm**, không theo bảng:

- **Glossary** = quy tắc cứng, luôn thắng mọi style: **Terms** (source → target, `locked`, ghi chú, khoảng hiệu lực từ–đến theo tập) và **Forms of address** (`address_rules`: ai gọi ai thế nào, từ tập hoặc timecode nào).
- **Characters** = mỗi nhân vật một thẻ gồm hai phần: **Name** (tên gốc, tên dịch, **bí danh tên riêng `aliases`**, giới tính, mô tả ngắn; đây là `characters` của glossary) và **Voice** (cách nói, câu cửa miệng, câu mẫu, ghi đè style, "luôn đưa vào prompt"; đây là thẻ nhân vật). **[Đổi]** (v0.23, P19b) Chuyển `Aliases` từ `Voice` lên `Name` thành **một trường duy nhất** (*Lý do:* biến thể tên riêng như `Carolyn Miller` là danh tính nhân vật dùng cho cả lọc phạm vi prompt lẫn dọn trùng glossary, để ở `Voice` buộc tạo `CharacterCard` rỗng và làm rơi `characters[].aliases` của glossary khi lưu): mở form đọc hợp nhất `entry.aliases ∪ card.aliases`, lưu vào `glossary.characters[].aliases` và đồng bộ sang `card.aliases` nếu nhân vật có Voice. Form tạo/sửa nhân vật chặn danh xưng chung (`Mom`, `Dad`, `Sir`, `Honey`… theo ngôn ngữ nguồn) ở cả `Source name` lẫn `Aliases` và chặn alias trùng nhân vật khác (hiện lỗi đỏ dưới ô, tắt nút Save); dữ liệu cũ trong DB vẫn đọc bình thường và hiện cảnh báo cam trên thẻ `PersonCard` / `AddressCard` để admin dọn dần. Ở **Forms of address**, gom nhóm cặp và nút **Clean up duplicates (N)** nhận biết `aliases`: hai rule viết bằng tên chuẩn và alias (vd `Malcolm ↔ Caroline Miller` và `Malcolm ↔ Carolyn Miller`) gom vào cùng nhóm mang tên chuẩn (ghi chú `written via alias: …` trên thẻ alias); bấm Clean up duplicates chuẩn hoá về tên chuẩn và gộp các giai đoạn liền kề cùng chữ xưng hô, còn cặp khác chữ xưng hô thì giữ nguyên kèm huy hiệu `Conflicting stages` để admin tự chọn.

Tab Glossary **không** có sub-tab Characters. **Import YAML** là bottom sheet: dán văn bản hoặc chọn tệp (đổ vào ô chữ), dòng impact trực tiếp, lỗi nêu đường dẫn sai (`terms[0]: missing required field 'target'`); nội dung cũ vào History. Lưu một thẻ ghi vào cả hai nơi trong **một** yêu cầu (`PUT …/characters`, một transaction; v0.25 sửa câu cũ "hai yêu cầu"). Dòng impact hiện là tổng hai `dry_run` (glossary + card), nên đếm trùng tập bị cả hai làm stale; sau P19b mỗi lần sửa `aliases` đổi cả hai nơi nên số bị nhân đôi. **[Đổi]** (v0.25, [REVIEW-P19-P20.md](REVIEW-P19-P20.md)) Dòng impact lấy từ `dry_run` của chính `PUT …/characters` (hợp tập stale, không cộng). Cách xưng hô chỉ sửa ở **Forms of address** (glossary thắng mọi tầng): thẻ nhân vật **không có ô nhập `address`**, chỉ hiện bản tóm tắt chỉ đọc (kể cả rule trong glossary đang viết bằng `aliases` của nhân vật đó) có liên kết sang đó. Thẻ đã lưu sẵn `address` thì hiện chỉ đọc dưới phần Voice.

### 6.4 Estimate/Confirm: những nút phải đi qua

Hộp Estimate là dialog hoặc bottom sheet có **Cancel** và **Confirm** (không popover). Nó hiện: số job, số cue, số lời gọi ước tính **kèm tên model thực chạy theo từng nhóm tác vụ** (**[Đổi]** v0.23, P19a: đổi nhãn chung `Model calls (est.)` thành tên tác vụ `Translate (est.): N calls · <model>` hoặc `Judge (est.): N calls · <model>`, hiện riêng `Extract facts: N calls · <extract_model>` và `Condense story: N calls · <summarize_model>` khi > 0, và thêm dòng `Total calls (est.)` ngay trước `Calls left today` khi có từ hai nhóm lời gọi trở lên), `calls_left_today` (nếu có trần), `paused_until` (nếu đang hết quota), thời gian và giờ xong dự kiến.

| Nút | Ước lượng lấy từ | Có sẵn? |
|---|---|---|
| Translate (tập, mùa, series, tất cả), Translate again | `POST /api/jobs` với `estimate_only`; dòng dịch hiện `Translate (est.): N calls · <model>`; khi memory bật, số lời gọi **extract** (`Extract facts: N calls · <extract_model>`, P15g) và số lời gọi **nén tóm tắt cũ** (`Condense story: M calls · <summarize_model>`, P19c) hiện thành dòng riêng khi > 0, kèm `Total calls (est.)`, và thời gian dự kiến tính tổng các lời gọi này. Khi `research_enabled` bật thì thêm một dòng chữ, không có số: "Research may run once for this series afterwards (budget X of Y used)" | Có (`Estimate.model`: P19a) |
| Retranslate cả tập | `POST /api/jobs` với `mode: replace`, `estimate_only` | Có |
| Retranslate theo dải cue hoặc thời gian | `POST /api/units/{id}/retranslate` với `estimate_only` (số cue của dải, số lời gọi và `model`); số cue khoá giữ lại vẫn tính ở giao diện | Có |
| Retry một job, **Retry All Failed** | `POST /api/queue/retry` với `estimate_only` và `job_id`, `job_ids` hoặc `all` (retry một job đã ở tầng `strong` hiện `gst_fallback_model`) | Có |
| **Extract facts** (tab Context) | số tập có phụ đề nguồn mà chưa có facts, mỗi tập một lời gọi kèm tên model thực chạy (`N calls · <extract_model>`); từ `GET /api/series/{id}/memory` | Có (`extract_model`: P19a) |
| **Compare on a whole episode** (variant) | `POST /api/units/{id}/variant` với `estimate_only` (cue, lời gọi và `model` của một tập) | Có |
| **Ask the judge** (trang Compare) | `POST /api/units/{id}/versions/{v}/judge` với `estimate_only` (`Judge (est.): N calls · <judge_model>`) | Có |
| **Auto-request remaining N…** (mở khoá Bootstrap của series, P19d) | `PUT /api/catalog/series/{id}/bootstrap` với `estimate_only: true` (số tập bị giữ của series, lời gọi dịch/`extract`/`summarize` kèm model, trần `auto_request_daily_cap`, và cảnh báo cam khi glossary rỗng; xác nhận chạy `auto_request` ngay) | **Mới** (P19d) |
| Request that episode (Waiting · context) | như Translate | Có |
| Try 20 lines | ≈ 1 lời gọi, ghi trên nút | Ngoại lệ, không có hộp |

### 6.5 Trang tập (Episode / Unit page)

> **[Đổi]** (v0.31, P23b, chưa code): các tab thay bằng ba chế độ quanh một player và tấm trượt, mục 6.11. *Lý do:* mỗi tab có video riêng, đổi tab là mất chỗ đang xem. Luật của từng phần dưới đây giữ nguyên.

- **Header của bản Current:** trạng thái, version, origin, model, thời gian; nút **Remove output** (xoá file phụ đề đích, có xác nhận, nói rõ "the version stays in History and can be restored") nằm ở đây, **không** nằm trên dòng của một phiên bản trong History.
- **Subtitles:** bảng gốc–dịch (`#`, timecode, Source, Target) và khoá cue; ở khổ dọc là thẻ (tiêu đề `#` và timecode, rồi Source, rồi Target). Tìm theo text và nhảy theo timecode. **[Đổi]** *(P22a)* **Edit mode** (mục 6.10.1) thay cho sheet sửa từng cue; nhảy bằng picker phút thay cho ô gõ thời gian. Cue đã sửa bị khoá; bỏ khoá = gỡ correction đó. Không hiện chi tiết gộp lần sửa.
- **Corrections:** danh sách (term, address, note, cue_edit), thêm mới, phạm vi episode/forward/series.
- **Retranslate:** phạm vi (cả tập, dải cue, dải thời gian), chọn correction đính kèm, thêm correction mới; qua Estimate, nói rõ kết quả **ghi đè ngay** file đích và bản cũ ở lại trong History. Dải cần bản dịch hiện có cùng số cue (nếu không: báo lỗi rõ).
- **History:** mỗi phiên bản có version, trigger, origin, status, model, tokens, thời gian, `params`. Hành động theo dòng: **Restore**, **Compare** và **Use this version** (cho Candidate), diff. Không có "Remove output" ở đây.
- **Context:** hai cột `used` (bối cảnh đã dùng để dịch) và `now` (bối cảnh nếu dịch lúc này), gồm **các section chữ của story memory** (mỗi section có tiêu đề và nội dung), cờ `changed` và các tập thiếu. Không có version glossary hay style ở đây. Không có lý do cụ thể "stale vì glossary hay style" (chưa có dữ liệu).
- **Style:** ghi đè cấp tập (mục 6.1).

### 6.6 Export và tải file trong iframe

Tải bằng `blob:` có thể bị iOS chặn trong iframe (mục 7). Mọi thao tác xuất (**Export YAML** của glossary, **Export job spec**, tải backup) dùng **liên kết do server phục vụ** (có `Content-Disposition`), không tạo `blob:`. Bản xuất dạng chữ (YAML, job spec) có thêm nút **Copy** (nếu iframe không cho ghi clipboard thì hiện ô văn bản chọn-tất-cả để chép tay); backup `.zip` chỉ có liên kết tải, không có Copy.

**Bộ golden** của một series (trong "Your corrections" ở cuối trang Insights, mỗi ngôn ngữ của series một nút **Golden set**) mở một **bottom sheet** giống Export YAML, để dòng ngôn ngữ không chật:

- **Download** là một liên kết `<a>` tới `GET /api/series/{id}/golden?lang=<lang>&download=1`, server trả file đính kèm `<series-key>.<lang>.golden.json`; không tạo `blob:`.
- **Copy** lấy văn bản JSON của bộ golden bằng `GET /api/series/{id}/golden?lang=<lang>` (cùng nội dung, không có `download=1`) rồi ghi vào clipboard. Trong lúc lấy hiện *Copying…*; xong thì `role="status"` báo *Copied {cues} cues*. Nếu iframe không cho ghi clipboard, hoặc việc lấy lỗi, thì hiện ô văn bản chọn-tất-cả để chép tay (lỗi lấy hiện `Alert` đỏ).
- Mọi nút trong sheet cao ít nhất 44 px. Chỉ đọc, không tốn lời gọi model nên không có Estimate/Confirm.

Chính nút **Golden set** trên dòng chỉ mở sheet; nó không tải gì.

### 6.7 Research terms (P16)

Tra tên riêng và thuật ngữ trên web (Google Search grounding) rồi đổ kết quả vào Review. Không thêm màn hình hay mục nav.

- **Điểm bấm:** (P16 đã làm: một thẻ **Research terms** ở đầu tab Glossary của series, trên trình soạn glossary; phim không có.) nút **Research terms (N)** trên thanh nút của tab Glossary, `N` là số term xuất hiện ở ≥ 2 tập mà chưa có trong glossary (đếm cục bộ, nguyên tắc 4). Dải trạng thái dưới thanh nút theo mẫu Extract facts: đang chạy (Stop), chờ quota, xong (Open Review →), lỗi (Retry). Mọi trạng thái đều có việc kế tiếp (nguyên tắc 2).
- **Tắt có lý do:** `N = 0` ("No unmapped terms found"); provider `openai_compat` ("Web research requires Gemini", cố định); hết ngân sách ("Research budget reached for this series", gỡ bằng Settings → Translation). Hai lý do sau có liên kết Settings.
- **Estimate (nguyên tắc 9):** số term, số lời gọi (1 tìm kiếm + 1 trích xuất; một lời gọi tìm kiếm có thể chạy nhiều truy vấn nên số lời gọi là ước), model của từng lời gọi, ngân sách đã dùng và sau lần chạy, `calls_left_today`, và ô *Auto-accept terms with 2+ independent sources* (mặc định theo `auto_accept_terms`, không có công tắc riêng của research; bỏ tích chỉ áp cho lần này).
- **Ngân sách `research_max_calls_per_series`:** tính theo series, cộng dồn suốt đời series (chưa có cửa sổ thời gian); mặc định 10; muốn không trần phải bật *No cap*.
- **Tự chạy (nguyên tắc 3, v0.21 theo SPEC #28):** khi `research_enabled` bật (mặc định tắt), research tự chạy **một lần** cho series ngay sau khi một job dịch trích được facts mới và có term ≥ 2 tập, không phụ thuộc `auto_request`; chạy trước các tập dịch còn chờ của series đó, nên một lần bấm Translate series chạy đủ A–Z. Ở Activity nó là một job riêng, nhãn kind `research`, origin `facts` (không phải `policy`, để không tính vào `auto_request_daily_cap`), các nhãn trạng thái chuẩn của mục 5 (Requested · Running · Waiting · Failed · Done · Cancelled) với Stop/Retry; tính vào ngân sách. Research lỗi không làm tập nào ngừng dịch. Tắt `research_enabled` thì chỉ chạy khi admin bấm nút.
- **Kết quả:** vào Review với nhãn **Research** (khác Facts và Your edits), kèm danh sách nguồn lấy từ grounding metadata (tên miền, mở tab mới), không có `confidence` mà có số nguồn. Term đủ ≥ 2 nguồn độc lập và đang bật auto_accept thì tự áp dụng, có nhãn **Auto** ở History và nút **Undo** nói rõ số tập sẽ stale. Tự áp dụng chỉ đánh cờ stale, không dịch lại (nguyên tắc 3).

### 6.8 Glossary workspace (P20): một bản nháp, đủ thông tin trong một phiên

> **Đã cài (2026-11-29, P20a):** một tab `Glossary` với `View` = `List · Relations · Triage (N)` (`Timeline` và `Matrix Grid` thuộc P20c). List chia ba phần `Characters · Terms · Forms of address` (`?section=`) thay vì một danh sách lọc, cả ba và Relations dùng **một** nháp gồm glossary và thẻ, một Save. Thanh `Scope` + X-ray + `Why these?`, làm mờ mục ngoài tập và `Only active in …`, huy hiệu `Conflict/Updated/New/Edited`, dải "Glossary updated" có `Details`, thẻ xung đột có `Undo`, thanh đáy hai hàng với chip, `Discard` hỏi lại, hộp ba nút khi rời nháp sang Triage. Khác bản vẽ: `Auto-mirror` đặt ngay vào ô trống kèm dòng "Suggested" thay vì chỉ xem trước; huy hiệu `New/Edited` hiện cả khi chưa chọn Scope.
>
> **Đã cài (2026-11-30, P20c):** `View` có thêm `Timeline`, và từ 1024 px Relations có nút chuyển `Cards | Matrix Grid`. **Timeline** (chỉ series; phim không có câu chuyện nên chỉ báo dùng List): mỗi cặp là một làn các giai đoạn theo thứ tự câu chuyện, `Changed pairs (N) | All pairs (M)` (mặc định `Changed` nếu có, không thì `All`), thanh phân đoạn phủ trục các tập của catalog kèm danh sách `1. Start → S01E06 00:32:10`, mỗi giai đoạn có hai ô `self–other`, `Move boundary…` (không có ở giai đoạn đầu), `Remove stage` (giai đoạn duy nhất thì là `Delete`), `Split stage` nhập mốc `S01E06` hoặc `S01E06 00:32:10`; mốc không hợp lệ hiện lý do ngay ô nhập, Enter bấm nút, sau khi tách hoặc dời thì tiêu điểm về tên làn. Mốc phải nằm sau tập đầu tiên (không để giai đoạn trước rỗng). Thu phóng: ô `Zoom` (chỉ khi có từ 2 mùa) chọn mùa, rồi ô `Episode` chọn một tập của mùa đó; làn không có giai đoạn nào trong phần đã chọn bị ẩn. Ghim `📍 S01E06 · cue 4` là các khoảnh khắc `relationship_events` (độ tin cậy ≥ 0,8) giữa hai nhân vật của làn; số cue có sẵn từ một lần đọc nhẹ không mở phụ đề, **chạm ghim mới đọc giờ** của đúng tập đó (một lần) rồi cho `Split stage at S01E06 00:32:10` hoặc `Split stage at the start of S01E06` khi không có giờ. Dời mốc để lại một dòng ngay trong làn: "Moving the start of stage 2 from S01E02 to S01E05 flags S01E02, S01E03, S01E04 Stale when you save" (tập nằm giữa hai mốc, tập chứa một mốc có giờ tính cả tập; quá 4 tập thì rút thành `S01E02 to S01E09 (8 episodes)`); dòng này mất khi làm thao tác khác trong làn, còn con số tập `Stale` của cả nháp vẫn ở thanh đáy. Mọi chỉnh sửa Timeline là cùng nháp với List và Relations, một Save, không gọi mô hình. **Matrix Grid:** tối đa 8 nhân vật có nhiều cặp nhất ở hai trục, ô `(A, B)` hiện cách A gọi B ở giai đoạn muộn nhất (`×N` khi cặp có N giai đoạn), chạm ô mở `PairEditor` trong một sheet, ô `+` (chưa có cặp) tạo cặp trong nháp. Trong thẻ Relations, các giai đoạn của một đối tác xếp theo `from` chứ không theo thứ tự lưu.

Thiết kế đích của tab `Glossary` sau khi gộp (P20a, [P20-GLOSSARY-WORKSPACE.md](P20-GLOSSARY-WORKSPACE.md), `docs/DECISIONS.md` D-06 và D-09). Chưa cài; mục này là cái cài phải khớp. Wireframe: [wireframe-v2.md](wireframe-v2.md) mục 2f. Mục 6.3 vẫn đúng cho tới khi P20a xong.

**Việc, một câu.** Admin vừa có đề xuất mới (Research hoặc Bootstrap) mở tab Glossary của một series, sửa vài term, nhân vật và cặp xưng hô rồi bấm **một** Save; trong lúc sửa họ cần biết bốn điều mà không rời bản nháp: mục này có vào prompt của tập đang nhìn không (Scope X-ray), còn bao nhiêu đề xuất chưa duyệt, Save sẽ làm bao nhiêu tập stale, và glossary có vừa bị ai đổi dưới chân mình không. Đường phổ biến nhất: chọn `At SxxEyy` → sửa vài mục ở `List` hoặc `Relations` → đọc dòng impact → Save.

Không có lời gọi model nào ở đây (nút **Research terms** vẫn qua Estimate riêng, 6.7), nên không có hộp Estimate; Save chỉ có hộp xác nhận stale của 6.2.

**[Đổi]** (v0.26, D-09) Ba chỗ khác với 6.2 và 6.3:
- Save của `List`, `Relations`, `Timeline` đi qua **một route lưu hàng loạt** (glossary, `cards[]`, `delete_cards[]`, một transaction), không còn một `PUT …/characters` cho mỗi nhân vật. Dòng impact là **một** số đếm hợp tập stale của `dry_run` của chính route đó (không cộng). *Lý do:* sửa ba nhân vật không phải bấm ba lần và không đếm đôi tập stale.
- Khi glossary đổi lúc nháp đang mở, màn hình **hợp nhất ba bên** (6.8.5, 6.8.6) thay cho ý "chỉ cảnh báo khi rời nháp là đủ" của quyết định D-09 lúc đầu. *Lý do:* cảnh báo khi rời không chặn được auto accept của Research, Triage hay tab khác ghi vào giữa lúc sửa; một lỗi 409 bắt "tải lại" thì người dùng không đủ thông tin để quyết định, còn thẻ xung đột đưa đủ ba giá trị.
- Rời nháp bẩn để sang `Triage` hỏi **ba** nút (Stay / Discard / Save), không phải hai như 0e. *Lý do:* `Triage` ghi thẳng DB, nên nháp phải xong trước (REVIEW W8); Save ở đó vẫn thấy dòng impact.

#### 6.8.1 Thứ tự từ trên xuống (khổ dọc ~820 px)

1. Header series, thanh tab (4 tab), hàng nút (Research terms, Clean up, More).
2. **Thanh ngữ cảnh chung**: dòng `Scope` (bộ chọn tập + ô tìm), dòng **X-ray** (một dòng tóm tắt + nút `Why these?`), dòng `View` (`List · Relations · Timeline · Triage (N)`).
3. **Vùng thông báo** (trong luồng, ngay dưới dòng `View`, chỉ ở ba góc nhìn có nháp): thông báo "Glossary updated" (6.8.5), rồi bảng **Conflicts** (6.8.6) khi có xung đột. Cả hai nằm trong luồng trang, **không dính**: phần dính chỉ có thanh ngữ cảnh ở trên và thanh đáy, để không ăn thêm chiều cao iPad dọc trong khung Organizr. Vì thế mỗi mục bị đổi mang huy hiệu `Updated` hoặc `Conflict` ngay trên hàng của nó, và thanh đáy luôn nói số xung đột còn lại.
4. Nội dung góc nhìn đang chọn.
5. **Thanh đáy dính** (safe-area), chỉ hiện khi nháp có thay đổi: trạng thái, số xung đột còn lại, số đề xuất đang chờ, dòng impact, `Discard`, `Save` (6.8.4).

**Tab thứ cấp (folder tab).** `View`, mục của List (`Characters · Terms · Forms of address`), `Cards · Matrix Grid`, `Deck · List · History` của Triage và `View` của glossary phim dùng một kiểu tab hồ sơ, khác tab route gạch chân phía trên: một dải nền nhạt có đường chân; mỗi tab rộng theo chữ của nó (không kéo giãn hết chiều ngang); tab đang chọn có viền ba cạnh, góc trên bo tròn và liền với nội dung bên dưới; tab khác chữ mờ, ngăn bằng gạch dọc ngắn. Màn hẹp thì nhãn dài xuống dòng thứ hai; không tab nào bị cắt hay đẩy khỏi màn hình. Mỗi tab ≥ 44 px. *Lý do:* segmented control kéo hết chiều ngang chia ô không đều và cắt mất nút khi màn hẹp.

Góc nhìn `Triage` không có nháp và không có thanh đáy; vùng thông báo cũng không hiện ở đó (mỗi lần Accept đã có Undo và History riêng; thay đổi gom lại và hiện khi quay về một góc nhìn có nháp).

#### 6.8.2 Scope X-ray: cái gì đang hiệu lực cho tập này và vì sao

- **Chọn tập:** dòng `Scope` mở bottom sheet chọn `Whole series` hoặc một tập (mùa, tập, tên; danh sách có sẵn ở trang series). Lựa chọn lưu trên URL (`?scope=S02E04`) và sống qua mọi góc nhìn.
- **Dòng X-ray** (luôn hiện khi `Scope` là một tập): `11 of 76 rules reach this episode · cast 8`, nút `Why these?` (≥ 44 px). Khi `Whole series` thì dòng này ghi `All 76 rules`, không có nút.
- **Bottom sheet X-ray** (không rời nháp, đóng là về đúng chỗ): đầu sheet nói *"Reads the saved glossary, not your unsaved draft."*; phần **Cast** (tên và nguồn: TMDB hay facts); hai chip `Active (11)` / `Outside (65)`; mỗi mục một dòng kèm **lý do**: `in window` / `outside window (from S03E01)` cho term; `both in cast` / `Hal is not in the cast` cho cặp xưng hô; `no cast info, all rules apply` khi chưa biết cast của tập. Chạm một mục mở đúng thẻ của nó trong `List` (đóng sheet, giữ nháp).
- **Mục chưa lưu:** mục thêm hoặc đổi tên trong nháp chưa có trong dữ liệu server nên không có lý do; hàng của nó hiện `New` hoặc `Edited` và được tính là hiệu lực cho tới khi lưu. Sheet nói điều này một dòng.
- **Cast không biết** (`scope_known: false`, tập chưa có cache TMDB hay facts): dòng X-ray đổi thành `Scope unknown for this episode, all rules apply`, không có số `N of M`. Không gọi mạng, không tốn model (REVIEW W4).
- Ở hàng `List`, ô `[x] Only active in S02E04 (11)` lọc theo cùng tập; bỏ tích thì mục ngoài tập hiện mờ kèm nhãn `outside`.

#### 6.8.3 Đề xuất đang chờ, không phải đi tìm

- Số `pending` hiện ở **hai** nơi cùng nguồn: chip `Triage (N)` ở dòng `View` (luôn thấy) và nút `N pending suggestions →` trên thanh đáy (chỉ khi nháp bẩn và `N > 0`, để người đang sửa vẫn biết còn gì chờ). `N = 0` thì không hiện nút ở thanh đáy và chip chỉ ghi `Triage`.
- Chạm cả hai nơi đi tới `?view=triage`. **Nháp sạch:** đi luôn. **Nháp bẩn:** bottom sheet `Unsaved changes` có ba nút `Stay` · `Discard & open Triage` · `Save & open Triage`; sheet có dòng impact (đã đủ để xác nhận, không hỏi hai lần). Còn xung đột thì `Save & open Triage` tắt và sheet ghi `Resolve 2 conflicts first.`
- Phim lẻ (`MovieGlossary`) không có chip và không có nút này (không có Triage).

#### 6.8.4 Thanh đáy dính và dòng impact

Dòng impact là *Saving flags N episodes stale. Nothing is retranslated.* (6.2), lấy từ `dry_run` của route lưu hàng loạt (hợp tập stale), tính lại có debounce mỗi khi nháp đổi, và **nằm trong thanh đáy** nên thấy được ở cả ba góc nhìn, kể cả khi cuộn, không phải mở sheet hay tab nào khác.

Thanh có hai hàng. Hàng 1 là chip trạng thái (mỗi chip là nút ≥ 44 px): `● Unsaved · 5 changes`, `⚠ 2 conflicts left` (chỉ khi còn xung đột; chạm cuộn tới bảng Conflicts), `12 pending suggestions →` (6.8.3). Hàng 2 là dòng impact bên trái, `Discard` và `Save` bên phải.

| Trạng thái | Dòng impact | `Save` |
|---|---|---|
| Không thay đổi | thanh ẩn | (không có) |
| Đang tính | `Checking…` | bật; bấm thì mở hộp xác nhận ghi "count not ready" |
| N > 0 | `Saving flags N episodes stale. Nothing is retranslated.` | bật; bấm mở hộp xác nhận 6.2 |
| N = 0 | `No translation is affected.` | bật; lưu luôn |
| Lỗi `dry_run` | `Couldn't count affected episodes.` + `Retry` | bật; hộp xác nhận ghi `Some episodes may be flagged stale` |
| **Còn xung đột** | `Impact is counted once conflicts are resolved.` rồi `Resolve K conflicts to save.` | **tắt**; chip `⚠ K conflicts left` ở hàng 1 |

`Save` tắt vì xung đột luôn đi kèm lý do bằng chữ ngay trên thanh (iPad không có hover, nút tắt không tự giải thích). Các mục không xung đột vẫn sửa được bình thường. `Discard` luôn bật và mở bottom sheet `Discard N changes? [ Keep editing ] [ Discard ]` khi có thay đổi.

#### 6.8.5 Thông báo "Glossary updated" (hợp nhất không xung đột)

Nháp giữ `base` (glossary lúc mở hoặc lần hợp nhất gần nhất, kèm `version`).

- **Khi nào kiểm:** (a) tab lấy lại focus hoặc iframe hiện lại; (b) định kỳ **60 giây** khi tab đang hiện và có góc nhìn có nháp (đọc lại glossary, nhẹ vì nằm trong SQLite); (c) ngay sau mỗi Accept ở Triage (cùng tab hoặc trang Review ở tab khác); (d) khi mở tab (nháp khôi phục từ bộ nhớ trình duyệt cũng đối chiếu `version` của `base`); (e) ngay trước Save và khi route trả 409 (6.8.7).
- **Khi nào hiện:** `version` trên server khác `version` của `base`, hợp nhất ba bên theo khoá từng mục (Term theo `source`, Character theo `name`, AddressRule theo `(a, b, start)`, thẻ theo `name`) **không có xung đột**, và có ít nhất một mục khác thật sự (version nhích nhưng nội dung hợp nhất không đổi thì chỉ cập nhật `base` trong im lặng). Nháp sạch cũng hiện (danh sách đổi dưới mắt người dùng thì phải nói).
- **Hình dạng:** một dải thông tin (xanh, không phải đỏ hay cam), một đến hai dòng, trong luồng trang dưới dòng `View`: `ⓘ Glossary updated: +2 terms (Research). Your changes are kept.` kèm `Details` và `✕` (≥ 44 px). Không phủ lên nội dung, không chặn, không có đồng hồ tự đóng (người dùng cảm ứng dễ bỏ lỡ). Nhiều lần cập nhật liên tiếp **gộp** thành một dải với số cộng dồn (`+3 terms, 1 address rule changed (Research, Triage)`).
- **`Details`** mở bottom sheet liệt kê từng thay đổi từ bên kia: `+ Term`, `~ Rule`, `− Character`, mỗi dòng có nguồn (`Research`, `Triage`, `Console` cho tab khác, `Import`, `Restore`) và giá trị; dòng cuối: *"Your 5 edits are untouched."* Các hàng bị đổi mang huy hiệu `Updated` trong danh sách cho tới khi dải bị bỏ.
- **Khi nào biến mất:** người dùng chạm `✕`; Save thành công (nháp thành `base` mới); Discard; rời tab Glossary. Không biến mất khi đổi giữa `List`, `Relations` và `Timeline`. Nếu một lần cập nhật nữa đến thì dải cũ gộp vào dải mới (hiện lại nếu đã bỏ). Huy hiệu `Updated` đi cùng dải.
- **Nguồn của thay đổi** lấy từ `note` của lịch sử glossary; hiện chưa phân biệt Research (auto accept) với Triage (xem "Dữ liệu chưa có" ở hand-over). Thiếu nguồn thì ghi `another source`, không đoán.

#### 6.8.6 Thẻ xung đột

Xung đột là cùng một mục, cùng một trường, hai bên khác nhau (kể cả một bên sửa một bên xoá, và hai bên cùng thêm một khoá với nội dung khác). Quy tắc không ngoại lệ: **còn xung đột thì không Save được**, bất kể bên kia là auto accept, Triage, tab khác hay chính người dùng sửa trước. Không có "Save đè".

- **Chỗ ở:** bảng **Conflicts (K)** đầu vùng thông báo của cả ba góc nhìn có nháp; mỗi mục xung đột còn mang huy hiệu `Conflict` trên hàng của nó (chạm cuộn tới thẻ) để người đang ở `Relations` không phải đoán. Chip `⚠ K conflicts left` ở thanh đáy cuộn tới bảng này.
- **Một thẻ cho mỗi mục xung đột:** tiêu đề nói loại và tên (`Term "Krelboyne"`, `Forms of address Malcolm ⇄ Lois`), rồi ba hàng có nhãn, chỉ các trường thật sự xung đột: **Base** (lúc bạn mở), **Theirs** (kèm nguồn và thời điểm: `Research · 2 min ago`, `Triage`, `Another tab`) và **Mine** (nháp). Trường không xung đột của cùng mục vẫn hợp nhất tự động và không hiện trên thẻ.
- **Hai nút, mỗi nút ≥ 44 px, ở cuối thẻ:** `Keep mine` và `Take theirs`, kèm một dòng nhỏ nói **kết quả**: *"Keeps your edit"* / *"Uses their value"*; khi một bên đã xoá: `Keep mine (keeps the rule)` / `Take theirs (deletes it)` hoặc `Keep mine (deletes it)` / `Take theirs (keeps their edit)`. Một lựa chọn cho cả mục.
- **Sau khi chọn:** thẻ thu thành một dòng `✓ Krelboyne: kept mine   [ Undo ]` (còn mở lại được cho tới khi Save); số `K` giảm; nháp và `base` của mục đó cập nhật theo lựa chọn. Hết xung đột thì `Save` bật, dòng impact tính lại. Nếu `theirs` của mục đó đổi tiếp lần nữa trong lúc chờ thì lựa chọn cũ mất hiệu lực và thẻ mở lại.
- **Hai bên cùng xoá** hoặc cùng đổi ra giá trị giống nhau không phải xung đột (hợp nhất bỏ qua).

#### 6.8.7 Ca 409 hẹp và giới hạn đã biết

- Route lưu hàng loạt nhận `base_version` và trả 409 khi `version` của glossary đã nhích kể từ lần hợp nhất gần nhất (có ghi nền chen vào giữa lúc hợp nhất và lúc Save). Người dùng **không thấy "409"**: client đọc lại, hợp nhất lại trong im lặng. Có xung đột mới thì hiện thẻ (Save tắt như 6.8.4); không thì hiện (hoặc gộp vào) dải "Glossary updated"; nếu số tập stale không đổi so với số người dùng vừa thấy thì Save được thử lại **một lần** tự động, ngược lại dừng và để người dùng đọc dòng impact mới rồi bấm Save lần nữa.
- **Giới hạn:** thẻ nhân vật không có bộ đếm version. Ghi nền vào thẻ chỉ bị phát hiện khi so với dữ liệu đọc lúc hợp nhất; ở khe hẹp giữa hợp nhất và Save không có lưới 409 cho thẻ, người lưu sau thắng (D-09, "Giới hạn"). Giao diện không nói gì về khe này.

#### 6.8.8 Trạng thái khác và khổ ngang

- **Đang đọc lại glossary** (kiểm định kỳ): không hiện gì; chỉ khi lỗi mạng liên tiếp mới có dải cam `Couldn't check for glossary updates` kèm `Retry` (không chặn Save; 409 vẫn bảo vệ).
- **Series chưa có glossary** và nháp rỗng: không có thanh đáy; các góc nhìn hiện trạng thái rỗng riêng (P20-GLOSSARY-WORKSPACE.md mục 4).
- **Khổ ngang (≥ 1024 px):** thanh ngữ cảnh gom `Scope` và `View` thành một hàng; bảng Conflicts hiện thẻ xếp hai cột (base, theirs, mine cạnh nhau trong mỗi thẻ); thanh đáy một hàng (chip, dòng impact, nút). Không có thứ gì mới chỉ hiện ở khổ ngang.

### 6.9 Nhận diện người nói (P21, FR-22, D-12 — P21a–P21c đã code, chưa thử trên trình duyệt thật)

Mục tiêu: không thêm thao tác tay vào đường đi chính và giữ `Review` / `Glossary → Triage` thuần tuý cho quyết định cấp series.

1. **Settings (`Detect speakers`, P21a):**
   - Nhóm `1. Connections` thêm `speaker_engine_url` kèm trạng thái engine (`ready`, `no_engine`, `model_missing`, `unsupported`, `unhealthy`).
   - Nhóm `5. Story and style` thêm công tắc **Detect speakers** (`speaker_enabled`, mặc định bật khi engine `ready`) và `speaker_wait_minutes`. Khi trạng thái engine khác `ready`, công tắc bị **vô hiệu hoá và hiện rõ lý do ngay bên dưới bằng chữ** (không dựa vào hover).
   - Nhóm `6. Maintenance`: mục xem trước **Clean up now** đếm thêm `speaker_tracks` theo FR-13.
2. **Không nút thủ công trên trang Tập / Series (P21a):**
   - Admin vẫn chỉ bấm **Translate** / **Retranslate** / **Translate missing**. Tập chưa có `speaker_tracks` (khi `Detect speakers` bật và `ready`) tự xếp job `speakers` chạy trước.
   - `EstimateSheet` hiện thêm một dòng phụ `Detect speakers: N episodes · ~X min CPU · 0 calls` khi có tập cần chạy; nếu mọi tập đã có track hoặc tính năng tắt/không sẵn sàng thì giữ nguyên như cũ.
3. **Activity (P21a):**
   - Job `speakers` hiện trong cùng hàng đợi (`Detect speakers · <series> · SxxEyy`, nhóm `readsOnly`, không có Export job spec). Job dịch đang đợi hiện `Waiting · speakers` kèm mốc hết hạn chờ.
4. **Sửa tên cụm giọng ngay trên trang Tập / Unit (P21b):**
   - Không tạo đề xuất trong `Review` hay `Glossary → Triage` (không ảnh hưởng badge nav và `Accept all`; dùng chung được cho cả phim lẻ).
   - Cụm đạt ngưỡng phiếu AV tự dùng tên gợi ý ngay; cụm dưới ngưỡng (và phim hoạt hình) giữ `S1, S2…`.
   - Khi cần chỉnh cho một tập cụ thể, admin mở mục **Speakers** trên trang Tập / Unit (thấy từng cụm, tên hiện tại, số phiếu và 3–5 cue mẫu kèm timecode), chạm chọn tên từ danh sách cast của tập (lưu vào `speaker_names`), rồi bấm **Retranslate**. Track xuất hiện muộn không đánh `Stale` bản dịch cũ.
   - **Đã làm (P21b):** tab **Speakers** nằm sau **Context** trên trang Tập và cả trang phim lẻ. Mỗi cụm là một thẻ: nhãn (`S1`), tên hiện tại, nguồn gốc của tên (`Set by you`, `Anonymous on purpose`, `Named by the faces`, `The faces were not sure`, `No name yet`), số cue và thời lượng, phiếu mặt (`Faces: Hal ×5`), 3–5 cue mẫu kèm timecode, ô `Name` + `Save name`, các nút cast (chạm một lần là lưu), `Anonymous` và `Back to automatic` (chỉ khi admin đã đặt tên). Nút cao ≥ 44 px. Chưa có track: nói rõ track được tạo khi tập được dịch với Detect speakers bật (hoặc chỉ về Settings khi tính năng tắt). Một dòng nhắc dưới tiêu đề: tên chỉ dùng cho lần dịch sau, bản dịch cũ không bị `Stale`. Cảnh báo vàng khi hơn 25% cue không có cụm nào (SRT không thuộc bản video này). Ngưỡng `speaker_min_votes`, `speaker_min_share` nằm ở nhóm `5. Story and style` của Settings.

### 6.10 Duyệt và sửa cạnh hình và tiếng (P22; 6.10.1 và 6.10.2 đã code, phần còn lại là đích)

Chẩn đoán, người đi trước và wireframe: [P22-REVIEW-UX.md](P22-REVIEW-UX.md).

#### 6.10.1 Edit mode (P22a, đã code, chưa thử trên iPad thật)

- `Edit` trên tab Subtitles (chỉ khi có bản dịch cùng số cue). Chạm câu dịch mở **vùng soạn** ở đáy, ngay trên bàn phím: source trên, Target dưới, `Prev · Next · Done`, `Unlock` khi câu đang khoá. Next qua được trang kế.
- Thanh đáy: `N changes · Undo · Discard · Save`; Discard hỏi xác nhận. Undo trả lại từng câu vừa sửa.
- `Save` hỏi `Save as a new version?` (`Cancel` · `Save new version`): mỗi lần lưu là một phiên bản mới, bản đang có còn trong History. Lưu xong vùng soạn đóng lại.
- Rời trang khi còn câu chưa lưu (tab khác, mục khác) hỏi `Leave without saving?` (`Stay` · `Leave`); tải lại hoặc đóng tab thì trình duyệt tự hỏi.
- Lọc `All · Edited (N)`; câu đã sửa mang nhãn `Edited`. Câu chưa lưu giữ trong `sessionStorage` và mở lại Edit mode.
- File đổi giữa chừng: thông báo, không ghi, câu đã gõ còn nguyên, câu đổi bên dưới hiện nội dung đang có trong file.
- Video lặp câu đang sửa và lọc `Flagged` thuộc P22f.

#### 6.10.2 Who is this voice? (P22c, đã code, chưa thử trên iPad thật)

Thay thẻ cụm của tab Speakers: ảnh mặt của những người có phiếu, `Listen 1–3`, nút tên chỉ của họ, `Both: split by line`, `Not sure`, `Other cast...` có ô tìm. Cụm đã chắc gói vào một dòng. Wireframe: P22-REVIEW-UX mục 5.5.

- "Đã chắc" = tên từ mặt đạt ngưỡng, hoặc admin đã trả lời (tên, `Not sure`, hoặc có câu đã tách). Thẻ admin đang làm không biến mất cho tới khi rời tab.
- `Listen` phát đúng câu (chừa 0,2 s hai đầu) trong một player dùng chung, dính đáy màn hình, có `Hide video`. Chưa có media: nói rõ và có nút `Prepare video` (CPU, không tốn model call).
- `Other cast...` nhận cả tên gõ tay (`Use “…”`, khi không có cast TMDB) và `Same person, no name` (ẩn danh như trước).
- **[Đổi]** (D-28): thẻ này chỉ còn trong mục phụ `Voices we couldn't place` của 6.10.5, với nhãn mới ghi ở đó.
- Tách theo câu: chọn giữa những người có phiếu; `Add a person` cho người khác; chạm lại tên đã chọn để bỏ.

#### 6.10.3 Review first, then translate (Prepare, P22d)

Đã code (P22d), chưa thử trên trình duyệt. Quyết định D-22, D-30. Đây là cách làm W2 "Duyệt một lượt rồi dịch". Hai lựa chọn nằm ở
đầu hộp Estimate của mọi nút Translate; các trang duyệt nằm ở `#/unit/:id/review`, mở từ dải `Ready for review` trên trang tập.

- **Lối vào (đã chốt):** nút Translate mở hai lựa chọn `Translate now` và `Review first, then translate`. Không có nút `Prepare` riêng và không hỏi "có enrollment không": lúc này chưa biết tập có mấy giọng khó.
- `Review first` → Estimate của phần chuẩn bị → chạy nền `media → speakers → extract → suggest` → trang tập báo `Ready for review`.
- Ba trang duyệt `Voices` (mục 6.10.5) → `Who talks to whom` (tính lại từ tên vừa khớp) → `New names and terms` → `Translate` (Estimate/Confirm). Không có engine thì bỏ trang Voices.
- `Continue` lúc nào cũng bấm được; rời giữa chừng thì quay lại đúng bước đang dở. Không job nào nằm chờ người duyệt.
- **Tập đã dịch (đã chốt):** tab Speakers chính là luồng 6.10.5, kết thúc bằng `N lines changed speaker` → `Retranslate episode…` (cả tập, Estimate/Confirm) hoặc `Keep current translation`. **[Đổi]** (D-28) không còn nút mở đầu `Fix voices and retranslate`, và phần này làm ở P22c3, trước P22d. *Lý do:* tab Speakers hiện cụt đường sau `Apply`.
- Đề xuất, chốt khi thiết kế P22d: báo `Ready for review` cả ở trang chủ; ghi nhớ lựa chọn lần trước làm mặc định.

#### 6.10.4 Watch và Fix trên player (P22e, P22f)

Tab `Watch` đầu trang tập. Wireframe: P22-REVIEW-UX mục 5.1 đến 5.3. Chưa có media: nói rõ đang tạo, hoặc nút tạo.

**Player (bản thử, D-33):** toàn màn hình là chế độ chính, nên phụ đề, thanh điều khiển, nút flag, hộp lý do và cột lời thoại đều
nằm trong khung được phóng to (không dùng lớp phủ hay portal của Mantine). Ba chế độ phát ngay trong player: `Line` (mặc định: phát
một câu rồi dừng; bấm Play nữa thì nghe lại câu đó), `Repeat` (lặp câu), `All` (phát liền). Nút câu trước, câu sau phát
ngay câu đó. Chạm một câu trong danh sách phát câu đó theo chế độ đang chọn. Mép trên: chế độ, số câu, flag,
danh sách; mép dưới: thanh tua rồi hàng nút; mỗi mép một nền. `⚑` flag câu đang hoặc vừa nói, bấm lại là bỏ; hộp
lý do hiện 8 giây, không dừng video, có `‹ ›` để chuyển flag sang câu bên cạnh khi bấm trễ. Phím: Space, ←/→ (2 s), ↑/↓ (câu),
`M` flag, `F` toàn màn hình. Khung không cho toàn màn hình thì có nút `Theater` phủ kín khung.

#### 6.10.5 Khớp theo giọng (P22c2 và P22c3, đã code, đã thử trên trình duyệt với dữ liệu fake; iPad chưa)

Dùng ở tab Speakers và ở bước Voices của `Review first`: cùng một luồng, chỉ khác nút cuối. Track chưa có vector: thay bằng
`Find voices again` (CPU, 0 call). Mọi bước dưới đây 0 model call; chỉ `Retranslate episode…` mở hộp Estimate.

**P22c3 (D-28): một luồng, ba bước, có điểm dừng.** Wireframe: [wireframe-v2.md](wireframe-v2.md) mục 3g.
**[Đổi]** so với bản P22c2 đã code. *Lý do:* bản đó đặt hai cách làm (theo câu và theo cụm giọng) chồng lên nhau, danh sách kiểm tự
thêm câu mới sau mỗi câu trả lời, và `Apply` xong không có bước kế tiếp.

1. **People — hỏi theo người.**
   - Chỉ hỏi người chưa có mẫu trong series, tối đa 5 người nhiều câu nhất, mỗi người tối đa 3 câu. Dòng đầu: `2 of 4 people`.
   - Một thẻ mở mỗi lúc. Trả lời xong (`All correct`, từng câu, hoặc `Skip`) thì thẻ thu thành một dòng **tại chỗ** và thẻ kế mở;
     chạm dòng đó để mở lại. Không thẻ nào biến mất khi đang làm.
   - Còn người khác: nút phụ `Ask about N more people`, không tính vào tiến độ.
   - `4 people recognized from earlier episodes` mở ra được: nghe từng câu mẫu và `Remove sample`.
2. **Check — một lượt cố định, tối đa 5 câu hỏi.**
   - Danh sách chốt lúc vào bước (`1 of 5`) và **không nhận thêm câu mới**. Sửa một câu thì khớp lại và số ở đáy đổi, danh sách thì không.
     Hết lượt: `Check done`; `Check 5 more` là nút phụ.
   - Mỗi câu hỏi nói rõ app đang nghĩ gì: `We think this is Hal` · `Correct` · `Change…`. `Change…` mở 3 gợi ý có ảnh và `Someone else…`.
   - Xếp trước, tối đa 3: nhóm câu mà hình và tiếng không khớp, gộp theo giọng và người. `14 lines: the picture says Hal, the voice
     sounds like Eric` · nghe 2 câu · `Hal` · `Eric`. Một lần trả lời cho cả nhóm; đây **không** phải mẫu (mẫu chỉ từ câu nghe từng câu).
   - Còn lại: các câu kém chắc nhất.
3. **Result — đi tiếp hoặc dừng.**
   - Tóm tắt theo **tên sẽ vào prompt**, cộng lại đúng bằng số câu của tập: `N named by you or by voice` · `N named from the pictures` ·
     `N without a name (translated without a speaker hint)`. Không dùng `unclear` hay `differ`.
   - Tập đã dịch: `N lines changed speaker since v2` → `Retranslate episode…` hoặc `Keep current translation` (tên được giữ cho lần dịch sau).
   - Chưa dịch: `Translate…`. Trong `Review first`: `Continue` sang bước kế.
   - 0 câu đổi: `Nothing changed since v2`, chỉ còn `Done`. Bundle của bản đang có không còn: `Can't compare with v2`, hai nút vẫn dùng được.

**Thanh đáy dính** ở bước 1 và 2: `214 of 260 lines named` và `Continue`. `Continue` lúc nào cũng bấm được; tên được áp khi vào Result
(không còn nút `Apply` riêng). `Undo matching` nằm ở Result. Chưa có mẫu nào thì vẫn tới Result, chỉ không khớp giọng.

**Mục phụ `Voices we couldn't place (N)`**, dưới luồng, đóng sẵn, không tính vào tiến độ:

- Chỉ chứa giọng admin chưa trả lời, mặt chưa chắc và **ít nhất nửa số câu** vẫn chưa có tên sau khi khớp. Câu đã xác nhận lẻ không làm
  giọng thành "xong"; câu khớp theo giọng thì được tính là đã có tên.
- Không có người nào để hỏi (mặt không nhận ra ai, phim hoạt hình): mục này mở sẵn và thay cho bước People.
- Thẻ dùng `Who is this voice?` với nhãn mới: `More than one person` (thay `Both: split by line`, hiện cả khi không có mặt nào, vì cụm đó
  vẫn có thể là hai người), `Leave unnamed` (thay `Not sure`). Bỏ `S16`, `NO NAME YET`, `THE FACES WERE NOT SURE`; ghi `18 of 20 lines have no name`.
- Đặt tên ở đây là cho **cả giọng** và thắng tên khớp; khi có câu đã khớp tên khác, nút nói rõ: `Name all 20 lines Hal (replaces 3 matched)`.
- Gợi ý tên lấy cả từ người mà các câu của giọng đó nghe giống nhất.

**Câu chỉ có nhạc** (mọi dòng có chữ đều mang `♪` hoặc `♫`): không hỏi, không làm mẫu, không vào lượt kiểm. Giọng chỉ gồm câu nhạc không có thẻ.
Câu **ngắn** thì vẫn có thể hỏi: `No.` dịch là "Không ạ" hay "Không" tuỳ ai nói với ai.

**Trạng thái:** đang tải (khung xám); chưa có media (`Prepare video`, các nút khác vẫn dùng được); lỗi lưu một câu (hiện trên thẻ đó, câu còn
nguyên); không có gì để hỏi (vào thẳng Result). Rời tab rồi quay lại trong cùng phiên trình duyệt: về đúng bước và đúng lượt kiểm.
Khổ ngang: hai cột trong thẻ người (ảnh bên trái, câu bên phải), không thêm gì mới.

**Dữ liệu:**

| Cần | Nguồn |
|---|---|
| Người cần hỏi, câu, gợi ý, ảnh, người đã nhận ra | Có (`voice match`); thêm số câu của mỗi người, trần 5 người, câu mẫu của người đã nhận ra |
| Nhóm hình và tiếng không khớp, kèm số câu; trả lời cho cả nhóm | Mới |
| Số câu theo nguồn tên, cộng đủ cả tập | Mới |
| `N lines changed speaker` | Mới: so nhãn sẽ dùng với nhãn trong bundle của bản đang có |
| Giữ lượt kiểm khi rời tab | Tính (`sessionStorage`, theo track) |

**Phải thấy / không được thấy (QA):**

- Trả lời hết lượt kiểm thì thấy `Check done`; không câu nào tự thêm vào. Mỗi câu hỏi kiểm có tên app đang chọn.
- Luồng chính tối đa 10 quyết định cho phần Voices (5 người + 5 câu hỏi; `All correct` là một quyết định).
- Không thấy `S1`…, `unclear`, `differ`, `cues` hay thẻ giọng nằm lẫn trong luồng chính.
- Trên tập đã dịch, từ Result luôn có đường dịch lại hoặc giữ nguyên; không job nào được tạo trước khi xác nhận Estimate.
- Ba số ở Result cộng lại bằng số câu của tập.

**Đã làm (P22c3, 2026-12-28; chưa thử trên trình duyệt thật):** luồng trên, thay khối `Name lines by voice`. Khác với hình vẽ:
`Review` người đã nhận ra chỉ đọc và `Remove sample`, chưa nghe được câu của tập khác; mục phụ có thêm `Show all N voices` để sửa giọng
đã tự đặt tên (khi không còn giọng nào thiếu tên, nút mang tên `All voices`); giọng admin đặt tên có câu lệch hẳn không còn được báo;
thanh đáy thôi dính khi video đang hiện.

**Ảnh đi với tên (P22c2, đã deploy 2026-12-25; người dùng xác nhận chạy được, UX còn vấn đề, xem `docs/HANDOFF.md`).** Vai phụ (Farmer, Sheriff) không nhận ra bằng tên, và hàng 12 nút cho
mỗi câu làm rối. Vì vậy mỗi câu chỉ đưa tối đa **3 gợi ý có ảnh**; mọi người còn lại nằm trong bảng chọn.

```
▶ 0:14:05  until the investigators sign off on the accident report.
[▣ Farmer]  [▣ Hal]  [▣ Sheriff #1]   Someone else…

┌ Who speaks line 212? ──────────────────────── ✕ ┐
│ ▶ 0:14:05 until the investigators sign off…     │
│ [ ▣ ]   [ ▣▫]   [ SH ]   [ ▣ ]   [ ▣ ]        │
│ Farmer  Joe     Sheriff  Lois    Hal            │
│ [ Pick from the cast or type a name ]  [ Use ]  │
└─────────────────────────────────────────────────┘
```

- **Gợi ý:** tên app đề nghị (và tên admin đã đặt cho cả giọng), rồi người câu nghe giống nhất, mặt của giọng đó, người xuất hiện
  nhiều nhất trong tập.
- **Ảnh:** mặt cắt từ chính tập (đúng tạo hình); không có thì ảnh diễn viên TMDB; không có nữa thì chữ cái đầu. Ảnh trong nút 32 px,
  không làm nút cao thêm.
- **`Someone else…`** mở bảng dưới: ảnh 96 px, người xuất hiện ít đứng trước (vai chính admin đã nhớ tên), rồi diễn viên còn lại
  của tập có ảnh. Người có cả hai ảnh hiện thêm ảnh TMDB nhỏ ở góc, để thấy khi mặt cắt nhầm người. Chạm một người là trả lời và
  đóng bảng. Không có công tắc ẩn ảnh: bảng lớn chỉ hiện khi gọi.
- iPad không gọi ra TMDB: máy chủ tải ảnh hộ.

**Mẫu dùng chung cả series (đã chốt, D-25):**

- Tập sau chỉ hỏi người chưa có mẫu: `4 people recognized from earlier episodes`, mở ra được để nghe và sửa.
- Duyệt nhiều tập một lượt (`Review first` trên trang series): trả lời một người một lần cho cả nhóm tập.
- Ứng viên vẫn là diễn viên có trong tập; bước nghe lại các câu kém chắc nhất giữ nguyên. Gỡ một câu đã xác nhận thì nó thôi làm mẫu.

### 6.11 Trang tập quanh player và theo dõi việc (P23, đã duyệt 2027-01-01, chưa code)

Chi tiết, trạng thái, dữ liệu, ảnh wireframe và điểm QA: [P23-EPISODE-PAGE.md](P23-EPISODE-PAGE.md). Tóm tắt:

- **Theo dõi việc (P23a):** sau `Confirm`, người dùng thấy ngay tiến độ. Trang tập có thanh bước (`Get ready` · `Find voices` · `Your review` · `Translate` ·
  `Watch`, chỉ vẽ bước có trong yêu cầu); mọi trang có nút `In progress` mở danh sách một dòng mỗi tập (`Needs you` · `Working` · `Waiting` ·
  `Finished today`); trang chủ hiện tối đa 3 dòng. Màu cam chỉ dùng cho việc cần người dùng. Bấm `Stop` khi job đang chạy thì thanh hiện `Stopping: the call that is running finishes first` và ẩn nút cho tới khi job dừng.
- **Trang tập (P23b, P23c):** một player, ba chế độ `Watch` · `Fix` · `Voices`, lượt duyệt dùng cùng player; các tab còn lại nằm trong nút ⋯, mở dạng tấm trượt.
- **Menu:** `Library · Suggestions · Activity · Insights · Settings`. `Review` = duyệt một tập; `Suggestions` = mọi đề xuất (trước là `Review`, `#/review` chuyển hướng).

## 7. Ràng buộc kỹ thuật cho iframe, đăng nhập và hết phiên

- Console không gửi `X-Frame-Options` hay `frame-ancestors`, nên nhúng được.
- Cookie phiên đang `SameSite=Strict`: chỉ chạy khi Organizr và console **cùng site** (cùng host, khác cổng vẫn là cùng site). Khác site thì Safari không gửi cookie. Đã làm (2026-11-17): biến môi trường `CONSOLE_COOKIE_SAMESITE=none` đặt cookie `SameSite=None; Secure` khi đứng sau HTTPS (proxy gửi `X-Forwarded-Proto: https`), còn qua HTTP thường thì rơi về `Lax` vì trình duyệt không giữ `None` thiếu `Secure`; mặc định vẫn `Strict`. Khi bật `none`, kiểm `Origin` của thao tác ghi là lớp chặn CSRF duy nhất.
- qBittorrent không chạy được trong Organizr vì tự chặn nhúng khung (clickjacking, CSRF, kiểm Host header). Các lựa chọn này nằm trong *Options → Web UI* của qBittorrent và có thể tắt; ghi ở đây vì admin đã nêu, chưa kiểm trên máy này.
- Tải file bằng `blob:` có thể bị iOS chặn trong iframe: xem mục 6.6.
- **Trang đăng nhập là trang tĩnh riêng**, không nằm trong gói React (ADR-17), để ngoại lệ duy nhất của middleware xác thực (`GET /login`, tài nguyên của nó, `POST /api/auth/login`) không đổi. Wireframe: tên đăng nhập, mật khẩu, **Sign in**; lỗi *Wrong user or password*, *Too many attempts, try again in 5 minutes*, và trường hợp console chưa có tài khoản (503 kèm hướng dẫn đặt `CONSOLE_USER`/`CONSOLE_PASSWORD`). Không có "quên mật khẩu" trên màn hình (đặt lại bằng `CONSOLE_PASSWORD_RESET=1`, ADR-7).
- **Hết phiên (401 trong iframe):** lớp phủ *"Your session expired"* với nút **Sign in** đưa khung hiện tại sang trang đăng nhập; sau đăng nhập quay về đúng `#hash` đang mở: giao diện lưu `location.hash` vào `sessionStorage` trước khi sang `/login`, trang đăng nhập đọc ra và đặt lại sau khi đăng nhập (phía client, server không đổi; chỉ nhận đường tương đối cùng origin). Bản nháp form đang sửa được giữ trong bộ nhớ trình duyệt để không mất.

## 8. Còn mở

Chỉ những điểm chưa có kết luận. Mọi điều đã chốt nằm ở nội dung các mục trên và ở SPEC #26; thiếu endpoint hay dữ liệu thì ở Phụ lục A.7, không nhắc lại ở đây. Sáu điểm "cần kiểm code" của v0.16 đã kiểm xong (2026-11-16, kết quả ở PLAN P12b) và đã vào nội dung các mục trên và Phụ lục A.7.

**Ý tưởng chưa quyết, không làm trong đợt này**

- **Unified Glossary Workspace 4 góc nhìn — chốt cho v1.1 / P20 (`docs/DECISIONS.md` D-06, chi tiết và wireframe ở [P20-GLOSSARY-WORKSPACE.md](P20-GLOSSARY-WORKSPACE.md)):** sau khi đóng P19, **gộp hẳn 3 tab `Glossary`, `Characters`, `Suggestions` vào 1 tab `Glossary` duy nhất** (trang Series còn 4 tab: `Episodes · Style · Glossary · Context`), dùng chung thanh **Scope Lens `Whole series | At SxxEyy`** (soi X-ray các mục thực sự đi vào prompt của tập sau lọc P19c) và 4 góc nhìn: **(1) `List`** (Characters + Terms, thẻ 2 dòng trên iPad dọc / bảng inline ở ≥ 1024 px), **(2) `Relations`** (Focus Matrix theo 1 nhân vật tâm + preset/nút `Auto-mirror` đảo vế `self–other`, bỏ đồ thị mạng nhện), **(3) `Timeline`** (chỉ hiện cặp đổi giai đoạn, thu phóng Mùa → Tập, gắn cờ sự kiện `📍` từ `facts.relationship_events`), **(4) `Triage`** (Flashcard duyệt nhanh theo thứ tự *Characters → Address → Terms*, 4 nút ngón cái ≥ 48 px + phím tắt `A/E/R/Space`). Triển khai cuốn chiếu `P20a (List + Relations + nhúng ReviewInbox)` → `P20b (Triage Flashcard)` → `P20c (Timeline + Matrix Grid)`. **Thiết kế của khung chung (một bản nháp, thanh đáy, Scope X-ray, thông báo "Glossary updated", thẻ xung đột) đã chốt ở mục 6.8 (D-09)**; phần còn ý tưởng là nội dung từng góc nhìn.
- **Duyệt và sửa cạnh hình và tiếng (P22, hướng chốt 2026-12-21 theo D-16; chi tiết vào mục 6.10 ở PLAN P22-0):** trang `Watch` có player, đánh dấu câu khi xem, chế độ `Edit` sửa nhiều câu một lần, duyệt theo mẫu thay cho từng điểm, thẻ "Who is this voice?" có mặt và nút nghe; xem lại quyết định "không sửa inline" của mục 6.5. Chi tiết, chẩn đoán và câu hỏi mở ở [P22-REVIEW-UX.md](P22-REVIEW-UX.md).
- Nút "Translate without prior context" cho job Waiting · context (cần kiểm hành vi chờ của Translate thủ công).
- "Open in Jellyfin": chưa có tích hợp nào.

---

## Phụ lục A. Nội dung từng màn hình và nguồn dữ liệu

Ký hiệu: **Có** = đã có endpoint; **Mới** = cần backend nhỏ (P12b); **Tính** = giao diện tự tính từ dữ liệu có sẵn.

### A.1 Shell (mọi trang)

| Hiển thị | Nguồn |
|---|---|
| Nav: Library · Suggestions (ẩn khi chưa có đề xuất, badge số `pending`) · Activity · Insights · Settings, nút `In progress` ở góc phải. **[Đổi]** (v0.22, P18e) Bấm **Library** mở lại đường dẫn cuối trong khu Library (`/library`, `/series/…`, `/unit/…`, lưu `sessionStorage`); bấm Library lần nữa khi đang ở trong khu Library thì quay về `/library`. | tĩnh |
| Banner toàn cục (mục 4.2) | `providers` (`state`, `reason`) và `key_warnings` ở `GET /api/status`/`/api/queue`; `status` và `warning` ở `GET /api/catalog/status` |
| Nút và tấm `In progress` (6.11); cuối tấm: tuổi catalog, provider exhausted/breaker kèm `until` | `GET /api/progress`, `GET /api/status` (`providers`), `GET /api/catalog/status` (`synced_at`) |
| Lớp phủ hết phiên | mọi `/api/*` trả `401` |

### A.2 Home

| Hiển thị | Nguồn |
|---|---|
| Khối `In progress` ở đầu, tối đa 3 dòng, ẩn khi không có gì | `GET /api/progress` |
| Ô tìm theo tên; chip All · Missing Vietnamese · Running · Failed · Ignored (v0.22, P18e: lưu trên URL `?q=&filter=` và khôi phục vị trí cuộn khi quay lại) | `GET /api/catalog` (số `failed` và `ignored` theo series: **Mới**, A.7) |
| Mỗi dòng series: huy hiệu, tên, số tập, `missing`, `open_jobs`, một nút việc kế tiếp | `GET /api/catalog` → `series[]` (`title`, `episodes`, `missing`, `open_jobs`) |
| Mỗi dòng phim: huy hiệu, tên, nhãn trạng thái, một nút | `GET /api/catalog/movies` → `items[].targets[].text` |
| Nút Sync now | `POST /api/catalog/sync` |
| **Không** hiện: Stale, `auto_request`, poster, năm | |

### A.3 Series page

| Phần | Hiển thị | Nguồn |
|---|---|---|
| Header | tên, bộ chọn ngôn ngữ đích, `auto_request` (Default / On / Off), Memory (Default / On / Off), `specials_after` (một tập, vd `S02E05`); `auto_request` lưu ngay, Memory và `specials_after` lưu bằng Apply (mục 6.2). **[Đổi]** (v0.24, P19d) Hộp vàng **Bootstrap** khi `locked = true` chỉ đếm tập có phụ đề nguồn theo ngôn ngữ `lang` đang mở (`held_by_lang[lang]`, khớp số `missing` của nút dịch cả series; ghi chú phụ `{no_source} episodes have no source subtitle yet` nếu > 0), hiện đúng câu giải thích & nút chính theo 4 trạng thái (`pending > 0` → `Review suggestions (N)`; đang chạy job đầu → `View in Activity`; Story memory tắt → nhắc bật Story memory + `Open Glossary`; đã chạy xong mà 0 đề xuất → `Open Glossary`), và đổi nút phụ `Continue` thành **`Auto-request remaining N…`** (hoặc `Auto-request N without glossary…`) mở hộp Estimate/Confirm có cảnh báo cam khi glossary rỗng và kích hoạt `auto_request` ngay khi xác nhận. Khi `released = true` và `relockable = true` (v0.25: server tính `is_locked(released=false)`; series vẫn bật `auto_request`), hiện dải **`Hold again`** kèm bottom sheet có hộp tích mặc định bật `[x] Also cancel {K} queued auto-request jobs` khi `K > 0` (K không gồm job của tập bootstrap). Sau Confirm của `Auto-request remaining N…`, nếu server trả `started: false` thì hiện "Starts with the next library sync (a few minutes)" | `GET /api/catalog/series/{id}`, `GET /api/series/{id}/memory`, `PUT …/policy`, `PUT …/bootstrap` (`estimate_only`, `cancel_queued_policy`: **Mới**, P19d), `PUT …/memory` |
| Episodes | season, episode, title, nhãn trạng thái ghép, **một** nút; với mỗi `target`: content, job, wait, stale, version, model, `missing_units`, `updated_at`, `modified_outside`; chọn nhiều (**Translate selected** dùng `mode: auto`: tách Dịch mới / Dịch lại trong Estimate, hỏi xác nhận ghi đè khi có ≥ 1 tập dịch lại, P18c); Translate season/series (Estimate) | `GET /api/catalog/series/{id}`, `GET /api/library/series/{id}/units`, `POST /api/jobs` |
| Style | các trục (mục 6.1), preset, giá trị hiệu lực, dòng impact, Try 20 lines, Compare on a whole episode | `GET/PUT /api/series/{id}/style` (`dry_run`), `POST …/style/preview`, `GET /api/style/presets`, `GET …/style/suggestions` (gợi ý preset theo TMDB), `POST /api/units/{id}/variant` |
| Glossary | **[Đổi]** (v0.22–v0.23, P18d, P19b) `SegmentedControl` **Terms (n) \| Forms of address (n)** kèm ô lọc. Forms of address gom theo cặp nhân vật (không phân biệt thứ tự, quy `aliases` về tên chuẩn `characters[].name`), liệt kê các giai đoạn theo `from`, có nút **Clean up duplicates (N)** (gộp cả rule trùng qua alias về tên chuẩn, giữ nguyên rule xung đột chữ xưng hô kèm nhãn `Conflicting stages`, lưu qua đường Save chuẩn) và cảnh báo cam không chặn trên các rule cũ có vế là danh xưng chung (`Mom`, `Dad`…). Thanh **Save / Discard** kèm dòng impact dính đáy màn hình (`sticky`, safe-area) khi có thay đổi chưa lưu. `version`, `stale_units`, History, Restore, Copy from series, YAML import/export | `GET/PUT /api/series/{id}/glossary`, `…/history`, `…/restore`, `…/copy`; tải YAML: `GET /api/series/{id}/glossary.yaml?lang=` |
| Characters | **[Đổi]** (v0.23, P19b) Name (`name`, tên dịch, `aliases`, `gender`, mô tả; chặn danh xưng chung và alias trùng nhân vật khác khi sửa) và Voice (`speech`, `catchphrases`, `samples`, `style`, `always`; đồng bộ `card.aliases` khi có Voice), thêm/xoá; phần xưng hô chỉ đọc gom theo cặp (kể cả rule viết bằng alias) và hiện cửa sổ `from–until` (P18d) | glossary `characters`; `PUT …/characters` (một transaction; `dry_run` hợp tập stale: **Mới**, v0.25), `POST …/cards/delete` |
| Context | tập theo thứ tự câu chuyện (`has_source`, `has_facts`, giữ nguyên không mở extract lại hàng loạt cho facts `x3` cũ), policy, **Extract facts** (Estimate hiện `<N> calls · <extract_model>`, một **Confirm**: tạo một job `extract` mỗi tập, theo dõi ở Activity; thẻ hiện "Reading S01E02 · 2 more in line" và **Stop reading**) | `GET /api/series/{id}/memory` (+ `extract_model`: **Mới**, P19a), `POST /api/units/{id}/context/extract`, `GET /api/queue`, `POST /api/queue/stop` |
| Suggestions | (v0.22, P18e) Hộp duyệt Review lọc theo chính series đang mở (kèm số `pending` trên nhãn tab khi > 0), để duyệt mà không rời chỗ đang làm | `GET /api/suggestions?series={storedId}` |
| Glossary workspace (P20, đích, mục 6.8) | **[Mới]** Thay ba hàng Glossary, Characters, Suggestions khi P20a xong. Dòng `Scope` + X-ray (`N of M rules`, cast, lý do từng mục); chip `Triage (N)` và nút `N pending suggestions →` trên thanh đáy; thanh đáy dính: số thay đổi, `K conflicts left`, dòng impact `Saving flags N episodes stale`, `Discard`, `Save`; dải "Glossary updated" + `Details`; bảng Conflicts với thẻ `Base / Theirs / Mine` và `Keep mine` / `Take theirs`; sheet `Unsaved changes` ba nút khi sang Triage | Có: `GET /api/catalog/series/{id}` (danh sách tập cho `Scope`), `GET /api/series/{id}/glossary` (`version`, `doc`; cũng dùng để kiểm định kỳ và hợp nhất), `GET …/glossary/history` (`note` làm nguồn thay đổi), `GET /api/suggestions?series=` (đếm `pending`). **Mới:** route lưu hàng loạt (glossary + `cards[]` + `delete_cards[]`, `base_version`, 409, `dry_run` trả một số `stale` hợp tập: D-09); `GET /api/series/{id}/glossary/scope?lang=&unit_id=` (cast kèm nguồn, chỉ số mục hiệu lực, **lý do từng mục**, `scope_known`); nguồn thay đổi đủ phân biệt Research / Triage / console trong lịch sử glossary |

### A.4 Episode / Unit page

| Phần | Hiển thị | Nguồn |
|---|---|---|
| Header | tên, nhãn trạng thái, Current (version, origin, model, `created_at`), `missing_units`, **Remove output** | `GET /api/units/{id}`, `GET …/versions`, `POST …/output/remove` |
| Subtitles | `n`, `start`, `end`, `source`, `target`, `locked`, `duration_ms`, `target_sha256`; tìm `q`, nhảy `at`; Edit mode | `GET …/cues`, `POST …/corrections` (`cue_edit`, `edits[]`, `base_sha256`) |
| Corrections | `id`, `kind`, `payload`, `scope`, `created_at` | `GET/POST …/corrections`, `…/remove` |
| Retranslate | phạm vi, `correction_ids`, `new_corrections`, Estimate | `POST …/retranslate` |
| History | version, trigger, origin, status, parent, model, tokens, `created_at`, `params`; diff; Restore; Compare; Use this version | `GET …/versions`, `…/diff`, `POST …/revert`, `…/adopt` |
| Context | `used.sections` và `now.sections` (mỗi section: `title`, `body`; story memory), `changed`, `missing`; không có version glossary hay style | `GET …/context` |
| Style | ghi đè cấp tập | `GET/PUT /api/units/{id}/style` |
| Compare | `n`, `source`, `current`, `variant`, `differs`; chọn từng cue hoặc cả bản; checkbox lưu style; **Judge** (P15): thẻ "The judge looked at N cues: …" và một dòng lời khuyên dưới từng cue (`Judge prefers the variant: <lý do>`), nút **Ask the judge (N cues)** qua Estimate (chỉ hiện khi `judge_enabled`; lời khuyên không tick hộ ô nào) | `GET …/versions/{v}/compare` (`judge` mỗi hàng và cả trang), `POST …/choose`, `POST …/adopt` (+ lưu style: **Mới**), `POST …/judge` (`estimate_only`) |

### A.5 Activity

| Phần | Hiển thị | Nguồn |
|---|---|---|
| Providers | `model`, `state`, `reason`, `until`, `failures`, `usable` | `GET /api/queue` → `providers` |
| Model layers | `by_model` (done/failed), `escalated`, cửa sổ ngày (chỉ hiển thị, không chọn được) | `GET /api/status` → `model_layers` |
| Catalog | `synced_at`, `attempted_at`, `status`, `warning`, `items`, `listed`; Sync now | `GET /api/catalog/status`, `POST /api/catalog/sync` |
| Jobs (Requested · Running · Waiting · Failed · Done) | unit, ngôn ngữ, `origin`, `mode`, `stage`, tiến độ, `wait_reason`, `retry_at`, `attempts`, `error`, `missing_units`; Stop, Retry, Request that episode, Export job spec | `GET /api/queue`, `GET /api/jobs/{id}/spec` (mỗi nhóm tối đa 100, `counts` là số thật) |

### A.6 Review (P13, cập nhật P18a/b/f)

Nhóm theo series; mỗi mục: `source`, nội dung đề xuất, bằng chứng (cue + timecode hoặc URL); Accept · Edit · Reject; Accept all in series (kèm số lượng). Đã làm ở P13: hai tab **Pending** và **History** (đã chấp nhận, kèm nhãn *Auto* và *Edited*, và đã từ chối); Edit là bottom sheet có số stale trực tiếp theo bản sửa; Accept all hỏi trong bottom sheet kèm số và số stale của cả nhóm (`POST /api/suggestions/bulk`, `dry_run`, gộp một lượt mỗi ngôn ngữ ở P18b); sau mỗi quyết định có dòng thông báo kèm **Undo**. Series bị `auto_request` giữ lại (FR-15.12) có khung **Continue** ở đầu trang series và nhãn *Waiting for glossary review*.

**[Đổi]** (v0.22, P18a/P18b/P18f):
- **Không tự gọi `dry_run` cho từng thẻ khi tải trang** (*Lý do:* ~66 thẻ × cả series gây bão đọc đĩa và hàng chục request `POST /accept` trùng nhau). Thay vào đó, mỗi thẻ pending có mục mở **Affected translations** (≥ 44 px) để tính khi mở, còn Edit và Accept all vẫn hiện số stale trực tiếp. Trong lúc chờ hiện rõ trạng thái đang đếm/đang áp dụng.
- **Thao tác song song (P18b):** bấm Accept/Reject/Undo nhiều thẻ liên tiếp theo dõi riêng từng thẻ (`Set` id, `mutateAsync`) và giữ thông báo riêng cho từng mục, không dừng thao tác đang chạy.
- **Thẻ xưng hô theo cặp (P18f):** mỗi cặp nhân vật là đúng một thẻ; nếu có nhiều giai đoạn (`stages`), thẻ liệt kê từng giai đoạn kèm cửa sổ `from–until`; nếu là đề xuất đổi cho cặp đã có rule (`change_from`), tiêu đề nêu rõ *"change from `<pos>`?"* kèm bằng chứng trước và sau điểm đổi.
- **Thẻ nhân vật có `aliases` (v0.23, P19b):** thẻ đề xuất `character` hiện dòng `Also: <aliases>` khi có bí danh, và khi Accept đồng bộ `aliases` vào cả `glossary.characters` lẫn `character_cards`.

### A.6b Insights: "Your corrections" (P15)

Phần cuối trang Insights, chỉ đọc. Mỗi series có ít nhất một ngôn ngữ thì có một thẻ; series chưa có ngôn ngữ nào thì không hiện. Mỗi ngôn ngữ một dòng gồm huy hiệu ngôn ngữ, nút **Look at my edits** và nút **Golden set** (cao ít nhất 44 px; xếp xuống dòng khi hẹp). Khổ dọc: thẻ xếp chồng. Khổ ngang: xem wireframe-v2.md mục 5b.

| Hiển thị | Nguồn |
|---|---|
| Danh sách series; tên series là liên kết tới tab Glossary của series (chỉ khi series có trong catalog; nếu không thì chữ thường) | `GET /api/library/series`, `GET /api/catalog` |
| Các ngôn ngữ của series (một dòng mỗi ngôn ngữ) | `GET /api/library/series/{id}/units` → `languages` |
| Nút **Look at my edits** (tên truy cập: "Look at my <lang> edits of <series>"): tìm mẫu sửa lặp lại trong cue đã sửa và đề xuất vào Review (`pending`). Không tốn lời gọi model, không qua Estimate. Khi chạy nút hiện trạng thái loading; xong thì một dòng kết quả `<lang>: <câu tóm tắt>` (`role="status"`) dưới thẻ; lỗi hiện `Alert` đỏ | `POST /api/suggestions/from-edits` (`series_id`, `lang`) |
| Nút **Golden set** (tên truy cập: "Open the <lang> golden set of <series>"): mở bottom sheet có **Download** (liên kết tải) và **Copy** (xem 6.6). Download không có trạng thái loading; Copy có *Copying…* | Download: `GET /api/series/{id}/golden?lang=&download=1` → file `<series-key>.<lang>.golden.json`. Copy: `GET /api/series/{id}/golden?lang=`. Cả hai có `golden_version`, `series`, `lang`, `cues[]`: `season`, `episode`, `cue`, `source`, `text` |
| Đang tải danh sách series: vòng quay "Loading the series"; không có series: "The worker keeps no series yet." | `GET /api/library/series` |

Dòng ngôn ngữ hiện thêm `{n} edits` (số cue đã sửa, theo `corrections` của `GET /api/metrics`, tính cả thời gian, không theo cửa sổ); series sắp theo số sửa giảm dần; bằng 0 thì cả hai nút tắt. Đầu trang có liên kết *Your corrections ↓* và một bộ chọn cửa sổ thời gian (7d · 30d · 90d) cho mọi khối số đo.

Các khối số đo đọc từ `GET /api/metrics` (xem `docs/API.md`), bố cục ở wireframe-v2.md mục 5b:

| Khối | Trường |
|---|---|
| Quality: mũi tên ▼ tốt hơn / ▲ xấu hơn so với cửa sổ liền trước cùng độ dài; "— no previous data" khi cửa sổ trước không có số | `quality`, `previous` (năm tỉ lệ: `cue_edit_rate`, `repair_rate`, `retranslate_rate`, `cps_rate`, `too_long_rate`) |
| By model and prompt version: một dòng cho mỗi cặp | `by_model_prompt` (kèm `cps_rate`, `too_long_rate`) |
| Style A/B scores: dưới 10 lần so sánh thì thêm dòng *Too few comparisons to conclude* | `ab` |
| Queue, quota and cost | `operations`: `queue`, `usage`, `wait_seconds`, `latency_ms`, `per_episode`, `quota_pauses` (số ngày quota ngày cạn trên mọi model), `calls_by_task`, `research_cost` |
| Reliability | `operations`: `calls`, `escalation`, `jobs` (`success_rate`, `retries_per_episode`), `breaker_opens` |
| Daily: thanh = số tập mỗi ngày | `daily` (`episodes`, `failed`, `cue_edits` / `cues_translated`, `cost`) |

Chưa có: số truy vấn tìm kiếm của research (`search queries`), vì `llm_calls` chưa ghi; dòng Research cost hiện "—" và "No research yet." khi chưa có lời gọi `research`.

### A.7 Còn thiếu (Mới, làm ở P12b hoặc để sau)

- Lưu style của variant khi **Use this version**: `POST /api/units/{id}/versions/{v}/adopt` nhận `apply_style` (một yêu cầu) và `dry_run` (đếm số tập khác sẽ stale trước; không tính tập đang dùng bản variant). Đã làm 2026-11-17.
- `estimate_only` cho Retry, variant và Retranslate theo dải: đã làm 2026-11-17 (xem bảng 6.4).
- Số đếm `failed`, `ignored` theo series (và cho `movies`) ở `GET /api/catalog`: đếm rẻ được bằng SQL trên `jobs` và `unit_decisions`, theo đúng định nghĩa nhãn Failed (không có job mở và job kết thúc mới nhất của key là `failed`); chỉ là hai số trong phần tổng quan có sẵn, không phải read model mới.
- Glossary, style và thẻ nhân vật **cấp phim** (`owner_kind = movies`): route đã có từ 2026-11-17 theo unit phim (`/api/movies/{unit_id}/glossary|glossary/history|glossary/restore|style|style/preview|cards`, xem `docs/API.md`) cho liên kết **Movie Glossary** và tab Style của trang Unit; impact tính cho một unit.
- "Try 20 lines" khi series chưa có bản dịch: **không cần backend**. `rows[].current` là `null`; giao diện để trống cột hiện tại.
- Không làm ở v1: `dry_run` và dòng impact cho `PUT /api/series/{id}/memory` (xem 6.2 và SPEC #26 điểm 14).
- **Mới ở P19a:** `task_models` (`translate`, `fallback`, `extract`, `summarize`, `suggest`, `research`, `judge`) trong `GET /api/settings`; `Estimate.model` cho nhóm lời gọi chính ở mọi route trả `Estimate`; `extract_model` trong `GET /api/series/{id}/memory`.
- **Mới ở P19d:** `SeriesBootstrap` trong `GET /api/catalog/series/{id}` thêm `held_by_lang`, `no_source`, `glossary_empty`, `open_jobs`, `memory_on`, `queued_policy_jobs`; `PUT /api/catalog/series/{id}/bootstrap` nhận `estimate_only` (trả `Estimate`, `glossary_empty`, `daily_cap`, `cap_left`) và `cancel_queued_policy` khi khoá lại (`released: false`), đồng thời kích hoạt chạy `auto_request` ngay khi `released: true`.
- Quota ngày đã dùng; danh sách few-shot theo series; lý do một bản dịch bị Stale; tầng nguồn của từng giá trị style.

### A.8 Giá trị hợp lệ của các trường hay bị vẽ sai

| Trường | Giá trị |
|---|---|
| Phiên bản: `origin` | `machine` · `edit` · `revert` · `external` |
| Phiên bản: `status` | `current` · `superseded` · `candidate` · `removed` · `pruned` |
| Phiên bản: `trigger` | `auto` · `retranslate` · `variant` · `cue_edit` · `revert` · `external` · `remove` |
| Job: `origin` | `manual` · `policy` · `retranslate` · `cue_edit` · `revert` · `variant` |
| Job: `mode` | `fill` · `replace` · `variant` |
| Job: `wait_reason` | `quota` · `provider` · `context` · `settle` · `rate` |
| Provider: `state` | `closed` · `open` · `exhausted` · `invalid` · `half_open` |
| Khoá: `status` | `ok` · `invalid` · `exhausted` |
| Catalog: `status` | `ok` · `kept` · rỗng |

## Phụ lục B. Settings: kiểu, mặc định và giới hạn

Nguồn: `docs/CONFIGURATION.md`. Khi một tên giá trị trong tài liệu đổi, bảng này đổi theo. Tên trường ở cột đầu là tên API.

| Nhóm | Trường (nhãn gợi ý) | Kiểu | Mặc định | Ghi chú |
|---|---|---|---|---|
| Connections | `bazarr_url` (Bazarr URL) | URL | rỗng | |
| | Khoá Bazarr, TMDB, Gemini 1, Gemini 2, OpenAI-compatible | bí mật | | hiện 4 ký tự cuối, trạng thái `ok`/`invalid`/`exhausted`, Test; dán khoá mới hoặc Test thành công thì trạng thái về `ok` |
| | `llm_provider` (LLM provider) | `gemini` · `openai_compat` | `gemini` | |
| | `llm_base_url` (Base URL) | URL tới `/v1` | rỗng | chỉ khi `openai_compat` |
| | `speaker_engine_url` (Speaker engine URL) | URL | rỗng | P21a (chưa cài); trống = `no_engine`, hiện trạng thái `ready`/`model_missing`/`unsupported`/`unhealthy` |
| Translation | `gst_model` (Default model) | chọn từ danh sách | `gemini-3.1-flash-lite` | đổi sang model khác khi còn ô phụ trống sẽ hiện cảnh báo dùng chung model (P19a); không được để trống (`Choose a model`, khoá Save; R19-9) |
| | `gst_fallback_model` (Strong model) | chọn | `gemini-3.5-flash` | xoá để bỏ tầng thứ hai; trùng `gst_model` thì cảnh báo sẽ xoá khi lưu |
| | `memory_model` (Memory model) | chọn | rỗng = dùng `gst_model` | **[Đổi]** (v0.23, P19a) chuyển từ nhóm 5 lên nhóm 2; chạy `extract`, `suggest` và bước đọc kết quả của `research`; trống hiện `Same as Default (<model>)` |
| | `summarize_model` (Summarize model) | chọn | rỗng = `memory_model` rồi `gst_model` | **[Đổi]** (v0.23, P19a) chuyển từ nhóm 5 lên nhóm 2; chạy `summarize`; trống hiện `Same as Memory (<model>)` (hoặc `Same as Default (<model>)`) |
| | `research_model` (Research model) | chọn (chỉ model có grounding) | rỗng = dùng `gst_model` | model của lời gọi tìm kiếm (P16 đã làm); Gemini only; lời gọi đọc kết quả chạy bằng model của Memory; trống hiện `Same as Default (<model>)` |
| | `research_enabled` (Research terms automatically) | bật/tắt | tắt | P16; bật thì research tự chạy một lần mỗi series sau khi có facts (6.7); chỉ Gemini. Điều khoản Grounding with Google Search: kết quả hiện cùng *Search Suggestions* của Google (thẻ Review), chỉ cho admin dùng trong chính ứng dụng này; Google giữ prompt và output 30 ngày |
| | `research_max_calls_per_series` (Max research calls per series) | số nguyên ≥ 0 | 10 | P16 đã làm: `0` = không giới hạn, như mọi trần khác của Settings; công tắc *No cap* riêng của bản thiết kế chưa làm (một ô số, một cách nói) |
| | `judge_enabled` (LLM judge) | bật/tắt | tắt | mỗi lần dùng tốn lời gọi; chỉ là lời khuyên (P15, giữ nguyên trạng) |
| | `judge_model` (Judge model) | chọn | rỗng = dùng `gst_model` | model mạnh hơn model dịch thì chấm tốt hơn; trống hiện `Same as Default (<model>)` |
| | `gst_temperature` | số | `0.7` | |
| | `gst_thinking_budget`, `gst_no_thinking` | số, bật/tắt | `2048`, tắt | |
| | `gst_paid_quota` (Paid quota tier) | bật/tắt | tắt | |
| | `llm_max_input_tokens`, `llm_max_output_tokens` | số | `128000`, `8192` | |
| | `source_languages`, `target_languages` | danh sách `{code, language, enabled}` | en; zh (ví dụ trong tài liệu) | |
| Library | `media_roots` | danh sách đường dẫn | `["/media"]` | |
| | `catalog_sync_interval` (Sync every, giây) | số | `300` | `0` tắt đồng bộ định kỳ |
| | `catalog_shrink_guard` (Ignore a read that shrinks by, %) | **phần trăm** | `20` | không phải bật/tắt |
| | `auto_request` (Auto-request) | bật/tắt | tắt | nâng cao |
| | `auto_request_daily_cap` | số | `0` = không trần | |
| Queue and quota | `job_settle_seconds` (Settle window, giây) | số | `600` | |
| | `breaker_threshold` | số ≥ 1 | `3` | |
| | `max_crashes` | số | `3` | |
| | `max_calls_per_job` | số | `20` | `0` = không trần |
| | `max_calls_per_day` | số | `0` = không trần | |
| | `transient_retry_seconds` | số | `30` | |
| | `quota_reset_tz` (Provider quota resets at midnight in) | múi giờ IANA | `America/Los_Angeles` | múi giờ của provider, không phải của admin |
| Story and style | `memory_enabled` | bật/tắt | tắt | (`memory_model` và `summarize_model` chuyển lên nhóm `Translation` từ v0.23, P19a) |
| | `memory_gap_wait_seconds` | số | `1800` | `0` không chờ |
| | `memory_budget_tokens`, `memory_recent_episodes` | số | `8000`, `3` | |
| | `few_shot_budget_tokens` | số | `600` | `0` tắt |
| | `glossary_filter_threshold` | **số term** | `50` | `0` không lọc; không phải số thập phân |
| | `speaker_enabled` (Detect speakers) | bật/tắt | bật (khi `ready`) | P21a (chưa cài); khi engine khác `ready` thì tắt (disabled) kèm lý do |
| | `speaker_wait_minutes` | số ≥ 0 | (chốt sau đo VM) | P21a (chưa cài); quá hạn job dịch chạy tiếp không nhãn |
| | `speaker_min_votes` | số nguyên ≥ 1 | 2 | P21b; số phiếu mặt tối thiểu để cụm tự nhận tên |
| | `speaker_min_share` | số 0–1 | 0.5 | P21b; tỉ lệ phiếu tối thiểu của tên dẫn đầu |
| Maintenance | `log_level` | `DEBUG` · `INFO` · `WARNING` · `ERROR` | `INFO` | |
| | `log_prompt_bodies` | `all` · `sample` · `errors` · `off` | `all` | **enum**, không phải hộp kiểm |
| | `log_body_max_bytes` | số ≥ 1024 | `262144` | |
| | `log_max_mb`, `log_retention_days` | số | `500`, `30` | `0` tắt giới hạn |
| | `events_retention_days` | số | `90` | `0` giữ mãi |
| | `llm_cost_in_per_mtok`, `llm_cost_out_per_mtok` | số | `0` | chỉ để ước tính chi phí |
| | `retention_done_days`, `retention_failed_days` | số | `30`, `90` | `0` tắt nhóm |
| | `retention_versions_keep`, `retention_glossary_keep` | số | `5`, `20` | `0` tắt nhóm |
| | nút **Clean up now** (xem trước rồi xác nhận), liên kết Backups, Logs | | | |
| Security | đổi mật khẩu | form | | |

Các giá trị mẫu trong wireframe (model, số) chỉ là minh hoạ; dùng mặc định ở bảng này khi vẽ.
