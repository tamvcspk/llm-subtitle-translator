# Ghi chép thiết kế sau P20: khởi động series mới, lore, chi phí, quy trình (nháp, 2026-12-12; cập nhật 2026-12-13, mục 10)

> **Trạng thái: nháp để lên kế hoạch.** Chưa có gì ở đây là FR, ADR hay quyết định. Khi một mục được chốt, nó chuyển sang
> SPEC/ARCHITECTURE (qua skill `design-docs`) và `docs/DECISIONS.md`; mục đó ở đây được gạch tên và ghi nơi nó đến.
>
> Nguồn: một phiên phản biện nhiều vòng giữa người dùng (kèm một bản proposal viết ngoài) và Claude Code, đối chiếu từng
> nhận định với code tại `8550767` (không chạy app, không gọi model).

Nhãn dùng trong tài liệu:

- **Đã kiểm**: nhận định có bằng chứng trong code (file và dòng ghi kèm).
- **Đồng thuận**: hai bên cùng đồng ý là hướng đúng. Vẫn là nháp, chưa thành FR.
- **Chưa chốt**: ý tưởng còn đang cân nhắc.
- **Đã loại**: đã cân nhắc và bỏ, có ghi lý do.
- **Mở**: câu hỏi cần số liệu hoặc quyết định của người dùng.

---

## 1. Vấn đề gốc

Dịch cả một series mới thì glossary vẫn trống suốt đợt dịch. Tên riêng, thuật ngữ và xưng hô không thống nhất từ tập 1.
Theo chẩn đoán, lỗi không nằm ở lõi (`subcore`, TMDB, Triage của P20 đều đã có), mà ở cách các bước được nối với nhau
khi bắt đầu một series.

Song song là vấn đề chi phí. Người dùng đã tiêu khoảng 15$ token trong lúc thử nghiệm. Khi vận hành thật, số phim cần
dịch sẽ lớn hơn nhiều, nên phải cân bằng giữa hoá đơn và độ chính xác.

## 2. Findings đã kiểm trong code

| # | Nhận định | Bằng chứng |
|---|---|---|
| F1 | Bootstrap chỉ giữ job của policy, không bao giờ giữ request của admin (đúng ý FR-15.4). Dịch tay cả series khi glossary trống thì không có gì cảnh báo. | `services/bootstrap.py:12` |
| F2 | Story memory mặc định tắt (D-08). Khi tắt thì không lấy cast TMDB, không trích facts, không sinh đề xuất. | `docs/DECISIONS.md` D-08; `jobs/translation_attempt.py:114-117` |
| F3 | Job `suggest` do dịch kích hoạt chạy ở `AUTO = 0`. Job `research` chạy ở `INTERACTIVE + 1 = 201`. Số lớn hơn chạy trước. Vì vậy `suggest` chạy sau cả đợt dịch. | `services/proposals.py:282`, `services/research.py:49`, `domain/queue_policy.py:13` |
| F4 | `extract` là một lần gọi model riêng, có cache theo `(unit, sha256 của source, prompt version)`. Trích trước rồi dịch sau không tốn thêm lần nào. | `services/memory.py:215-258` |
| F5 | Một term hoặc nhân vật phải xuất hiện ở ít nhất 2 tập mới được đề xuất (`MIN_UNITS = 2`). Mồi bằng 1 tập là không đủ. | `packages/subcore/src/subcore/suggest.py:63` |
| F6 | Hash luật băm **mọi** thẻ nhân vật của series. Term và address rule thì được lọc theo tập (`for_episode`). Thêm một thẻ ở mùa 2 làm Stale cả mùa 1. | `domain/rules.py:36-46`, `:135` |
| F7 | Dịch tập N khi memory bật thì trích facts của **mọi tập trước** N. Bật memory rồi dịch từ S03 kéo theo việc trích cả S01–S02. | `services/memory.py:271-288` |
| F8 | Term được tự duyệt không mang mốc `from` (chỉ đề xuất address rule có `change_from`). Duyệt giữa mùa làm Stale các tập đã dịch. | `services/suggestions.py:328`, `:462` |
| F9 | Đề xuất từ facts không mang `sources`, nên không bao giờ tự được duyệt. Chỉ `research` (≥ 2 nguồn web) mới tự duyệt term được. | `services/proposals.py:8-10` |
| F10 | Đã có nút "Extract facts" (`refresh_context`), nhưng job `extract` không gọi `after_facts`. Payload của nó cũng không có ngôn ngữ đích. | `services/unit_context.py:135-161`, `jobs/read_jobs.py:44-69`, `jobs/enqueue.py:169-190` |
| F11 | Series mới đồng bộ từ Bazarr chưa có dòng trong bảng `series`/`units`. Tab Glossary và Context chặn bằng câu "Translate an episode first". | `apps/web/src/pages/series/GlossaryTab.tsx:12,119`, `ContextTab.tsx:166-167` |
| F12 | Queue chọn job theo (độ ưu tiên kể cả phần cộng do chờ lâu, lần cuối series được phục vụ, `created_at`). `extract`, `suggest` và `research` của một series có chung khoá series, nên cùng mức ưu tiên thì chạy theo thứ tự tạo. Gộp job thì nâng ưu tiên lên mức cao hơn. | `domain/queue_policy.py:51-64`, `jobs/jobs.py:293-305` |
| F13 | Lúc chưa có facts thì không xếp được `research` (`BLOCKED_NO_TERMS`). | `services/research.py:161-170` |
| F14 | Chỉ prompt dịch mới sửa chính tả tên theo TMDB. Facts lưu trong DB vẫn là bản thô, và `suggest` đọc bản thô đó. Lỗi này có từ trước, không riêng P21. | `services/memory.py:377-379`, `services/proposals.py:105-124` |
| F15 | Màn Triage không tự tải lại khi đang có job chạy. | `apps/web/src/pages/Review.tsx:297` |
| F16 | Đề xuất được khử trùng theo khoá danh tính dựng từ tên. Đổi chính tả trước khi sinh đề xuất sẽ làm đề xuất cũ (kể cả đã reject) quay lại dưới tên mới. | `services/proposals.py:144-184` |
| F17 | Trường `gender` trong `aggregate_credits` của TMDB là giới tính **diễn viên**, không phải nhân vật. | Hợp đồng API của TMDB; `adapters/tmdb.py` hiện chỉ đọc tên |

