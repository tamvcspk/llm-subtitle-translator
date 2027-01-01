# Quyết định kỹ thuật

Chỉ thêm, không sửa entry cũ. Đổi quyết định thì thêm entry mới và ghi "Thay thế D-xx".

Các ADR chi tiết nằm ở [docs/design/ARCHITECTURE.md](design/ARCHITECTURE.md) (ADR-1 đến ADR-20); file này chỉ là mục lục và các quyết định áp dụng khi adopt.

## D-01 · 2026-11-25 · Áp project-kit ở Mode 1

- Bối cảnh: repo đã có AGENTS.md, docs/design/ và CI; cần một lệnh kiểm tra duy nhất và file handoff cho việc đổi tool.
- Chọn: Mode 1. Giữ nguyên AGENTS.md, SPEC và ADR hiện có; thêm CLAUDE.md, .agent/rules/project.md, scripts/check, docs/HANDOFF.md.
- Vì: repo chưa dùng worktree song song; Mode 2 chưa cần.
- Đã loại: Mode 2 (không có nhiều phiên song song trên nhánh riêng); tạo docs/SPEC.md và docs/BRIEF.md mới (trùng với docs/design/SPEC.md).
- KB: không có ghi chú liên quan.

## D-02 · 2026-11-26 · Phạm vi P19 (Dịch & Glossary) sau review chéo

- Bối cảnh: trace homeserver (*Malcolm in the Middle*) cho thấy nhân vật bị tách đôi (`Mom`/`Lois`, bug `_Names.add` trong `fold.py`), Relationship state mâu thuẫn Glossary, prompt phình 72 dòng Forms of address. Bản nháp P19a–d đề xuất gộp alias `Mom→Lois` và lọc theo facts tự trích.
- Chọn: P19a–d bản sửa. (1) Danh xưng chung (Mom, Dad, Sir, Grandma…) bị lọc khỏi `name` và `aliases` trước `fold()`; chỉ gộp alias là tên riêng. (2) Hướng quan hệ đổi từ enum `a_above`/`b_above` sang `senior: <tên> | equal`. (3) TMDB Credits theo tập (cast + guest_stars, 0 model call) là nền của P19b/c: chính tả chuẩn và phạm vi lọc Forms of address. (4) Harness hồi quy: diff `subcore render-prompt` trước/sau (0 call) + A/B nhỏ ~30 câu xưng hô trên S02E04. (5) LLM-as-a-Judge đóng băng nguyên trạng (`judge_enabled = false`, không sửa code).
- Vì: "Mom" là danh xưng tương đối (Lois gọi Ida là "Mom"); gộp làm alias toàn cục quy mọi "X & Mom" về Lois (đúng lỗi `Hal ↔ Mom` S05E15). Các dòng "Malcolm is the senior" sai cùng chiều, khả năng model đảo enum hướng. Lọc theo facts tự trích mất rule khi extract bỏ sót nhân vật. Không đo trước/sau thì không biết P19 có sửa được xưng hô.
- Đã loại: gộp alias `Mom→Lois` (bản nháp); TMDB tuỳ chọn cuối P19d; ẩn hoặc gỡ Judge khỏi UI; thêm `speaker`/`addressee` vào output dịch ngay trong P19 (ghi vào backlog PLAN.md, làm nếu harness cho thấy còn sai).
- Giới hạn còn lại: SRT không có người nói; P19 giảm nhiễu prompt nhưng không bảo đảm model đoán đúng ai nói với ai.

## D-03 · 2026-11-27 · Đích của P19 sau khi đo mốc: prompt gọn, không phải điểm xưng hô

