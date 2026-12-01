# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Duong Minh Chien · **MSSV:** 2A202603921

**Model lập chỉ mục.** Wiki dùng Claude Haiku và Sonnet. Graph dùng 86 phản hồi Sonnet đã lưu và 48 lời gọi Groq GPT-OSS 20B cho 24 trang còn lại, gồm 22 lượt sửa phản hồi JSON.

## 0. Đọc repo (mục 0.1)

1. Sáu hệ thống chạy cùng 25 câu, cùng DeepSeek V4 Flash để trả lời và chấm. Judge chấm theo cùng đáp án tham chiếu. Mỗi worker ghi token theo tier vào bộ đếm riêng rồi `llm.imap` gộp vào bộ đếm của thread gọi. Chi phí trả lời loại trừ judge.
2. Mỗi trang có slug, URL, tiêu đề, section, Markdown và metadata liên kết. `prev/next` ghi thứ tự tài liệu. Graph dùng `next` cho cạnh NEXT, `links` cho LINKS_TO và `symbols` cho MENTIONS. Agent dùng `links` và `next` khi theo liên kết.
3. Corpus có 13 câu single-hop, 4 multi-hop, 3 cross-component, 2 aggregation, 1 conflict và 2 unanswerable. Giả thuyết kiểm tra là Flat dễ bỏ sót bằng chứng rải nhiều trang, nhất là conflict. Kết quả chỉ ủng hộ điều này ở q11 trong phép đo này.

## 1. Khám phá corpus

| Section | Số trang |
|---|---|
| about | 5 |
| basics | 8 |
| best-practices | 7 |
| examples | 13 |
| features | 12 |
| graph-nexus | 3 |
| installing | 10 |
| integrations | 6 |
| site | 1 |
| timeline-js | 24 |
| timeline-react | 21 |

Corpus có 110 trang. Trang dài nhất là graph-nexus-timeline-js-api (41,246 ký tự) và trang ngắn nhất là examples-teammessages (105 ký tự). Đếm được 16 trang gần trùng giữa các section (Jaccard ≥ 0,5 trên shingles 5 từ). Các symbol xuất hiện nhiều nhất gồm Chart.load (12 trang), Chart.layout (10 trang), Chart.foreground (8 trang), Graph.neighbours (6 trang), Chart.expand (6 trang).

Các trang Timeline JS và React gần trùng nên có thể chiếm nhiều vị trí top-k cho cùng một ý. Với câu hỏi như q11, hệ thống còn phải tìm đủ các trang đưa ra tuyên bố trái nhau. Các symbol phổ biến như Chart.load hữu ích khi truy vấn chính xác API, nhưng cần thêm tiêu đề và ngữ cảnh để phân biệt giữa nhiều trang.

## 2. Chunking, BM25, flat RAG

| Câu hỏi | Gold page (bỏ tiền tố graph-nexus-) | Fixed top-6 | Heading top-6 |
|---|---|---|---|
| q01 | integrations-webgl | 1/1 | 1/1 |
| q05 | features-self-links | 1/1 | 1/1 |
| q10 | features-3d-view, basics-map-mode | 1/2 | 1/2 |
| q11 | features-pdf-export, about-security, integrations-third-party-libraries | 2/3 | 3/3 |
| q14 | timeline-react-migration, timeline-js-migration | 2/2 | 2/2 |
| q23 | about-performance, basics-combos, basics-layout-basics | 3/3 | 3/3 |

Recall trung bình trên 23 câu có gold page là 92,0% với fixed và 93,5% với heading.

Breadcrumb đưa tên trang và tên mục vào từng đoạn, giúp BM25 nhận ra chủ đề ngay khi phần thân dùng đại từ hoặc từ chung. Tách `camelCase` và tên có dấu chấm giúp câu hỏi chứa các từ như “WebGL support” khớp với `GraphNexus.webGLSupport`.

## 3. Agentic loop

| Câu | Số bước | Chuỗi hành động | Dừng vì |
|---|---|---|---|
| q01 | 1 | answer | Judge xác nhận đủ ngữ cảnh |
| q25 | 2 | search → answer | Judge chọn trả lời ở bước hai |
| q24 | 2 | search → search | Kết thúc sau hai bước kiểm tra ngữ cảnh |
| Câu điều hướng (ngoài tập 25 câu) | 4 | search → open_page → follow_links → answer | Xác định đúng trang Next là Architecture |

Ở ca điều hướng riêng, agent tự chọn `follow_links` trên trang Timeline React Migration. Nhãn Next trong metadata xác nhận trang Architecture. Ca riêng dùng ngân sách 1.600 token cho model và không tính điểm benchmark. Trong 25 câu benchmark, agentic dùng trung bình 2,1 lời gọi và 2.043 token/câu, tăng 1,1 lời gọi và khoảng 758 token so với flat. Các số này loại trừ judge chấm điểm.

## 4. Compiled wiki