## 3. ~~Ý tưởng đồng thuận: khởi động series (tạm gọi P21a)~~ (Đã loại 2026-12-13, xem mục 10.1)

> Thay bằng "Story memory luôn bật": khi memory bật, tập đang dịch được trích facts của chính nó (mục "This episode")
> trước khi dịch, nên bước mồi riêng, nút Prepare, cảnh báo "series chưa sẵn sàng" và thứ tự job 3a không cần nữa.
> Phần dưới giữ lại làm lịch sử.

1. **Estimate của translate báo series chưa sẵn sàng.** Khi request nhắm một series, câu trả lời `estimate_only` có thêm
   `glossary_empty`, `pending_suggestions`, `memory_enabled`. `EstimateSheet` chỉ thêm một dòng cảnh báo và một nút phụ:
   - `pending_suggestions > 0`: "Review suggestions (N)", mở Triage.
   - còn lại: "Prepare series first…".
2. **`POST /api/catalog/series/{catalog_id}/prepare`** nhận `catalog_id` để chạy được với series chưa có `series_id` (F11).
   - `estimate_only` chỉ đọc, không ghi gì. Theo mẫu của `set_bootstrap`.
   - Khi xác nhận: `upsert_series`, `register_entry`, bật memory nếu được chọn, rồi xếp job theo thứ tự (xem mục 3a).
   - Chọn tối đa **3 tập đầu có phụ đề nguồn** trong số tập đang cần dịch, theo story order. Bắt đầu từ S03 thì chỉ đọc 3
     tập của S03.
   - Checkbox bật Story memory không tích sẵn, và ghi rõ số call phát sinh khi dịch thật (F7). Ghi thêm: tắt memory thì
     glossary chỉ lớn lên từ 3 tập mồi, không có đề xuất bồi đắp về sau.
3. **Mở khoá tab Glossary và Context** khi chưa có `series_id`: có nút khởi tạo series tại chỗ.
4. **Triage hiện dải tiến độ** khi series có job `extract`/`suggest`/`research` đang mở, và tự tải lại khi job xong (F15).

### 3a. Thứ tự job của Prepare (Claude đề xuất, người dùng chưa xác nhận lại)

- Xếp 3 job `extract`, rồi 1 job `suggest` có cờ `seed: true`, tất cả ở `INTERACTIVE`. Theo F12, `suggest` chạy sau cả 3
  `extract`.
- `suggest(seed)` chạy xong thì tự xếp `research` (bỏ qua nếu bị chặn theo F13).
- Hook `after_facts` giữ nguyên ở `AUTO`. Đường dịch thẳng không đổi hành vi, nên không nổ 3×N call.
- Cần một test khẳng định queue chỉ chạy một job mỗi lúc. Chưa kiểm tận nơi; không thấy cấu hình chạy song song.
- Ghi thành một mục D-xx: "chuỗi job của Prepare, hook không đổi".

### 3b. Tiêu chí đo (nháp)

- Unit test (provider `fake`):
  - series chưa có `series_id` vẫn trả `glossary_empty`;
  - Prepare tạo đúng 3 `extract`, rồi đúng 1 `suggest` và tối đa 1 `research`;
  - dịch 10 tập khi chưa Triage thì `suggest` vẫn ở `AUTO`.