- Bối cảnh: P19-0 chấm tay 66 câu xưng hô trên ba tập thật (S02E04, S01E03, S01E05). Bản dịch đang chạy (Prod) sai 6/66; chạy lại cùng bundle sai 9/66, và chỉ 10/34 câu giống hệt nhau giữa hai lần chạy. 5/6 lỗi của Prod có rule đúng trong Glossary. Prompt mốc: 72 đến 152 dòng Forms of address, 7/7 đến 18/23 cặp Relationship state trùng rule Glossary.
- Chọn: tiêu chí P19b/P19c là prompt (số dòng Forms of address, 0 cặp trùng, không còn `Mom`/`Dad` làm nhân vật, token) cộng điều kiện không tệ hơn mốc (≤ 9/66 sai khi chấm tay, ngoài CI). Không hứa điểm xưng hô cao hơn rõ rệt. Spec ở SPEC v0.22 (FR-5.9 đến FR-5.12, tiêu chí 25, quyết định #30).
- Vì: độ ồn của model gần bằng tỉ lệ lỗi, nên không phân biệt được cải thiện nhỏ bằng 66 câu; nhiễu và mâu thuẫn trong prompt là thứ đo được và sửa được bằng 0 lời gọi.
- Đã loại: đo bằng so chuỗi; hứa giảm số câu sai; mở `speaker`/`addressee` ngay (backlog, SPEC Non-goals) vì mốc chưa cho thấy xưng hô sai nhiều.
- Giới hạn: bộ golden không khó (mốc 91% đúng); muốn chứng minh P19 sửa xưng hô cần bộ câu mà Relationship state đè sai lên Glossary. Chưa có.

## D-04 · 2026-11-27 · Thiết kế UX P19a (Model theo tác vụ) và P19b (Aliases & Dọn trùng)

- Bối cảnh: (1) Trace homeserver cho thấy đổi `gst_model` ở nhóm `2. Translation` âm thầm xoá `gst_fallback_model` khi trùng tên và kéo `extract`/`summarize`/`suggest` chạy model đắt vì `memory_model`/`summarize_model` nằm khuất ở nhóm `5. Story and style` (gập mặc định); đồng thời dòng lời gọi chính của `EstimateSheet` và `ExtractSheet` chưa hiện tên model. (2) Trang `Characters` đang để `Aliases` dưới `Voice` (`CharacterCard.aliases`), làm rơi `GlossaryCharacter.aliases` khi lưu và lệch với `subcore.translate.scope` (chỉ đọc `glossary.characters[].aliases`); ngoài ra DB thật trên homeserver đã có sẵn 76 rule `Forms of address` chứa `Mom`/`Dad`.
- Chọn: (1) Chuyển `memory_model` và `summarize_model` lên nhóm `2. Translation`, hiện placeholder động kèm tên model kế thừa, bảng `Active models by task` (7 vai trò) và cảnh báo khi đổi `gst_model` mà còn ô phụ trống (hoặc trùng `gst_fallback_model`). (2) `EstimateSheet` đổi nhãn thành `Translate (est.)` / `Judge (est.)` kèm `<model>`, thêm `Total calls (est.)` khi có ≥ 2 nhóm lời gọi; `ExtractSheet` hiện `<extract_model>`. (3) Chuyển `Aliases` lên phần `Name` của trang `Characters` (một ô duy nhất, ghi `glossary.characters[].aliases` và đồng bộ sang `card.aliases` khi nhân vật có Voice hoặc khi accept đề xuất). (4) Chặn cứng danh xưng chung (`Mom`, `Dad`, `Sir`…) khi tạo/sửa tên và alias nhân vật, nhưng không chặn trong `from_doc` khi đọc DB và hiện cảnh báo cam trên các rule `Forms of address` cũ để dọn dần; `Forms of address` gom cặp và `Clean up duplicates` gộp rule liền kề cùng chữ qua alias.
- Vì: gom các ô chọn model về một nhóm cho phép chỉnh và lưu phân bổ quota trong một thao tác; giữ `from_doc` tương thích ngược bảo toàn bất biến "glossary đã lưu đọc lỗi sẽ dừng job" trên dữ liệu cũ của homeserver.
- Đã loại: giữ `memory_model`/`summarize_model` ở nhóm 5 kèm nút nhảy trang; để hai ô `Aliases` riêng cho `Name` và `Voice`; ném `GlossaryError` cho `Mom` ngay trong `from_doc`; mở nút extract lại hàng loạt facts `x3` trên tab `Context` (tốn hàng trăm call trong khi `clean_facts` đã lọc lúc đọc tốn 0 call).
- Giới hạn: các rule `Forms of address` cũ dính `Mom`/`Dad` hoặc xung đột chữ xưng hô qua alias vẫn cần admin xác nhận xoá/sửa tay (đúng nguyên tắc D-02 không tự quy `Mom → Lois`).

## D-06 · 2026-11-27 · Lộ trình P20 (v1.1): Gộp 3 tab thành Unified Glossary Workspace 4 góc nhìn

- Bối cảnh: Hiện trang Series tách quy tắc dịch thành 3 tab rời (`Glossary`, `Characters`, `Suggestions`) cộng dữ liệu sự kiện ở `Context`, khiến việc kiểm tra/sửa xưng hô và duyệt ~64 đề xuất lúc Bootstrap phải nhảy qua nhiều tab và cuộn dọc dài trên iPad.
- Chọn: Giữ ở **v1.1 / P20** (làm sau khi đóng P19) và **gộp hẳn 3 tab `Glossary`, `Characters`, `Suggestions` vào 1 tab `Glossary` duy nhất** (thanh tab Series còn 4 mục: `Episodes · Style · Glossary · Context`). Bên trong gồm `Shared Context Bar` (`Scope: Whole series | At SxxEyy` soi X-ray prompt P19c) và 4 góc nhìn: `1. List` (Terms + Characters), `2. Relations` (Focus Matrix theo nhân vật tâm + `Auto-mirror` đảo vế `self–other`, bỏ force-graph), `3. Timeline` (chỉ cặp đổi giai đoạn + cờ sự kiện `📍` từ `facts`), `4. Triage` (Flashcard *Characters → Address → Terms* có thanh nút ngón cái ≥ 48 px + phím tắt). Thiết kế chi tiết ở [docs/design/P20-GLOSSARY-WORKSPACE.md](design/P20-GLOSSARY-WORKSPACE.md).
- Vì: tách sang P20 giữ cho P19 đóng gọn và kiểm chứng được ngay; gộp 3 tab xoá hẳn ma sát chuyển ngữ cảnh trên iPad, còn triển khai cuốn chiếu 3 bước (`P20a` nhúng `ReviewInbox` sẵn có vào `Triage` → `P20b` Flashcard → `P20c` Timeline) giúp mỗi bước nhỏ và không mất tính năng giữa chừng.
- Đã loại: nhồi vào P19; giữ tab `Suggestions` hoặc `Characters` tách rời song song với Workspace; vẽ đồ thị mạng nhện force-graph trên màn 820 px; đặt cột "tự xưng mặc định" toàn cục cho nhân vật (trái bài học P19b).
- Giới hạn: tài liệu P20 ở trạng thái Draft v0.1, cần bước review & phản biện chéo đầu phiên kế tiếp trước khi chuyển thành FR chính thức trong `SPEC.md`.

## D-05 · 2026-11-27 · Thiết kế UX và chuẩn hoá số đếm cho Bootstrap (P19d)

- Bối cảnh: Thử nghiệm *Malcolm in the Middle* (`UX-FEEDBACK-03`) lộ 3 lỗi: (1) hộp vàng báo `121 more wait` trong khi nút xanh báo `99 missing` vì `catalog_view.py` đếm cả 22 tập chưa có phụ đề nguồn (và `bootstrap.py` chọn 2 tập đầu chưa lọc `has_source`, có nguy cơ kẹt cứng 0 job nếu tập 1–2 thiếu nguồn); (2) khi `pending = 0` hộp vẫn hứa "until the suggestions are reviewed", còn nút `Continue` không qua Estimate/Confirm nên mở toang cả series với glossary rỗng; (3) bấm xong hộp biến mất, không có nút khoá lại hay huỷ nhanh hàng loạt job `policy` vừa xếp.
- Chọn: (1) Chuẩn hoá định nghĩa: chỉ tập có phụ đề nguồn (`has_source = true`), chưa `ignored`/`removed` mới vào `allowed` và `held_by_lang` (ghi chú phụ số tập thiếu nguồn nếu > 0). (2) Hộp vàng hiện đúng 1 trong 4 trạng thái thật (`pending > 0`, đang chạy job đầu, Story memory tắt, hoặc 0 đề xuất); đổi nhãn `Continue` thành `Auto-request remaining N…` bắt buộc qua hộp Estimate/Confirm (có cảnh báo cam khi glossary rỗng) và gọi `AutoRequest.run()` ngay khi xác nhận. (3) Khi `released = true` và chưa có glossary/card được duyệt, hiện dải `Hold again` kèm hộp tích mặc định bật huỷ các job `origin = policy` đang `queued`/`waiting` của series.
- Vì: đồng nhất tập mẫu giữa Bootstrap và `JobRequests.plan` xoá sạch độ lệch số và lỗi kẹt cứng; kích hoạt `AutoRequest.run()` ngay sau Confirm giúp người dùng thấy tức thì kết quả của hành động vừa trả giá thay vì nhảy số lặng lẽ sau 5 phút.
- Đã loại: giữ hành vi chờ chu kỳ sync kế tiếp sau khi mở khoá; chỉ đặt `released = false` mà bắt người dùng vào Activity huỷ tay từng job trong hàng trăm job `policy`.
- Giới hạn: các job `origin = policy` đã vào trạng thái `running` vẫn hoàn tất tập/batch đang dịch dở (chỉ huỷ `queued`/`waiting`, hoặc người dùng Stop riêng ở Activity).

## D-07 · 2026-11-27 · Sửa thiết kế P19d sau phản biện đối chiếu code (thay một phần D-05)

- Bối cảnh: phản biện chéo ([docs/design/REVIEW-P19-P20.md](design/REVIEW-P19-P20.md)) đối chiếu D-05 với code: (1) `jobs/enqueue.py` (luật D4) không cho policy xin lại tập có job kết thúc `failed` **hoặc `cancelled`**, nên `Hold again` huỷ job policy làm các tập đó không bao giờ được tự xin lại, và job của 2 tập bootstrap cũng bị huỷ thì series kẹt 0 job; (2) `policy_jobs_since` đếm cả job đã huỷ vào trần ngày; (3) `AutoRequest.run()` dùng khoá `acquire(blocking=False)` và quét mọi series, nên gọi trong request HTTP có thể trả 0 job im lặng hoặc chạy lâu; (4) `is_locked` trả `False` khi đã có đề xuất được quyết định và 0 `pending`, nên `Hold again` ở trạng thái đó không có tác dụng.
- Chọn: job rút bởi `Hold again` kết thúc `cancelled` với lý do `bootstrap_hold`; D4 và trần ngày bỏ qua lý do này; không rút job của tập bootstrap `allowed`; `Hold again` chỉ hiện khi `relockable`; lượt policy ngay sau Confirm chỉ cho series đó, chạy nền, route trả `started`; pool bootstrap bỏ cả tập `failed`/`cancelled`.
- Vì: giữ lịch sử job ở Activity (không xoá dòng), không đổi luật D4 cho việc admin tự huỷ, và mở khoá lại cho đúng các tập đã rút.
- Đã loại: xoá hẳn dòng job (mất lịch sử, job `waiting` có thể đã có attempt); chỉ đặt `released = false` không rút job; chạy `run()` đồng bộ trong request.
- Giới hạn: cần thêm chỗ lưu lý do kết thúc (cột hoặc trường có sẵn của `jobs`), kiểm khi code.

## D-08 · 2026-11-28 · Chốt sau code review P19: cast chỉ khi memory bật, ngưỡng nén, 25d hẹp, bỏ 25h

- Bối cảnh: review P19 (PLAN "Code review P19", R19-1..R19-10) và phản biện. Production có `tmdb_api_key`; chỉ series *Malcolm in the Middle* bật Story memory (`memory_enabled` mặc định `False`). `process_job` luôn lấy cast qua HTTP nhưng cast chỉ được dùng trong nhánh memory; mặc định `len(older) > keep` của `fold` lệch câu chữ FR-5.8; 25d chưa cài; 25h đòi Stale khi đổi `PROMPT_VERSION`.
- Chọn: (1) **R19-1 phương án B:** cast lấy lười, chỉ trong nhánh Story memory; memory tắt thì không gọi cast và giữ hết rule Forms of address; FR-5.10 và FR-5.11 ghi rõ. (2) **Giữ ngưỡng nén** `len(older) > keep` (nén khi hơn K tập cũ hơn K tập gần nhất, hoặc vượt budget), sửa câu chữ FR-5.8 và tiêu chí 25g; `summarize_needed` thôi chép ngưỡng, dùng compressor thăm dò qua `fold._render`. (3) **25d bản hẹp trong P19:** gộp chính tả về tên TMDB chỉ khi đúng một tên khớp, không trùng tên hay alias nào trong glossary, độ giống chặt; không gộp hai mục glossary; chỉ chạy khi có cast. (4) **Bỏ tiêu chí 25h cũ:** đổi `PROMPT_VERSION` không tạo job, không dùng lại cache (`context_hash`), không làm Stale.
- Vì: (1) không có facts thì phạm vi chỉ còn cast chính TMDB ∪ `guest_stars`, vốn hay thiếu vai phụ lặp lại, nên rule đúng bị bỏ khỏi prompt và không có lưới an toàn của 25f; (2) hạ ngưỡng xuống `> 0` tốn một lời gọi `summarize` mỗi tập để nén 1–3 tóm tắt ~100 từ, gần như không tiết kiệm token (P19-0 S02E04: 18 tập → 3 tập, 598 từ); (4) `Stale` nghĩa là glossary hoặc memory của admin đổi, mỗi lần tăng `PROMPT_VERSION` mà cả thư viện thành Stale thì nhãn mất nghĩa và phải thêm cột `prompt_version` cùng migration.
- Đã loại: lọc phạm vi theo TMDB khi memory tắt (hướng của review); hạ ngưỡng nén xuống `> 0`; thêm cột `prompt_version` để Stale theo prompt; hoãn 25d sang bản sau.
- Giới hạn: series tắt memory (mọi series trừ Malcolm hiện nay) không được lọc phạm vi Forms of address, prompt vẫn dài như trước P19c; đổi prompt không báo gì ở thư viện, admin chỉ thấy khi dịch lại.

## D-09 · 2026-11-29 · Chốt W1–W3 của P20: route lưu hàng loạt, bảo vệ nháp bằng UX, timecode đọc khi có mục đích

- Bối cảnh: phản biện P20 ([docs/design/REVIEW-P19-P20.md](design/REVIEW-P19-P20.md) W1–W3). Một bản nháp chung cho List, Relations và Timeline với một nút Save cần ghi glossary và nhiều thẻ cùng lúc, mà `PUT …/characters` chỉ nhận một thẻ; glossary có `version` khi đọc nhưng PUT không kiểm tra; Timeline muốn hiện `📍E06 00:32` còn `facts` chỉ lưu số cue.
- Chọn: (W1) **thêm một route lưu hàng loạt** cho series: glossary, `cards[]` và `delete_cards[]` trong một transaction, `dry_run` trả một số đếm stale hợp tập; tên và schema chốt khi viết FR; P20a vì vậy có đổi API. (W2) **Không thêm `base_version`/409.** Người dùng được cảnh báo khi rời nháp chưa lưu (Save / Discard / Stay), và màn hình phải đưa đủ thông tin để sửa ngay trong một phiên làm việc, để không ai phải rời nháp đi tìm thứ cần xem (Scope X-ray, số đề xuất đang chờ, dòng impact nằm ngay trong nháp). Thiết kế UX này làm **trước** khi ghi FR. (W3) **Timeline hiện timecode.** Đọc SRT khi có mục đích thì được; điều cần tránh là đọc đĩa liên tục vô cớ hoặc thừa. Chỉ đọc tập có pin được hiện, không quét cả series.
- Vì: (W1) Save theo từng nhân vật làm người dùng sửa 3 nhân vật phải bấm 3 lần và đếm đôi tập stale; một transaction tránh trạng thái nửa vời. (W2) Một lỗi 409 bắt người dùng "tải lại" khi họ không đủ thông tin để quyết định là kẹt, còn ngăn họ rời nháp bằng thiết kế thì ít gây kẹt hơn. (W3) Timecode là thứ người dùng cần để định vị một pin; đọc một tập có pin là đọc có mục đích.
- Đã loại: giữ Save theo từng nhân vật (W1 phương án B); `base_version` với 409 và "Reload and keep my edits" (W2); hiện số cue thay timecode (W3).
- **Bổ sung W2 (2026-11-29, người dùng chốt): hợp nhất ba bên khi glossary đổi lúc nháp đang mở.** Nháp giữ bản gốc (`base`: glossary lúc mở hoặc lần hợp nhất gần nhất, kèm `version`). Khi `version` trên server khác `base` (kiểm lại khi tab lấy lại focus, định kỳ, và sau mỗi Accept ở Triage), client so ba bên: `base`, `theirs` (server nay), `mine` (nháp), theo khoá từng mục: Term theo `source`, Character theo `name`, AddressRule theo `(a, b, start)`, thẻ theo `name`, `style` là một trường.
  - Mục chỉ một bên đổi (hoặc hai bên đổi trường khác nhau): **tự làm mới, giữ nguyên thay đổi đang sửa**; thông báo không chặn "Glossary đã cập nhật: +2 term (Research). Thay đổi của bạn được giữ" kèm xem chi tiết.
  - Cùng một mục, cùng một trường, hai bên khác nhau (kể cả một bên sửa một bên xoá): **xung đột**. Mỗi xung đột là một thẻ hiện `base`, `theirs` (kèm nguồn: Research, Triage, tab khác) và `mine`, chọn `Keep mine` / `Take theirs`. Còn xung đột thì Save bị khoá và nói rõ còn bao nhiêu; các mục không xung đột vẫn sửa được. Người dùng luôn có đủ ba giá trị để quyết định, không phải đoán.
  - Hợp nhất chạy ở client (client đã có `base`, `theirs` từ GET, `mine`), không thêm route. **Chốt (người dùng duyệt 2026-11-29):** route lưu hàng loạt nhận thêm `base_version` và trả 409 khi lệch, để client tự hợp nhất lại trong im lặng nếu có ghi nền chen vào giữa lúc hợp nhất và lúc Save; người dùng không thấy 409, chỉ thấy xung đột mới nếu có. Quy tắc không ngoại lệ: **còn xung đột thì không Save được**, bất kể bên kia là auto accept, Triage, tab khác hay chính người dùng sửa trước; không có đường "Save đè" nào bỏ qua bước giải.
- Giới hạn: thẻ nhân vật không có bộ đếm version, nên ghi nền vào thẻ chỉ được phát hiện khi so lại với GET lúc hợp nhất, không có lưới 409 (người lưu sau thắng ở khe hẹp giữa hợp nhất và Save). Khi code Timeline: cache timecode theo mtime của file SRT để mở lại không đọc lại.

## D-10 · 2026-11-29 · Một nguồn id cho job và Scope X-ray: catalog giữ cả TVDB id lẫn IMDb id

- Bối cảnh: Scope X-ray (P20a) chỉ đọc cache TMDB nên tìm series bằng TVDB id suy từ `series.key` (`tvdb-…`); job thì hỏi Bazarr lấy dòng series rồi thử TVDB, sau đó IMDb. Series chỉ có IMDb id, hoặc series mà TMDB không biết TVDB id, có cast trong job nhưng X-ray rỗng, nên X-ray nói khác prompt thật.
- Chọn: `catalog_items.imdb_id` (migration 18) điền khi sync; một hàm duy nhất (`_find_tv_id`: TVDB trước, IMDb khi TMDB không biết TVDB) cho job (được gọi mạng) và `cached_cast` (chỉ đọc cache); job lấy id từ catalog trước khi hỏi Bazarr; `cached_cast` trả `CachedCast` có `state`, và `GET …/glossary/scope` trả `tmdb_cast` để giao diện nói rõ khi cast TMDB chưa được tải.
- Vì: hai bên cùng nguồn dữ liệu và cùng thứ tự thử thì không thể chọn hai series khác nhau; giảm một lời gọi Bazarr mỗi job.
- Đã loại: đổi `series.key` sang có IMDb (mồ côi glossary, thẻ, facts đang gắn theo key); để X-ray tự gọi TMDB (mất tính "không gọi mạng"); lưu cast TMDB vào DB (cần bảng và migration, ngoài phạm vi P20a).
- Giới hạn: id chỉ có sau lần sync catalog kế tiếp (trước đó dùng TVDB id trong key và dòng series của Bazarr như cũ); cache chưa nạp thì X-ray vẫn thiếu cast TMDB cho tới khi một job nạp nó, và giao diện nói điều đó.

## D-11 · 2026-12-17 · Làm nhận diện người nói: tuỳ chọn, mặc định bật khi engine sẵn sàng, luồng AV không LLM/VLM

- Bối cảnh: phòng thử P21 trên Malcolm in the Middle S01E01 (`local-state/speaker-test/lab/`, git-ignored; số liệu ở [docs/design/P21-NOTES.md](design/P21-NOTES.md) mục 11). Người dùng gán người nói cho 530/531 cue làm đáp án (`truth-S01E01.csv`). Spike O10: judge `gemini-3.8-flash` chấm xưng hô 310 dòng; bản dịch hiện có trên homeserver 96%, CLI không nhãn 80%, CLI có nhãn đúng 89%; nhãn đúng sửa 10 trong 12 dòng sai của bản hiện có.
- Chọn: làm FR-22 (SPEC v0.28, quyết định #35, ADR-19). (1) Tuỳ chọn, `speaker_enabled` mặc định bật, chỉ chạy khi engine `ready`. (2) Luồng AV: pyannote CPU trên các lô thoại của SRT + MediaPipe/ArcFace ONNX + ảnh TMDB episode credits (có khách mời), cụm giọng nhận tên theo phiếu mặt đang nói. (3) Admin duyệt tên cụm ở Triage. (4) Nhãn là trường riêng trong bundle, không làm Stale bản cũ. (5) Engine là container phụ tuỳ chọn gọi qua HTTP.
- Vì: người dùng coi một dòng sai mỗi tập đã đủ khó chịu, 10 dòng là phần quyết định (80/20). AV 67% đúng ở mức cue, ngang Qwen3.5-4B đọc kịch bản (66%) mà không cần GPU; admin đặt tên cụm cho 72–74%. TMDB episode credits đưa luồng có tên từ 55% lên 66%. Chỉ diarization (62.5 s GPU) thay cho WhisperX + diarization (129 s) vì đã có SRT.
- Đã loại: VLM (Qwen3.5-4B, SmolVLM2) theo cụm hay theo lượt nói (18–43%, dao động giữa các lần chạy; SmolVLM2 trả "Lois" cho mọi cụm); LLM đặt tên cụm (không hơn AV, cần GPU); chỉ đọc chữ (43%); WhisperX phiên âm; extra trong image chính; ffsubsync (dời cue −0.4 đến +1.2 s gần như không đổi độ thuần).
- Giới hạn: chỉ một tập của một series có đáp án; judge là model, chưa có người kiểm; mỗi bản dịch chạy một lần nên chưa biết độ dao động; bản trên homeserver và bản CLI khác cả ngữ cảnh. Thời gian CPU trên VM homeserver chưa đo (SPEC §8 câu 5). Phim hoạt hình chỉ có cụm giọng ẩn danh.

## D-12 · 2026-12-18 · P21 phương án B: Detect speakers là setting tự chạy khi dịch, sửa tên cụm trên trang Tập (không vào Triage)

- Bối cảnh: trước khi code P21a, đối chiếu luồng duyệt hiện tại (`Review` và `Glossary → Triage`, vốn thiết kế cho quyết định cấp **series**) với `speaker_cluster` (cấp **tập**, ~6–10 cụm/tập) và mong muốn của người dùng ("tự detect khi bấm dịch, không thêm nút thủ công").
- Chọn:
  1. **`Detect speakers` là setting (`speaker_enabled`), không có nút thủ công trên trang Tập.** Khi engine báo `ready` (đủ model và yêu cầu phần cứng) thì mặc định bật; khi thiếu điều kiện (`no_engine`, `model_missing`, `unhealthy`, `unsupported`) thì công tắc trong Settings bị tắt kèm lý do.
  2. **Tự động chạy khi bấm dịch, không chặn chờ người duyệt.** Khi người dùng bấm Translate/Retranslate cho tập có SRT chưa có `speaker_tracks`, hàng đợi tự chạy job `speakers` trước (hộp Estimate hiện thêm dòng thời gian CPU ước tính, `0 calls`) rồi dịch luôn.
  3. **Dùng thẳng tên AV đạt ngưỡng phiếu; cụm chưa chắc giữ ẩn danh `S1, S2…`.** Ở P21b, cụm vượt `speaker_min_votes`/`speaker_min_share` đi thẳng tên gợi ý vào lần dịch đầu; cụm dưới ngưỡng (và phim hoạt hình) giữ `S1, S2…`.
  4. **Không đẩy `speaker_cluster` vào `Review` / `Glossary → Triage`.** Danh sách cụm giọng và thao tác sửa/xác nhận tên nằm ngay trên **trang Tập / Unit** (chọn nhanh từ cast của tập + xem vài cue mẫu, lưu vào `speaker_names`), sửa khi cần rồi bấm Retranslate.
- Vì: đổ ~150 thẻ `speaker_cluster`/mùa vào Triage làm ngập badge `Review`, phá nút `Accept all` của series, lẫn vai trò với Glossary (nhãn người nói không ghi vào glossary), và bỏ rơi phim lẻ (không có Triage). Chặn dịch chờ duyệt theo từng tập lại phá trải nghiệm bấm dịch rồi để đó và `auto_request`; dịch bằng `S1…` rồi bắt duyệt và dịch lại thì tốn gấp đôi tiền LLM.
- Đã loại: nút thủ công `Detect speakers` trên trang tập; cổng `Waiting · review speakers` chặn dịch chờ duyệt trước mỗi tập (phương án A); đổ thẻ `speaker_cluster` vào Flashcard Deck của `Glossary → Triage` (SPEC FR-22.6 v0.28).
- Đánh đổi: cụm đạt ngưỡng AV vẫn có tỉ lệ sai nhất định (spike S01E01: AV 67% đúng so với 72–74% người đặt tên cụm); khi bị lệch ở một tập cụ thể, admin mở trang Tập sửa tên cụm và dịch lại tập đó.

## D-13 · 2026-12-18 · P21a: cách job `speakers` chờ và bỏ qua, và những chỗ code lệch chữ của SPEC

- Bối cảnh: khi code P21a, D-12 và FR-22 để mở một số chi tiết của việc "tự chạy `speakers` trước khi dịch".
- Chọn:
  1. **Chờ ở lúc chạy job dịch, không phải lúc xếp job.** `process_job` gọi `SpeakerService.gate(job)` sau các bước bỏ qua (đã có phụ đề đích, Bazarr không còn thiếu, ngoài `GST_ONLY_PATHS`), nên tập sắp bị bỏ qua không tốn CPU. Chưa có track và engine `ready` thì xếp một job `speakers` (ưu tiên +1, giữ `created_at` của job dịch để lên trước) rồi job dịch sang `waiting` với lý do mới `speakers`, theo đúng khuôn của `context`; job `speakers` xong thì đánh thức nó.
  2. **Hạn chờ là `speaker_wait_minutes` tính từ lần chờ đầu** (`speakers_since` trong job). Quá hạn (hoặc job `speakers` biến mất mà không có track) thì dịch chạy tiếp không nhãn, ghi event `speakers.timeout` / `speakers.skipped`. `0` = vẫn xếp job nhưng không chờ. Mặc định 30 phút là tạm, chờ số đo trên VM homeserver (SPEC §8 câu 5).
  3. **Lỗi của engine không bao giờ chặn dịch.** Không có video, không đọc được SRT nguồn, engine báo lỗi hay `gate` gặp ngoại lệ: dịch chạy tiếp không nhãn.
  4. **Job `speakers` đi qua cùng hàng đợi nhưng không qua bộ chọn model và breaker** (không gọi model: `_decide` trả rỗng theo `payload.kind`, `_blocked` bỏ qua), ở nhóm `READING_KINDS`. Nó không có `subtitle_path` nên không có cửa sổ settle.
  5. **`media_fingerprint` là `size:mtime`, không kèm thời lượng** như chữ của ARCHITECTURE ADR-19. Worker không biết thời lượng nếu không đọc file; cỡ và mtime đủ để thấy video bị thay.
  6. **Engine nói chuyện bằng `http.server` của thư viện chuẩn** (không FastAPI), nằm ngoài uv workspace (`apps/speaker-engine`, `requirements.txt` riêng) để torch không vào `uv.lock`; test của nó chỉ cần thư viện chuẩn và chạy trong CI. Image riêng, chỉ amd64, có workflow riêng.
- Đánh đổi: engine phân tích khoá luồng worker duy nhất trong lúc chạy (lease vẫn gia hạn); với tập dài trên CPU yếu, hạn chờ có thể cạn trước khi track xong, khi đó track vẫn được lưu và dùng cho lần dịch sau.

## D-14 · 2026-12-18 · P21b và P21c: tên cụm giọng, ngưỡng phiếu và nhãn trong bundle

- Bối cảnh: khi code P21b/P21c, D-12 và FR-22 để mở cách lưu tên đã sửa, ai giữ ngưỡng phiếu, ảnh cast đi sang engine thế nào và khi nào nhãn được dùng.
- Chọn:
  1. **`speaker_names` khoá theo `track_id`, không theo tập** (migration 20). Track mới đánh số lại `S1…` nên tên cũ không còn đúng; tên bị xoá cùng track khi dọn. Tên rỗng `""` = ẩn danh có chủ ý và thắng tên AV; xoá hàng (nút `Back to automatic`) = quay về tự động. Thứ tự: tên admin > tên AV đạt ngưỡng > `S1…`.
  2. **Worker giữ ngưỡng, engine chỉ trả phiếu thô** (`{nhãn: {tên: số phiếu}}`). `speaker_min_votes` (2) và `speaker_min_share` (0.5) được áp lúc đọc nên đổi ngưỡng không cần chạy lại engine; hai tên đồng phiếu không cho tên nào.
  3. **Ảnh cast gửi dạng URL**, engine tự tải và chỉ từ `image.tmdb.org` (https, cổng 443, không user). ADR-19 cho phép URL hoặc byte; URL giữ request nhỏ. `cast_refs` của `TmdbMetadata` không nằm trong Protocol `Metadata`, `SpeakerService` nhận hàm được nối ở `worker.py`.
  4. **Tầng mặt là phần thêm, không bao giờ chặn giọng.** Thiếu model mặt hay lỗi thì engine trả cụm không phiếu kèm `faces_note`. `pipeline_version` thêm hậu tố `+faces1` khi có model mặt nên máy được cài thêm model sẽ tạo track mới. Cụm được đặt tên trên các nhóm mặt của cả tập (như spike), không theo từng cue.
  5. **Nhãn chỉ dùng khi `speaker_enabled` bật và track làm từ đúng sha256 của SRT nguồn đang dùng.** Không cần engine đang `ready` (track đã lưu vẫn gắn nhãn).
  6. **Bundle v4 chỉ khi có nhãn.** Tập không nhãn vẫn ghi version 3, không có khoá `speaker`, nên bundle và hash giữ nguyên byte (test ghim hash). `context_hash` thêm vân tay nhãn chỉ khi có nhãn: bản dịch có nhãn không lấy từ cache không nhãn. `PROMPT_VERSION` không đổi vì prompt không nhãn không đổi.
  7. **Đặt tên không làm Stale** (tiêu chí 29 h): Stale chỉ tính từ glossary và memory; tab Speakers nói rõ tên chỉ dùng cho lần dịch sau.
- Lỗi tìm ra khi làm: `settings()` mà worker chạy trên đó không có các khoá `speaker_*` nên công tắc lưu từ console không tới worker (lỗi của P21a); đã sửa và có test.
- Đánh đổi: track tạo khi TMDB chưa có cast sẽ không có phiếu mãi mãi (track bất biến); cần track mới (video hoặc SRT thay, hoặc engine mới). Đổi lại, đổi tên một cụm luôn làm đổi vân tay nhãn nên lần dịch sau không lấy nhầm từ cache.
- Chưa làm: đo lại judge xưng hô O10 trên S01E01 với nhãn từ engine thật (cần engine chạy và khoá Gemini); `engine/diarizer.py` và `engine/faces.py` chưa chạy trên tập thật; số phiên bản `mediapipe`, `onnxruntime` trong `requirements.txt` chưa kiểm.

## D-15 · 2026-12-20 · P21: engine chạy thật; không thêm giới tính của người nói

- Bối cảnh: lần chạy thật đầu tiên trên homeserver cho kết quả tốt ở trường hợp bình thường, nhưng một ca hỏng: người đàn ông ở đầu dây điện thoại với Lois được dịch như phụ nữ (mô hình tự suy từ ngữ cảnh). Engine không biết giới tính của giọng.
- Chọn: **không làm gì thêm cho ca này.** Không thêm bộ phân loại giới tính, không đưa "giới tính chưa biết" vào prompt. Cách chữa tạm: đặt tên cho giọng trong tab Speakers rồi dịch lại.
- Lý do: một nhãn giới tính sai tệ hơn việc để mô hình đoán từ ngữ cảnh; chưa có số đo độ chính xác; ca này hiếm (người ở đầu dây không có mặt, không tên). Chi tiết và hướng nếu làm sau: [docs/design/P21-NOTES.md](design/P21-NOTES.md) mục 12.
- Cập nhật cho D-14: số phiên bản `mediapipe` (0.10.21) và `onnxruntime` (1.20.1) đã sửa và image build xanh; `diarizer.py` và `faces.py` đã chạy trên homeserver (một tập). Thời gian trên VM và đo lại O10 vẫn chưa làm.

## D-16 · 2026-12-21 · P22: duyệt cạnh hình và tiếng; app chính sở hữu media; Prepare là mốc phát hành

- Bối cảnh: dùng thật P21 trên Malcolm S02E01–E03: 1, 3–4 và 0 câu sai, đều là xưng hô (hai giọng gần nhau trong một đoạn thoại; người được nhắc không có mặt). Admin đánh giá việc duyệt là nút thắt ("ác mộng") và muốn một cuộc cách mạng UX học từ Aegisub và OOONA Tools. Đề xuất: [docs/design/P22-REVIEW-UX.md](design/P22-REVIEW-UX.md).
- Chọn (câu trả lời của admin):
  1. **Bản proxy riêng của app** (H.264 540p, ~150 MB mỗi tập) để phát trong trình duyệt; xử lý hình và tiếng chuyển vào **app chính**, engine người nói vẫn tuỳ chọn (ADR-20, đề xuất).
  2. Chấp nhận dung lượng cache, có thời hạn và trần.
  3. Thứ tự: chỉn chu và Edit mode → media trong app chính → thẻ "Who is this voice?" → Prepare → Watch → Fix trên player.
  4. **Prepare (duyệt một lượt trước khi dịch) là blocker của bản phát hành sắp tới**, nên lên trước Watch.
  5. **P22 làm trước phần còn lại của P21** (đo engine trên VM, judge O10), vì kiến trúc đổi.
- Vì: không có hình và tiếng thì mọi cải tiến thẻ chữ chỉ giảm nhẹ; proxy riêng không phụ thuộc Jellyfin; giữ engine tuỳ chọn để người không có model vẫn duyệt được.
- Đánh đổi: image chính nặng thêm vì ffmpeg; scheduler thành hai làn (CPU và model); đĩa cache ngoài `/state`; quyết định cũ "không sửa inline" (UX.md 6.5) bị thay bằng Edit mode.
- Đã loại: luồng Jellyfin; chỉ tiếng và ảnh tĩnh; chuyển mã khi đang xem; container media thứ hai; engine tạo proxy.

## D-17 · 2026-12-22 · P22a: lưu hàng loạt qua route corrections sẵn có, chống ghi đè bằng sha256 của file

- Bối cảnh: PLAN P22a ghi "route lưu hàng loạt" với `base_version`/409. `POST /api/units/{id}/corrections` đã nhận `edits[]` thành một phiên bản.
- Chọn: giữ route đó, thêm `base_sha256` tuỳ chọn và ghi corrections trong một transaction.
- Vì: không thêm route trùng việc; số phiên bản không đủ làm dấu vì các lần sửa trong `edit_coalesce_minutes` gộp vào cùng một số, và file sửa ngoài không tăng số.
- Đánh đổi: client cũ không gửi `base_sha256` vẫn ghi đè như trước. Kiểm và ghi được khoá giữa các lần sửa với nhau, không khoá với job dịch lại đang chạy (job đó đã có luật `candidate` khi bản gốc đổi).

## D-18 · 2026-12-22 · P22b: MP4 thường có `+faststart`, ảnh mặt trong database, ước lượng CPU tạm

- Bối cảnh: ADR-20 ghi "MP4 phân mảnh" cùng `+faststart`, và ảnh mặt "lưu vào cache của tập".
- Chọn: (1) `review.mp4` là MP4 thường với `+faststart` (moov ở đầu), không phân mảnh. (2) Ảnh mặt lưu ở bảng `speaker_faces` theo track, không ở cache. (3) Dòng Estimate `Prepare media` dùng hệ số tạm 0,3 giây CPU cho 1 giây video, độ dài lấy từ cue cuối.
- Vì: hai cờ MP4 loại trừ nhau và Safari chỉ cần Range để tua; dọn cache không được làm mất thứ chỉ engine tạo lại được (mất hàng giờ CPU); chưa có số đo trên VM.
- Đánh đổi: file chỉ phát được khi đã ghi xong (job vốn đổi tên thư mục khi xong); database nặng thêm vài trăm KB mỗi track; con số phút trong Estimate có thể lệch nhiều.

## D-19 · 2026-12-22 · Gộp 22 migration thành một baseline trước bản phát hành đầu

- Bối cảnh: chưa phát hành lần nào; chỉ có một database thật (homeserver, schema 20).
- Chọn: `MIGRATIONS` còn một script tạo toàn bộ schema (version 1); database cũ được chuyển một lần bằng script nằm ngoài repo, sau khi backup. Database có version cao hơn build bị từ chối lúc khởi động.
- Vì: chuỗi migration chỉ phục vụ người đã cài bản cũ, mà chưa có ai.
- Đánh đổi: không còn nâng cấp tự động từ build trước; lùi về image cũ phải khôi phục backup. Từ bản phát hành đầu lại thêm migration như thường.

## D-20 · 2026-12-22 · Mỗi lần Save là một phiên bản; hỏi trước khi ghi và trước khi rời

- Bối cảnh: web-test P22a: sửa hai lần trong `edit_coalesce_minutes` chỉ còn một phiên bản, bản ở giữa mất. Edit mode đã gom nhiều câu vào một lần Save.
- Chọn: bỏ việc gộp và cài đặt `edit_coalesce_minutes`; câu đang gõ là nháp trong trình duyệt; `Save` hỏi xác nhận rằng sẽ tạo phiên bản mới; rời trang còn nháp thì cảnh báo.
- Vì: người dùng quyết; phiên bản là thứ để hoàn tác, gộp ngầm làm mất điểm hoàn tác.
- Đánh đổi: History dài hơn (retention vẫn dọn như cũ); thêm một lần chạm mỗi Save. Key cũ còn trong database bị bỏ qua.

## D-21 · 2026-12-23 · Few-shot enrollment giọng, mẫu chỉ từ câu admin đã xác nhận

- Bối cảnh: tập Malcolm còn 2–8 giọng phải duyệt, một giọng có khi là hai người. Đo trên homeserver (`scripts/spikes/voice_enroll.py`, model embedding của pyannote, 63 câu đã gán tên của S02E01, 2 giọng): xác nhận 1/2/3 câu mỗi người thì đúng 91/97/99% trong các diễn viên của cảnh, 61/83/89% khi so với mọi diễn viên; mẫu tự lấy từ mặt chỉ 29% (trung bình) đến 76%.
- Chọn: làm ở P22c2; mẫu là câu admin xác nhận, lấy trung bình; người dùng bấm khi cần, không có ngưỡng kích hoạt.
- Vì: admin quyết sau khi xem số đo.
- Đánh đổi và chưa biết: số đo nằm trong một tập, có thể cùng cảnh, nên lạc quan; mẫu xác nhận dùng sang tập khác chưa đo.

## D-22 · 2026-12-23 · Duyệt giọng là một bước của "Review first, then translate"; dịch lại cả tập; đo mẫu liên tập trước

- Bối cảnh: người dùng muốn chọn few-shot enrollment, duyệt, rồi chạy lại job theo cách "Duyệt một lượt rồi dịch" (W2). Lúc bấm dịch chưa ai biết tập có mấy giọng khó, nên không thể hỏi "có enrollment không" ở đó.
- Chọn: (1) W2 vào từ nút Translate: `Translate now` hoặc `Review first, then translate`; không có nút `Prepare` riêng; enrollment nằm trong bước Voices. (2) Tập đã dịch: sửa giọng rồi dịch lại **cả tập**; dịch lại riêng các đoạn đổi người nói để sau. (3) Đo mẫu xác nhận ở E01 dùng cho E02/E03 **trước** khi chốt phần UX liên tập.
- Vì: chọn cách làm (dịch luôn hay duyệt trước) là câu người dùng trả lời được ngay; dịch lại theo khoảng hiện chỉ nhận một khoảng liền mỗi job, còn câu đổi người nói thường rải rác.
- Đánh đổi: dịch lại cả tập tốn call hơn dịch lại vài đoạn; bước duyệt không giữ job chờ, nên job dịch được tạo mới sau khi duyệt.
- Sửa D-21: mẫu chỉ lấy từ câu đã nghe và xác nhận **từng câu**; tên đặt cho cả giọng không còn là mẫu, vì một giọng có khi là hai người.

## D-23 · 2026-12-23 · Số đo mẫu giọng liên tập (E01 → E02/E03): chưa đủ để chốt

- Đo: `scripts/spikes/voice_enroll.py` trên homeserver, track 4 (S02E01, 63 câu admin gán tên, 4 diễn viên) và track 2, 3 (S02E02, S02E03). E02/E03 chưa có câu nào admin gán tên.
- Kết quả liên tập: giọng của E02 đúng 7/10, E03 đúng 6/10, **chấm theo tên từ mặt** (đáp án gần đúng); mẫu gồm cả mẫu tự lấy từ mặt, không chỉ câu đã xác nhận. Vì vậy đây không phải phép đo cho cách làm của D-22.
- Trong E01 lặp lại D-21: k=1/2/3 câu mỗi người đúng 91/97/99% trong các diễn viên của cảnh, 61/83/89% so với mọi diễn viên.
- Chưa quyết: dùng chung mẫu trong series. Cần admin gán tên vài chục câu ở E02/E03 rồi đo lại, mẫu chỉ từ câu đã xác nhận (script cần thêm phần chấm đó). Cho tới lúc đó mẫu chỉ dùng trong tập (FR-23.8).

## D-24 · 2026-12-24 · Số đo mẫu đã xác nhận, E01 → E02 (bổ sung D-23)

- Đo: `scripts/spikes/voice_enroll.py` phần 6, mẫu **chỉ** từ câu admin đã xác nhận ở S02E01 (225 câu), chấm trên 51 câu admin gán tên ở S02E02. E03 chưa có câu nào.
- Kết quả E01 → E02: 86–88% (trung bình mẫu), 88–90% (top 8); câu từ 1,5 s: 92–94%. Sai 3 câu của Hal do E01 không có mẫu Hal; không tính Hal thì 45–46/48. Thêm 1/2/3 câu của E02 mỗi người: 90/91/92%. Chỉ 1/2/3 câu của E02, không dùng E01: 74/84/87%.
- Tên theo mặt đúng 0/51 trên các câu này (câu admin chọn thuộc các giọng khó), nên đây không phải mẫu ngẫu nhiên của tập.
- Sửa số của D-21 (đo khi mới có 2 diễn viên): trong E01 với 11 diễn viên, 1/2/3/8 câu mỗi người đúng 77/85/88/91%; leave-one-out 91%. Mẫu tự lấy từ mặt: 19% (trung bình), 32% (top 8).
- Giới hạn: một cặp tập liền nhau cùng mùa, một series.
- Chưa quyết: dùng chung mẫu trong series (đề xuất: dùng, vẫn giới hạn ứng viên ở diễn viên có trong tập và giữ bước kiểm ngược).

## D-25 · 2026-12-24 · Mẫu giọng đã xác nhận dùng chung cả series

- Bối cảnh: D-24 đo E01 → E02 đúng 86–90% chỉ với mẫu của E01.
- Chọn: người dùng quyết dùng chung mẫu trong series. Ứng viên vẫn chỉ là diễn viên có trong tập, giữ bước nghe lại các câu kém chắc nhất, người chưa có mẫu thì vẫn hỏi. Duyệt nhiều tập một lượt và "tập sau chỉ hỏi người mới" vào thiết kế.
- Vì: số đo cho thấy mẫu dùng sang tập khác được.
- Đánh đổi: một câu xác nhận sai ảnh hưởng nhiều tập, nên phải gỡ được mẫu; mới đo một cặp tập liền nhau của một series.

## D-26 · 2026-12-24 · Các chỗ chốt khi code khớp theo giọng (P22c2)

- Ngưỡng khớp: độ giống ≥ 0.25 và hơn người thứ hai ≥ 0.05 (cosine), còn lại là `unclear`. **Chưa đo**: D-24 gán tên mọi câu. Chỉnh sau khi chạy trên track thật.
- Thứ tự tên trong prompt: tên theo câu > tên giọng admin đặt > khớp đã Apply > tên theo mặt > `S1`. Khớp thắng `Not sure`, vì khớp theo từng câu là cách gỡ một giọng không nói được là ai.
- Track mới của cùng phụ đề nguồn mang theo tên theo câu; tên cả giọng chỉ mang theo khi giọng mới có đúng các câu cũ. Dọn track không xoá track duy nhất còn giữ câu đã xác nhận có vector.
- Mẫu chỉ so được trong cùng model embedding (engine ghi tên model theo nội dung file).
- Migration thứ hai (schema 2), không sửa baseline: production đang chạy schema 1.

## D-27 · 2026-12-25 · Ảnh đi với tên người nói

- Mỗi câu tối đa 3 gợi ý có ảnh, còn lại trong bảng `Someone else…`: thêm một chạm, đổi lại hàng nút không còn 12 tên.
- Ảnh TMDB do máy chủ tải (chỉ địa chỉ ảnh TMDB, giữ trong bộ nhớ, mất khi khởi động lại), không để iPad gọi ra ngoài.
- Mặt cắt từ tập được ưu tiên dù có thể nhầm người; bảng chọn hiện cả ảnh TMDB nhỏ để đối chiếu.

## D-28 · 2026-12-28 · Duyệt giọng là một luồng có điểm dừng, làm trước P22d

- Bối cảnh: dùng thật S02E02, người dùng không biết khi nào xong và không đi tiếp được. Khối theo câu (P22c2) và thẻ theo giọng (P22c) hiện cùng lúc, trái với UX 6.10.5; danh sách kiểm tự thêm câu; sau `Apply` không có bước kế.
- Chọn: People (≤ 5 người) → Check (≤ 5 câu hỏi, chốt từ đầu) → Result (`N lines changed speaker`, dịch lại hoặc giữ). Thẻ theo giọng thành mục phụ, không bỏ: vai khách mời và tập không nhận ra mặt nào vẫn cần.
- Câu chưa có tên của một giọng đã có câu mang tên riêng thì không mang nhãn, thay vì `S9`: prompt coi nhãn khác nhau là người khác nhau.
- Không bỏ qua câu ngắn khi hỏi: xưng hô tiếng Việt vẫn phụ thuộc người nói. Chỉ bỏ câu chỉ có nhạc.
- Đánh đổi: có trần nên một số câu giữ tên theo mặt hoặc không có tên; Result nói rõ bao nhiêu câu. P22d lùi lại một bước. Các trần 5/5 và mức "nửa số câu" là số chọn, chưa đo.

## D-29 · 2026-12-28 · Số đo ngưỡng khớp giọng trên track thật (chưa đổi ngưỡng)

- Nguồn: đọc DB production (chỉ đọc), S02E01 (246 câu admin xác nhận, 13 người) và S02E02 (55 câu, 7 người, 6 người chung). Đáp án là chính câu trả lời của admin; một series, hai tập.
- Mỗi ô: tỉ lệ câu được đặt tên / tỉ lệ đúng trong số đó. Lead giữ 0.05.

| Ca | sim 0.25 (đang dùng) | sim 0.35 | sim 0.40 |
|---|---|---|---|
| Mẫu E01 → E02 | 93% / 86% | 87% / 88% | 82% / 91% |
| Trong E01, 3 mẫu mỗi người | 86% / 93% | 79% / 95% | 71% / 96% |
| E02: 3 mẫu mỗi người + mẫu E01 | 88% / 96% | 86% / 95% | 81% / 98% |
| Mẫu E02 → E01 (nhiều người chưa có mẫu) | 64% / 79% | 51% / 89% | 43% / 92% |

- Đọc: khi mọi người nói đều đã có mẫu, nâng sim đổi ít câu có tên lấy rất ít độ đúng. Khi tập có người chưa có mẫu, 0.35 giảm số tên sai từ khoảng 33 xuống 14 (trên 246 câu).
- Câu ngắn hơn 1,5 s kém hơn rõ (0.25/0.05: 76% / 87%, so với 89% / 95%).
- Đề xuất, chờ người dùng quyết: `MATCH_MIN_SIMILARITY` 0.25 → 0.35, giữ lead 0.05. Lead 0.10 đúng hơn nhưng bỏ tên nhiều câu hơn (E01 → E02: 73% / 90%).
- Chưa đo: trần 5 người / 5 câu hỏi.

## D-30 · 2026-12-29 · P22d: những chỗ chọn khi code "Review first"

- Hai lựa chọn `Translate now` và `Review first, then translate` nằm trong hộp Estimate, nên mọi nút Translate có chúng mà không thêm menu.
- Chọn nhiều tập thì mỗi tập một lượt duyệt trên trang của nó; không có màn gộp nhiều tập. Mẫu giọng dùng chung series nên người đã trả lời không bị hỏi lại.
- Estimate ghi số call gợi ý là mức tối đa (3 mỗi series và ngôn ngữ): trước khi đọc facts không biết có bao nhiêu ứng viên.
- Đánh đổi: job `suggest` chỉ xếp sau `extract` theo thứ tự hàng đợi; nếu `extract` phải chờ thử lại thì `suggest` có thể chạy trên facts cũ.

## D-31 · 2026-12-29 · P22f: những chỗ chọn khi code "Fix trên player"

- Giờ chỉnh tay nằm trong correction `cue_edit` và được ghi đè lên giờ của source sau mỗi lần dịch. Đánh đổi: dòng đã chỉnh giờ cũng bị khoá chữ; chồng giờ chỉ cảnh báo, không chặn.
- Video nhỏ nằm trong vùng soạn dính đáy, lặp câu khi đang phát; bấm `Repeat line` để bắt đầu (iOS không cho tự phát).
- `Make this a rule` ghi rule cho cả series và thay rule đang có của cặp (kể cả rule theo mốc tập), rồi dịch lại một khoảng liền từ câu đầu tới câu cuối giữa hai người; câu đã sửa tay giữ nguyên. Người nghe suy từ câu liền kề trong 3 s.

## D-32 · 2026-12-29 · Ngưỡng khớp giọng: sim 0.35, lead 0.05

- Người dùng đồng ý đề xuất của D-29. Đánh đổi: ít câu được đặt tên hơn (E01 → E02: 93% → 87%), đổi lại ít tên sai hơn, rõ nhất khi tập có người chưa có mẫu.

## D-33 · 2026-12-30 · Player dùng `media-chrome` (bản thử)

- Người dùng: điều khiển tự làm không giống player, và phải xem toàn màn hình mới hiểu ngữ cảnh. `media-chrome` (MIT, web component quanh thẻ `<video>`) lo thanh điều khiển, toàn màn hình và tự ẩn; app chỉ thêm phụ đề, flag và lời thoại bên trong.
- Đánh đổi: thêm một phụ thuộc web; test thay các phần của thư viện bằng hộp trống, nên điều khiển chỉ kiểm được trên trình duyệt.
- Chưa kiểm: iPad, iframe Organizr.
- 2026-12-31, người dùng sau khi thử: nút câu trước, câu sau phát ngay, không chờ Play.
- 2026-12-31, theo người dùng: chế độ mặc định là phát từng câu rồi dừng (`Line`), lặp câu là một nút trong player, điều khiển đặt ở mép trên và mép dưới. Đánh đổi: muốn xem liền phải bấm `All`; lựa chọn chưa được nhớ giữa các lần mở.

## D-34 · 2027-01-01 · Trang tập quanh một player, theo dõi việc theo tập

- Người dùng duyệt wireframe P23 và chốt: giữ `Activity` trên menu; hai chức năng duyệt mang hai tên, `Review` cho một tập đang duyệt và `Suggestions` để xem mọi đề xuất; làm theo dõi việc trước, trang tập sau.
- Chọn: tiến độ ghép từ `jobs` và `preparations` ở server (`GET /api/progress`), một dòng mỗi (tập, ngôn ngữ). Đã loại: ghép ở web từ `/api/queue`, vì danh sách đó cắt ở 100 job mỗi trạng thái và không cho biết job nào thuộc lượt chuẩn bị nào.
- Đánh đổi: thêm hai route đọc và một route dừng; địa chỉ tab cũ phải giữ bằng chuyển hướng.
- Chi tiết: `docs/design/P23-EPISODE-PAGE.md`.

## D-35 · 2027-01-01 · Stop trên thanh bước cũng quên lượt duyệt

- Chọn: `POST /api/units/{id}/stop` dừng các job mở của (tập, ngôn ngữ) và xoá dòng `preparations`. Đã loại: chỉ dừng job, vì dòng còn lại sẽ hiện ngay là `Your review` dù người dùng vừa bấm dừng.
- Đánh đổi: muốn duyệt lại thì phải yêu cầu lại; quyết định đã lưu (giọng, xưng hô, tên) không mất. `DELETE …/prepare` vẫn để job chạy tiếp như cũ.