- `CONFLICT: PDF export requires no dependency [graph-nexus-features-pdf-export] vs using PDF chart export requires importing PDFKit and optionally SVG-to-PDFKit as plugins [graph-nexus-about-security]`
- Các nguồn dùng để đối chiếu PDF gồm [PDF Export](data/raw/graph-nexus-features-pdf-export.md), [Security](data/raw/graph-nexus-about-security.md) và [Third-party libraries](data/raw/graph-nexus-integrations-third-party-libraries.md).
- Wiki biên dịch 22 chủ đề từ 110 trang và ghi 56 dòng `CONFLICT:`. Lần chạy lập chỉ mục ghi 132 lời gọi, 237.209 token vào và 84.819 token ra (ước lượng của CLI), tương ứng 0,6777 USD theo đơn giá cấu hình.

## 5. Knowledge graph

**Baseline không dùng LLM**

| Loại node / quan hệ | Số lượng | Lớp |
|---|---:|---|
| Object | 11 | deterministic |
| Page | 110 | deterministic |
| Section | 11 | deterministic |
| Symbol | 266 | deterministic |
| RELATED | 156 | derived |
| IN_SECTION | 110 | deterministic |
| LINKS_TO | 347 | deterministic |
| MEMBER_OF | 256 | deterministic |
| MENTIONS | 434 | deterministic |
| NEXT | 95 | deterministic |

Graph đầy đủ có 1.190 node và 4.039 cạnh. Các lớp deterministic, LLM và derived lần lượt có 1.242, 924 và 1.873 cạnh.

- Bộ lọc kiểm 938 triple ứng viên. Loại do quan hệ ngoài ontology 0/938 (0.0%) và do evidence 2/938 (0.2%). Graph lưu 924 triple sau lọc và gộp.
- Ba triple giúp truy nguyên q11 gồm `PDF chart export → REQUIRES → PDFKit` từ Security, `PDF export → REQUIRES → PDFKit` từ Third-party Libraries và `PDF export → CONFIGURED_BY → chart.export` từ PDF Export.
- Triple `PDF chart export → REQUIRES → SVG-to-PDFKit` lọt qua bộ lọc. Câu trích xuất hiện nguyên văn và quan hệ REQUIRES nằm trong ontology, nhưng từ “optionally” cho biết thư viện này là tùy chọn. Bộ lọc kiểm tra nguồn trích và tên quan hệ nên không phát hiện suy diễn sai về tính bắt buộc.

## 6. GraphRAG

Baseline không dùng LLM trên q11 có 22 node và 35 cạnh với hub cut-off. Khi bỏ cut-off, subgraph có 122 node và 181 cạnh.

Trên graph đầy đủ, q11 có 295 node và 597 cạnh với hub cut-off. Khi bỏ cut-off, subgraph có 467 node và 1175 cạnh.

- Với q11, flat top-6 và ngữ cảnh GraphRAG đều có đủ ba trang gold gồm PDF Export, Security và Third-party Libraries. GraphRAG còn đưa Chart Export, Upgrading và các trang cài đặt vào ngữ cảnh. Cả flat và graph đều được 0,5, trong khi wiki được 1,0 nhờ nêu rõ hai nguồn mâu thuẫn.
- Bỏ hub cut-off làm tăng 172 node và 578 cạnh. Hai cấu hình cùng đạt 0,5 ở q11 với cùng model và ngân sách judge. Với câu này, mở rộng thêm không cải thiện điểm.

## 7. Benchmark

Cả sáu hệ thống dùng DeepSeek V4 Flash 0731. Bảng dưới đây lấy từ lượt OpenRouter đủ 150 kết quả.

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| closed_book | 30% | 0% | 5.79 | 1.0 | 75 / 429 | 0.0001 | 0 |
| flat | 96% | 93% | 2.32 | 1.0 | 1073 / 212 | 0.0001 | 0 |
| agentic | 96% | 92% | 4.23 | 2.1 | 1691 / 352 | 0.0002 | 0 |
| wiki | 98% | 98% | 2.49 | 1.0 | 2271 / 216 | 0.0002 | 0 |
| graph | 90% | 96% | 2.58 | 1.0 | 2975 / 236 | 0.0002 | 0 |
| hybrid | 96% | 98% | 2.82 | 1.0 | 3217 / 252 | 0.0002 | 0 |