- Đo thật trên 3 tập mốc:
  - số tập Stale **sau khi dịch xong cả mùa** (phát sinh từ duyệt giữa chừng);
  - số lỗi xưng hô so với lúc chưa mồi.
- Không dùng "0 tập Stale sau khi chốt Glossary v1": tiêu chí này luôn đúng vì lúc đó chưa dịch tập nào.

## 4. Ý tưởng chưa chốt

| # | Ý tưởng | Ghi chú |
|---|---|---|
| I1 | `suggest` đọc facts đã sửa chính tả theo TMDB (chỉ tên, không giới tính, không tạo thẻ). Tạm gọi P21b. | Sửa lỗi có từ trước (F14). Cần quy tắc ánh xạ khoá danh tính cũ (F16). TMDB nên được gọi từ phía job (`SuggestJob` nhận hàm tra cast như `TranslationAttempt`), để `services` không phụ thuộc adapter. Ca test phải là ca mà `subcore.memory.spelling` thật sự gộp được (luật hẹp của FR-5.10a). |
| I2 | Job `extract` gọi `after_facts` (payload có `languages`, hoặc dùng các ngôn ngữ đích đang bật). | Để nút Extract ở tab Context cũng nối sang suggest. Prepare không cần cái này (3a). |
| I3 | Hash luật chỉ băm các thẻ nhân vật có mặt trong tập (`cards_present`, giống `style_hash`). | Cần ADR riêng: đổi công thức sẽ làm mọi bản cũ thành Stale một lần (ADR-14), phải đọc SRT khi kiểm Stale, và mục `characters` của glossary vẫn được băm (F6). |
| I4 | Trường `references` trong kết quả `extract`: `{term, from_work, kind: external/in_universe, well_known}`. | Model quyết định "có cần tìm lore không" ngay trong lần gọi đã trả tiền, tốn thêm vài chục token output mỗi tập. Luật sau đó: xuất hiện 1 tập → để model dịch tự xử lý; lặp lại và `well_known` → đề xuất glossary, không search; lặp lại và không `well_known` → `research`, có ngân sách. Tăng `EXTRACT_PROMPT_VERSION`, facts cũ vẫn dùng được nhờ `FACTS_VERSIONS`. Cần FR mới. |
| I5 | Hạng chất lượng theo series: phim xem thật thì đầy đủ (memory, suggest, research); phim chạy nền thì chỉ glossary và model nhẹ. | Mở rộng công tắc memory theo series đang có. Chi phí tỉ lệ với số phim quan tâm, không với cả thư viện. |
| I6 | Giữ phần đầu prompt ổn định để implicit caching của Gemini giảm giá: system prompt, glossary, Story so far đặt trước, các cue thay đổi đặt cuối. | Chưa kiểm thứ tự prompt hiện tại. |
| I7 | Fan wiki làm nguồn lore. | Chỉ đáng làm nếu lọc theo mốc tập (chỉ nội dung tính đến tập đang dịch) và đi qua Triage. Hiện trái Non-goal SPEC §1 (dòng "Không research ở tập đầu…"). Cần ADR và sửa SPEC trước. |

## 5. Ý tưởng đã loại

| Ý tưởng | Lý do |
|---|---|
| Nâng `suggest` lên `INTERACTIVE + 1` cho mọi trường hợp | Chạy sau mỗi tập, 3×N call; mất cơ chế gộp cuối đợt (F3, F12). |
| Nâng `suggest` khi `glossary_empty` | `glossary_empty` không tắt khi đề xuất mới chỉ ở `pending`, nên vẫn 3×N. |
| "One-shot Seed Boost" (job `extract` ở 202, điều kiện "chưa có `suggest` nào DONE") | Đúng về chẩn đoán nhưng phức tạp và mong manh (job huỷ, lỗi, lịch sử job bị dọn). Thay bằng thứ tự job ở 3a. |
| Tự bật Story memory | Bắt đầu giữa series thì kéo theo việc trích toàn bộ các mùa trước (F7). Thành lựa chọn chủ động có hiện số call. |
| Điền sẵn giới tính và gợi ý Style preset từ TMDB | `gender` là của diễn viên (F17), sai với phim hoạt hình/anime. Gợi ý preset từ `genres` ít giá trị. Gần Non-goal SPEC §1. |
| "Dịch thử 2 tập rồi giữ" cho request tay | FR-15.4 cố ý không giữ request của admin; admin chính là người giữ. Dùng lại khoá Bootstrap trộn hai ngữ nghĩa. |
| Ba lựa chọn ngang hàng trong `EstimateSheet` | Hộp giá dùng chung cho mọi nút tốn call; khổ dọc 820 px. Thay bằng một dòng cảnh báo và một nút phụ. |
| "Series/universe lore db" dùng chung giữa phim | Non-goal: không liên kết franchise, không glossary dùng chung giữa các series. |
| P21a Prepare, `suggest` seed, thứ tự job 3a (2026-12-13) | Memory luôn bật đã cho facts của chính tập đang dịch; bước mồi chỉ đổi thứ tự chi tiêu, thêm nút và thêm luồng UI (mục 10.1). |
| Cổng Yes/No theo từng tài nguyên ("Has glossary?", "Has relation?", "Lore needed?") (2026-12-13) | Glossary lớn dần theo tập, không có/không có một lần; resolver mức series lộ nội dung tập sau (invariant story order); resolver ghi thẳng vào DB bỏ qua Triage. |
| Hợp đồng file `<video>.speakers.json` cạnh media (2026-12-13) | Người dùng muốn speaker là luồng riêng trong app, có kiểm năng lực và tắt trên UI (mục 10.4). Node-RED vẫn chạy WhisperX như phòng thử. |
| Sinh lại toàn bộ glossary từ facts mỗi version (2026-12-13) | Mất phần admin đã sửa/duyệt; phạm invariant "chỉ Accept mới vào glossary" (mục 10.5). |

## 6. Sơ đồ hệ thống: nhận xét bản tóm tắt của người dùng

Bản sơ đồ (Orchestrator, Context engine, Context Agent, Glossary engine TMDB, Fan Wiki engine, Series/universe lore db)
đúng ở phần khung: tách việc ghép context khỏi việc gọi LLM, và có một kho kiến thức dùng lại. So với hệ thống đang chạy,
nó thiếu:

1. **Nguồn chính là phụ đề nguồn**, qua `extract` facts từng tập. TMDB chỉ để sửa chính tả tên và thu hẹp cast; research
   chỉ tra term ≥ 2 tập.
2. **Chiều thời gian**: context theo story order, tập N chỉ thấy các tập trước; glossary có `from`/`until`. Lore được bồi
   đắp liên tục theo tập, không dựng một lần ở nhánh "New series?".
3. **Người duyệt (Triage) và queue**: đề xuất ở `pending` cho tới khi được duyệt; mọi lần gọi model là job qua
   Estimate/Confirm. LLM được dùng ở 7 tác vụ, không chỉ cạnh Orchestrator.

Hai hộp cùng tên "Context engine" làm hai việc khác nhau, nên đặt tên khác nhau. Thiếu vòng phản hồi: sửa glossary dẫn
tới Stale, và sửa tay cue sinh đề xuất term.

Lý do người dùng vẽ "Should search for lore?" thành một agent: **luật cố định không biết được khi nào cần lore**. Ví dụ
*The Big Bang Theory* dùng rất nhiều lore Star Wars. Hướng trả lời đang cân nhắc là I4: để model đánh dấu ngay trong lần
`extract`, còn luật cố định quyết định chi tiền hay không. Phân biệt cần giữ: glossary để **nhất quán** (tham chiếu lặp
lại nhiều tập); tham chiếu chỉ xuất hiện một lần là việc của lần gọi `translate`. Câu hỏi thực tế là "model có biết
cách dịch chuẩn tiếng Việt của tên này không", không phải "có cần tìm lore không".

Sơ đồ sát với hệ thống đang chạy:

```mermaid
flowchart TD
  SRC[Phụ đề nguồn tập N] --> X[extract facts<br/>job, cache sha256]
  X --> F[(facts theo story order)]
  F -->|sau mỗi lần trích| S[suggest job] --> T{{Triage: admin duyệt}}
  F -->|term ≥ 2 tập| R[research job, web] --> T
  T -->|accept| G[(glossary from/until<br/>+ thẻ nhân vật)]
  TMDB[TMDB cast, 0 call] -.chính tả tên, thu hẹp cast.-> C
  F -->|chỉ các tập trước N| C[Ghép context tập N:<br/>glossary.for_episode + luật đang hiệu lực<br/>+ thẻ có mặt + Story so far]
  G --> C
  C --> Q[[Queue + Estimate/Confirm]] --> L[LLM translate] --> V[Kiểm tra, lưu version<br/>không ghi đè]
  G -.đổi glossary.-> ST[Đánh dấu Stale]
```

## 7. Hướng quy trình mới: phòng thử prompt trước, code sau (người dùng đề xuất, Chưa chốt)

**Nhận định của người dùng:** bắt đầu code ngay là một sai lầm. Nên dựng luồng ở dạng nhìn thấy được (ví dụ Node-RED),
xuất prompt ra file, và viết các agent để chạy thử trong Claude Code và Antigravity. Như vậy tránh đốt tiền API trong
lúc nghiên cứu. Khi chất lượng đã ổn định mới tính tới việc code.