1. Wiki đứng đầu aggregation và conflict (100%). Flat, agentic và hybrid đứng đầu multi-hop (100%). Ở cross-component, bốn hệ thống truy hồi đạt 100% ngoại trừ graph (67%). Cả năm hệ thống truy hồi đều đạt 100% ở single-hop và unanswerable. Q11 minh họa lợi thế của wiki khi cùng lúc trình bày hai tuyên bố trái nhau.
2. Recall đo nguồn xuất hiện trong ngữ cảnh. Q11 cho thấy ba hệ thống có recall 100% vẫn có điểm khác nhau. Bootstrap ghép cặp cho chênh lệch accuracy wiki trừ flat là +2 điểm phần trăm, với khoảng 95% từ −4 đến +8 điểm. Hybrid bằng flat trên nhóm câu khó dùng để tính bonus, còn graph thấp hơn 18,75 điểm.
3. Số câu hòa vốn bằng chi phí index chia cho phần tiết kiệm mỗi câu so với flat, khi phần tiết kiệm dương. Wiki tốn thêm 0,0000556 USD/câu và graph tốn thêm 0,0000932 USD/câu theo đơn giá cấu hình. Với chi phí index lần lượt 0,6777 và 0,6583 USD, cả hai không hòa vốn theo chi phí trong phép đo này.
4. Trợ lý đối chiếu năm câu của hệ thống wiki và học viên xác nhận kết quả đồng ý với judge **4/5**. Q01 gọi đúng hàm WebGL, q10 nêu đúng giới hạn 2D, q11 trình bày mâu thuẫn và q24 từ chối đúng. Ở q14, judge cho 1,0 còn đối chiếu cho 0,5 vì câu trả lời nêu đúng tính tương đương nhưng bỏ qua việc trang React trỏ sang hướng dẫn JavaScript. Cùng một model sinh và chấm có thể khiến judge ưu tiên cách diễn đạt hoặc bỏ sót cùng một ý.

Giới hạn gồm 25 câu, một lượt đo, một câu conflict và judge cùng model với generator. Các phản hồi rỗng hoặc chấm lỗi được thử lại với ngân sách token lớn hơn trên cùng model. Chi phí là ước tính từ token và đơn giá cấu hình. Bảng chi phí mỗi câu loại trừ judge và các lần thử bị loại.

### Bonus: Global summaries

Louvain chia 110 trang thành bảy cộng đồng có 39, 25, 17, 11, 9, 5 và 4 trang. DeepSeek tóm tắt từng cộng đồng trước khi nhận câu hỏi, giữ trích dẫn theo slug. Lập chỉ mục dùng 10 lời gọi, gồm các lượt thử lại khi phản hồi rỗng, với chi phí ước tính 0,0086 USD. Tái lập bằng `python -m kb.global_rag --evaluate`. [Edge et al.](https://arxiv.org/abs/2404.16130)

| Aggregation | Flat | Wiki | Graph | Global summaries |
|---|---:|---:|---:|---:|
| q07 | 0,5 | 1,0 | 0,5 | 0,5 |
| q21 | 1,0 | 1,0 | 1,0 | 0,0 |
| Trung bình | 75% | 100% | 75% | 25% |

Tóm tắt cộng đồng làm mất chi tiết cần để trả lời chính xác các câu hỏi liệt kê API. Hai câu này chưa đủ để đánh giá các truy vấn tổng hợp chủ đề rộng hơn. Với bonus Graph thắng Flat, Flat đạt 7,5/8 trên nhóm quy định. Mức tăng tối đa là 6,25 điểm phần trăm, trong khi rubric yêu cầu 15.

### Phép đo bổ sung cho bonus Graph thắng Flat

Tám câu trong [bộ bổ sung](data/questions_challenge.json) yêu cầu ghép nhiều chi tiết hoặc đối chiếu nguồn. Câu hỏi, đáp án và nguồn được chốt trước lượt đo đầu. Cả bốn hệ thống dùng cùng DeepSeek V4 Flash 0731 để trả lời và chấm. Tái lập bằng `python -m tools.evaluate_challenge --faceted`.

| Hệ thống | Điểm trên 8 câu | Accuracy | Chênh so với Flat |
|---|---:|---:|---:|
| Flat | 5,5/8 | 68,75% | 0 |
| Graph | 6,5/8 | 81,25% | +12,50 điểm phần trăm |
| Hybrid | 6,5/8 | 81,25% | +12,50 điểm phần trăm |
| Graph theo từng vế | 7/8 | 87,50% | +18,75 điểm phần trăm |

Biến thể theo từng vế được triển khai sau lượt đầu nên đây là kết quả thăm dò. Tại challenge02, biến thể graph đạt 1,0 so với 0,0 của Flat khi kết hợp hướng dẫn tải dữ liệu ở chế độ bản đồ với thời điểm gắn handler aggregation. Tại challenge01 và challenge06, nó tăng thêm 0,5 điểm mỗi câu, còn challenge07 giảm 0,5 điểm. Ngưỡng 15 điểm đạt trên bộ bổ sung. Việc dùng bộ này để tính bonus cần coach chấp nhận.

## 8. Khuyến nghị

Với một bộ tài liệu SDK thực tế, tôi sẽ triển khai flat RAG có chia đoạn theo heading trước. Flat đạt 96% và có độ trễ trung bình thấp nhất trong năm hệ thống truy hồi của lần chạy này. Tôi sẽ thử bổ sung wiki cho các chủ đề thường có thông tin mâu thuẫn, sau đó kiểm tra lại trên tập câu hỏi lớn hơn trước khi quyết định duy trì chi phí lập chỉ mục.