**Những gì đã có sẵn để dùng lại** (không phải dựng từ đầu):

- `subcore` CLI không biết DB, queue hay HTTP: `render-prompt` (in ra request, không gọi model), `bundle`, `translate`,
  `validate`, `compare`, và `--provider fake`.
- Golden set lấy từ các cue đã sửa tay, cùng quy trình đo trong `docs/QUALITY.md`.
- Bundle xuất từ một job đã chạy (Activity → Export job spec).

**Lưu ý khi làm (Claude nêu, cần cân nhắc):**

1. **Chất lượng không chuyển được giữa các model.** Prompt chạy tốt trên một model mạnh (Claude trong Claude Code) có thể
   hỏng trên `flash-lite` dùng khi vận hành. Lần kiểm cuối của một prompt phải chạy trên đúng model đích, với lô nhỏ.
2. **Điều khoản dùng gói thuê bao.** Dùng phiên Claude Code hoặc Antigravity làm máy dịch hàng loạt cần kiểm điều khoản
   sử dụng và giới hạn dùng hợp lý của từng gói.
3. **Định dạng trao đổi phải là thứ `subcore` đọc được** (bundle, prompt version), để kết quả của phòng thử quay về code
   mà không phải chép lại bằng tay.
4. **Node-RED hay chỉ file và CLI.** Node-RED cho thấy luồng nhưng thêm một runtime và một nơi nữa giữ logic. Phương án
   nhẹ hơn: prompt là file markdown trong repo, chạy bằng `subcore` CLI, agent đọc và so kết quả.
5. **Code hiện tại trong lúc làm phòng thử**: đóng băng tính năng (chỉ sửa lỗi), hay vẫn làm P21a song song.

## 8. Câu hỏi mở

| # | Câu hỏi |
|---|---|
| O1 | ~~15$ đã đi vào tác vụ nào?~~ Người dùng (2026-12-13): do thử đi thử lại nhiều lần và lẫn với project khác; sẽ tách project để chi phí minh bạch (mục 10.3). Ước tính chi phí ở mục 10.2. |
| O2 | Model dịch (`flash-lite`) có tự xử lý tốt tham chiếu ngoài (Star Wars trong BBT) không? Đo bằng `subcore compare` trên 2–3 tập, có và không có ghi chú lore. Nếu tốt thì bỏ nhánh search lore cho loại phim này. |
| O3 | Phòng thử prompt dùng công cụ gì (Node-RED hay file + CLI + agent), và điều khoản gói thuê bao có cho phép không (mục 7). |
| O4 | ~~Có làm P21a trước khi phòng thử cho kết quả không?~~ Không còn: P21a đã loại (mục 10.1). |
| O5 | ~~Thứ tự job ở 3a~~ Không còn: P21a đã loại. |
| O6 | Queue chỉ chạy một job mỗi lúc: cần test khẳng định trước khi dựa vào F12. |
| O7 | Thứ tự prompt hiện tại có thuận cho implicit caching không (I6). |
| O8 | Nếu sau này làm Fan wiki (I7): lọc theo mốc tập thế nào, và có sửa Non-goal không. |
| O9 | Bắt đầu giữa series với memory luôn bật: thời gian chờ trích các tập trước thực tế bao lâu? Chỉ làm `memory_lookback` nếu đo thấy quá chậm (mục 10.1). |
| O10 | ~~Thí nghiệm oracle cho speaker~~ Đã trả lời 2026-12-17 (mục 11): nhãn người nói đúng sửa 10/12 dòng sai xưng hô của S01E01; làm tính năng, chuyển sang SPEC FR-22, quyết định #35, D-11, PLAN P21. |

## 9. Bước tiếp theo

Hướng đã thống nhất ở mục 10. Thứ tự đề xuất: (1) đưa mục 10.1 (memory luôn bật, đảo D-08) vào SPEC/PLAN và
`DECISIONS.md` qua `design-docs`; (2) ADR cho I3 (hash thẻ theo tập) vì glossary theo version phụ thuộc nó; (3) FR
glossary theo version (10.5); (4) thí nghiệm oracle O10, rồi ADR và sửa Non-goal cho speaker (10.4); (5) thứ tự prompt
cho implicit caching (10.6) sau khi có số liệu chi phí theo task.

## 10. Hướng đã thống nhất sau review sơ đồ target (2026-12-13)

> Nguồn: phiên review sơ đồ target của người dùng (Prompt composer; Trigger với các nhánh Has glossary / Has character
> relation / Lore needed; Sub → WhisperX → ArcFace + HITL → speaker). Nhãn **Đồng thuận**: người dùng đã nêu hướng, chưa
> thành FR/ADR.

**Nhận xét chung về sơ đồ.** Prompt composer và các nguồn context đã có gần hết (`gather.py` + `compose_request`,
`planner`, `glossaries`, `address_rules` có `from`/`until`, `facts`, `style_profiles`). Cổng Yes/No theo từng tài nguyên
bị loại (mục 5). Ý mới có giá trị thật là speaker, vì SRT không có người nói và P19 chỉ giảm nhiễu prompt.

### 10.1 Story memory luôn bật; không có bước mồi (Đồng thuận)

- Nghịch lý "prompt cần facts, facts có sau khi dịch" không đúng ở mức facts: facts trích từ phụ đề **nguồn**, và khi
  memory bật thì tập đang dịch có facts của chính nó (mục "This episode"), kể cả tập 1.
- Phần còn tới muộn là quyết định tiếng Việt của glossary (qua `suggest` sau đợt dịch rồi Triage). Chấp nhận: đổi lại flow
  và UI đơn giản, không có nút Prepare.
- Hệ quả cần làm: đảo D-08 (memory mặc định bật); bỏ P21a.
- **Bắt đầu giữa series** (phụ đề nguồn có thể lỗi giữa series, nên dịch không luôn bắt đầu từ tập 1): theo F7 phải trích
  mọi tập trước N. Ví dụ Malcolm, bắt đầu S05E10: khoảng 97 lần `extract`, khoảng 0,16 USD theo giá tạm ở 10.2, trả một
  lần cho cả series (cache). Vấn đề là **thời gian chờ** trước tập đầu, không phải tiền. Mặc định chấp nhận cả chuỗi
  (Estimate đã đếm `extract_calls`). Nếu đo thấy chậm (O9): setting `memory_lookback` (ví dụ 6 tập), các tập cũ hơn tóm
  bằng overview từng tập của TMDB (0 call, chỉ tập trước N), trích bù ở ưu tiên thấp.

### 10.2 Ước tính chi phí (Đã kiểm một phần)

Số thật: 121 lần `extract` của Malcolm trong `local-state/p19/malcolm-export.json`. Số ước tính: S01E03 (516 cue, khoảng
2.800 từ tiếng Anh) theo công thức của `planner` (3,2 ký tự/token, output tiếng Việt 1,3 lần, 12 token vỏ JSON mỗi cue).

| Lần gọi, `flash-lite` | Input | Output | Nguồn |
|---|---|---|---|
| Dịch 1 tập | ~19,5K | ~12K | ước tính |
| `extract` 1 tập | ~12K (trung vị 12.105) | ~1K (trung vị 969) | 77 lần gọi thật |
| `extract` 1 tập, `gemini-3.8-flash` | ~11,8K | trung vị 2.518, tối đa 9.107 | 44 lần gọi thật; phần chênh nhiều khả năng là token thinking |

- Quy đổi với giá output gấp 4 lần input: dịch khoảng 68K đơn vị/tập, `extract` khoảng 16K (khoảng 1/4).
- Mùa 22 tập: chỉ dịch 1.500K; dịch với memory 1.920K (+28%); dịch rồi dịch lại cả mùa khi có glossary 3.000K+ (+100%).
  "Dịch trước cho rẻ" không rẻ hơn.
- Theo giá **giả định** 0,10/0,40 USD mỗi 1M token: khoảng 0,007 USD/tập dịch, khoảng 0,0016 USD/tập `extract`. Kiểm lại
  bằng giá thật.
- Giữ `memory_model` là `flash-lite`: trích bằng model mạnh tốn output khoảng 2,6 lần.

### 10.3 Chi phí minh bạch (Đồng thuận)

- Người dùng tách project/key riêng cho app này.
- Đặt `llm_cost_in_per_mtok` và `llm_cost_out_per_mtok` trong Settings để `llm_calls.cost_est` và Insights có số (hiện
  là 0).

### 10.4 Speaker là luồng riêng trong app, chạy khi máy đủ năng lực (đã chuyển sang SPEC FR-22 và ADR-19 ngày 2026-12-17; chỗ nào khác với mục 11 thì mục 11 và SPEC đúng)

- **Không** dùng hợp đồng file cạnh media. Node-RED vẫn chạy WhisperX, nhưng chỉ là phòng thử.
- Port mới (tạm gọi `SpeakerEngine`) báo trạng thái: `ready`, `disabled` (tắt trong Settings), `no_engine`, `no_gpu`,
  `model_missing`. Khác `ready` thì nút **Detect speakers** bị tắt trên UI, kèm lý do. Model do người dùng tự tải vào thư
  mục mount (ví dụ `/models`); app không tự tải (pyannote cần token Hugging Face và chấp nhận giấy phép).
- Nơi chạy, đề xuất: container phụ tuỳ chọn `speaker-engine` (CUDA, whisperx, pyannote), worker gọi qua HTTP (ADR-4 đã ghi
  trường hợp tách container cho model local). Phương án phụ là extra trong image (`--extra speaker`, tag `:gpu`): image
  nặng thêm vài GB và hai bản build.
- Job kind mới `speakers` trong cùng queue. Không tốn model call, nên hộp xác nhận hiện thời gian GPU ước tính. Khi engine
  `ready`, job dịch xếp `speakers` làm việc trước, có hạn chờ; quá hạn thì dịch không có nhãn. Kind mới phải vào danh
  sách của mọi nơi đọc kind (`job_name`, `latest_for`, `layer_report`, ...).
- Lưu `speaker_tracks`, bất biến, khoá theo (unit, sha256 nguồn, nhận dạng file media, phiên bản pipeline); cần luật
  `Cleanup`. Nhãn vào bundle (bundle v4) và vào hash **chỉ khi có**; track xuất hiện muộn không làm Stale bản cũ.
- Giai đoạn: S1 nhãn ẩn danh `S1`, `S2`... trong một tập, không người duyệt. S2 gán nhân vật (ArcFace và người duyệt)
  qua Triage như một loại đề xuất mới, chỉ làm sau O10.
- Rủi ro đã biết: căn cue với segment (phụ đề Bazarr có thể lệch timing hoặc khác bản cắt); mặt trên màn hình không phải
  người đang nói (cần active speaker detection); ArcFace không dùng được với hoạt hình; vẫn phải suy ra người nghe.
- Trước khi code: sửa Non-goal SPEC §1 (dòng speaker/diarization, dòng "Không transcribe từ audio" nếu dùng WhisperX để
  tạo SRT) và viết ADR mới.

### 10.5 Glossary theo version, không cộng dồn (Đồng thuận về mục tiêu, cách làm là đề xuất của Claude)

- Lý do của người dùng: facts được trích liên tục thì glossary lớn mãi. Lưu ý: `extract` không ghi glossary, chỉ Accept
  mới ghi; nhưng với `auto_accept` hoặc duyệt liên tục thì vẫn phình. Hệ quả thật: prompt dài và nhiễu (term được lọc theo
  dòng thoại, address rule và thẻ thì không), và F6.
- Đề xuất: cho mục không xuất hiện trong K tập gần nhất hết hạn bằng `until` (không xoá). Tập sau không thấy nó; bộ luật
  của tập cũ không đổi nên không Stale. UI hiện theo mùa: "Glossary S02 (v3)", kèm mục hết hạn và mục mới.
- Đi kèm bắt buộc: I3 (hash chỉ băm thẻ có mặt trong tập), nếu không thì thêm thẻ ở mùa sau vẫn làm Stale mùa trước. Cần
  ADR vì đổi công thức làm mọi bản cũ Stale một lần (ADR-14).
- Lịch sử để hoàn tác đã có (`glossary_history`, `version`).

### 10.6 TMDB và prompt

- **TMDB lấy một lần ở đầu series** (Đồng thuận): cast đã được cache JSON; làm mới khi catalog thấy mùa mới (0 model call).
  Cast đi vào prompt qua đường cast (chính tả tên, phạm vi xưng hô), **không** ghi vào glossary.
- **Thứ tự prompt cho implicit caching** (Đã kiểm, trả lời O7): `render_system` (`subcore/translate/prompt.py:192-195`) lọc
  term của glossary theo dòng của từng request ngay trong system prompt, nên prefix chung đổi từ mục thứ 3; Style và
  Character voices phía sau mất cache. Hướng sửa: sắp theo độ ổn định (cả series, rồi cả tập, rồi từng request), đưa phần
  term đã lọc xuống user message. Đo trước khi đổi.

## 11. Phòng thử người nói và spike O10 (2026-12-17, đã chuyển sang SPEC FR-22, ADR-19, D-11)

Dữ liệu: Malcolm in the Middle S01E01, SRT chuẩn của bản phát hành (531 cue), người dùng gán người nói cho 530 cue (`local-state/speaker-test/lab/truth-S01E01.csv`; "A/B" là không rõ, "A, B" là nhiều người theo thứ tự câu). Script và kết quả ở `local-state/speaker-test/lab/` (git-ignored). Chấm bằng `score_csv.py`: luồng đúng nếu đưa ra một trong các tên của cue.

| Luồng | Đúng | Phủ | Ghi chú |
|---|---|---|---|
| Cụm giọng pyannote, admin đặt tên cụm (ánh xạ đo trên nửa cue giữ lại) | 72–74% | 100% | trần thực tế của việc đặt tên bằng tay |
| **AV**: pyannote + mặt đang nói (MediaPipe, ArcFace ONNX) + ảnh TMDB, không LLM | **67%** | 95% | CPU |
| B: pyannote + Qwen3.5-4B đọc kịch bản (+ mặt cho cụm chưa tên) | 66% | 97% | GPU; trước khi có khách mời TMDB: 55% |
| D: chỉ chữ, Qwen3.5-4B | 43% | 83% | |
| F: chỉ mặt đang nói | 37% | 46% | đúng 81% khi có tên |
| C / T: VLM Qwen3.5-4B, 1 khung hình mỗi cụm / mỗi lượt nói | 18% / 24% | | dao động 22–43% giữa các lần chạy |
| C2: SmolVLM2-2.2B | 20% | | trả "Lois" cho mọi cụm |

- **Thời gian (tập 22 phút):** WhisperX small + diarization 129 s GPU; chỉ pyannote 62.5 s GPU, 405 s CPU (laptop 16 luồng); chỉ lô thoại (86% thời lượng) 53.7 s GPU, 385 s CPU; bước mặt 151 s CPU. Bỏ đoạn không thoại chỉ tiết kiệm khoảng 14%; phần lớn tiết kiệm đến từ việc không phiên âm.
- **Timing:** dời cue SRT −0.4 s đến +1.2 s, độ thuần cụm chỉ đổi 76–79%; không cần ffsubsync cho bản phát hành này.
- **O10:** judge `gemini-3.8-flash` (thấy người nói thật, 3 bản xáo thứ tự) chấm xưng hô 310 dòng: bản dịch trên homeserver 96%, `subcore` CLI không nhãn 80%, CLI có nhãn đúng 89%. Bản homeserver sai 12 dòng; bản có nhãn đúng ở 10 dòng đó. Người dùng quyết làm vì một dòng sai mỗi tập đã đủ gây khó chịu.
- **Giới hạn:** một tập, một series; judge chưa có người kiểm; mỗi bản dịch chạy một lần; bản homeserver và bản CLI khác ngữ cảnh. Thời gian trên VM homeserver chưa đo.
- Đã thử và gặp: key Gemini hết tiền trả trước giữa chừng (đã nạp lại); auto mode không cho chạy `llama-server` tải về; Qwen3.5 trong transformers 5 cần `USE_HUB_KERNELS=NO` trên Windows (không có triton).

## 12. Lần chạy thật đầu tiên trên homeserver và ca hỏng đã biết (2026-12-20)

Chạy engine thật (pyannote 3.1 + MediaPipe + ArcFace, `speaker-engine:sha-d14a934`, 3 nhân CPU) trên Malcolm in the Middle (tập đầu tiên: S02E01, job `870a316b…`), người dùng xem kết quả ở tab Speakers và bản dịch. Nhận xét của người dùng: **tốt cho trường hợp bình thường**, đủ để dùng.

**Ca hỏng (ghi lại, chưa sửa, chưa có cách xử lý):** engine không phân biệt giọng nam và giọng nữ. Khi Lois nói chuyện qua điện thoại với một người đàn ông, người ở đầu dây bị dịch như một phụ nữ: mô hình dịch tự suy ra từ ngữ cảnh. Giả thuyết của người dùng (chưa kiểm): dữ liệu huấn luyện coi "người nói qua điện thoại" là nữ. Không biết nhãn giọng của người đàn ông ấy trong track đúng hay lẫn với giọng khác; chưa mở tab Speakers để xem riêng ca này.

- **Vì sao chưa làm gì:** pyannote chỉ tách giọng, không biết giới tính. Thêm giới tính nghĩa là thêm một bộ phân loại giới tính (giọng) hoặc lấy từ TMDB cho nhân vật đã đặt tên, và cả hai đều chỉ đúng một phần: người ở đầu dây thường là khách mời không có mặt hay không tên.
- **Ý kiến người dùng:** gắn thêm ghi chú "giới tính chưa biết" cho nhân vật *unknown* sẽ ổn nếu đủ chính xác; nếu không chính xác thì để mô hình tự suy ra từ ngữ cảnh còn tốt hơn một nhãn sai. Đây là ca ngoại lệ, chưa nghĩ ra cách xử lý, nên giữ nguyên hiện trạng.
- **Nếu sau này làm:** đo trước độ chính xác của bộ phân loại trên bản gán tay S01E01 (`truth-S01E01.csv`); chỉ đưa nhãn vào prompt khi sai ít hơn việc mô hình tự đoán; luôn có chế độ "không rõ" thay vì ép nam/nữ; người dùng sửa được trong tab Speakers như tên (cùng bảng `speaker_names`, hoặc một cột giới tính).
- **Cách cố định ngay hôm nay:** đặt tên cho giọng ấy trong tab Speakers (ví dụ tên và vai của người đàn ông) rồi dịch lại; tên giúp mô hình đoán đúng giới tính.
- **Chưa đo:** thời gian thật của engine trên VM (3 nhân), judge xưng hô O10 với nhãn engine thật, độ đúng của tên đoán bằng khuôn mặt trên nhiều tập, một series khác ngoài Malcolm.
