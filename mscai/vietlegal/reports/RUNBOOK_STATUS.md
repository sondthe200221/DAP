# Trạng thái triển khai — 2026-10-16

**Đã có baseline chạy local; chưa hoàn thành toàn bộ runbook 6 tuần.**

## Cập nhật mới nhất 2026-10-28 — đối chiếu ngày tình huống

- UI/API/SSE nhận ngày tùy chọn, phân biệt ngày công bố, mốc chung, sửa đổi/thay thế và mốc riêng; bản hợp nhất không có hiệu lực độc lập. Nguồn thiếu mốc và ngày sau mốc rà soát được ghi rõ, không chứng nhận hiện hành.
- Lịch sử/tệp tải giữ ngày và chứng cứ; lịch sử cũ tương thích. 198 test đạt, production build, trình duyệt và tệp tải thực tế đã kiểm tra; HTTP/SSE và smoke đạt.
- Hồi quy mặc định giữ 40/52, 12/12, 12/16, không phát sinh ca lỗi mới; p95 lần này 2,82–3,57 giây, chưa đạt mục tiêu 2,5 giây mọi bộ hoặc kiểm thử tải. Corpus/chỉ mục không đổi. Xem [báo cáo đối chiếu ngày](PRIORITY3_TEMPORAL_20261028.md).
- Ưu tiên 3 còn mở: đối chiếu cấp điều/khoản, chọn/xếp hạng phiên bản theo ngày, bổ sung hướng dẫn/phụ lục và thẩm định pháp lý. Chức năng hiện tại chỉ đối chiếu metadata có chứng cứ; Qwen/training hoãn.

## Cập nhật mới nhất 2026-10-28 — phân biệt bảo hiểm và phiên bản nguồn

- Sửa định tuyến BHXH/BHTN khi nêu rõ một loại bảo hiểm, giữ rộng câu so sánh và bộ lọc văn bản/chủ đề. Viết tắt BHTN không bị cụm “người lao động” lấn át. Thiếu nhóm nguồn tương ứng thì trả thiếu dữ liệu.
- Giao diện gắn nhãn sửa đổi/thay thế trước đoạn trích và trong danh mục bản gốc; liên kết quan hệ ghi loại, điều và mốc hiệu lực, xuất kèm kết quả. Không chứng nhận hiện hành hoặc tự quyết định luật áp dụng.
- 183 test đạt; build production, kiểm tra trình duyệt, HTTP và smoke/SSE đạt. Bộ chính trở lại 40/52, bổ sung 12/12, fresh cũ 12/16. Chạy hồi quy cuối qua chính proxy ứng dụng, không đổi nhãn. Corpus/chỉ mục giữ 70.012/70.003 bản ghi và 195.211 đoạn CPU. Xem [báo cáo đợt sửa](PRIORITY3_INSURANCE_20261028.md).
- Ưu tiên 3 chưa hoàn tất: nguồn cũ có thể xếp trước nguồn mới; còn đối chiếu sửa đổi/hiệu lực theo ngày, hướng dẫn, phụ lục và lỗi retrieval/phạm vi khác. Qwen/training hoãn.

## Cập nhật mới nhất 2026-10-28 — nghị định hướng dẫn và bản gốc

- Thêm 134 điều/4 nghị định; runtime 70.012 bản ghi / 70.003 eligible. Danh mục giao diện có 36 bản công bố, tìm không dấu/lọc loại và mở PDF/DOCX gốc; phụ lục chưa lập chỉ mục.
- Sổ mới 25 công bố/33 quan hệ. Có chứng cứ sửa khoản 2 Điều 16 Nghị định 165 bởi 356 và mốc thủ tục riêng năm 2026/2027 của Nghị định 318. Chưa chứng nhận hiện hành đầy đủ.
- Chỉ mục v4 có 195.211 đoạn, thêm 326 và giữ tiền tố cũ. 172 test đạt, production build và trình duyệt thật đạt; proxy kiểm tra đủ 134 điều giữ hash, bốn truy vấn lọc và bốn ví dụ tự nhiên; smoke UI/SSE đạt.
- Hồi quy: main 39/52 (trước 40/52), followup 12/12, fresh cũ 12/16; một ca BHXH bị điều BHTN cạnh tranh chưa xử lý. Một số nguồn cũ vẫn xếp trước nguồn mới. Không đổi nhãn hoặc báo hoàn tất chất lượng. Xem [báo cáo mới](PRIORITY3_GUIDANCE_20261028.md), `legal_guidance_20261028/`. Qwen/training hoãn; ưu tiên 3 còn mở.

## Cập nhật 2026-10-28 — ưu tiên 3, tiếp tục văn bản nền

- Thêm 724 điều/9 công bố về tín dụng, dữ liệu, an ninh mạng, nghề nghiệp, việc làm, tài nguyên nước, khoáng sản, giao dịch điện tử và rửa tiền. Runtime 69.878 bản ghi / 69.869 eligible. Giữ đủ các điều có hậu tố chữ, không nhập trùng các luật đã có chỉ vì ghi chú thiếu tên.
- Đối chiếu 24 số hiệu/tên, sửa thiếu hụt giả; khớp 77 mục checklist nền cho 38 lĩnh vực. Không chứng nhận đầy đủ/hiện hành; 66.166 điều chưa đối chiếu hiệu lực ở các đợt này. Sổ mới 21 công bố/25 quan hệ, có bất đồng thuộc tính cổng và cảnh báo sửa đổi sau ngày hợp nhất.
- Sửa định tuyến hải quan tường minh, giữ bộ lọc luật/chủ đề của người dùng. Main 40/52 giữ nguyên, followup 11/12 → 12/12, fresh cũ 12/16 giữ nguyên. p95 các bộ 2,37–2,67 giây; chưa đạt mọi bộ dưới mục tiêu 2,5 giây hoặc kiểm thử tải.
- Chỉ mục v3 có 194.885 đoạn, giữ và xác minh tiền tố cũ 193.375 đoạn, thêm 1.510. 167 kiểm thử đạt; API thực tế kiểm tra đủ 724 điều và các tình huống, smoke UI/proxy/SSE đạt. Xem `PRIORITY3_FOUNDATIONS_20261028.md` và `legal_data_20261028/`. Các mô hình GPU/training vẫn hoãn.

## Cập nhật 2026-10-28 — ưu tiên 3, dữ liệu pháp lý

- Thêm 363 điều từ 11 văn bản Công báo về thuế, đăng ký doanh nghiệp, bảo vệ dữ liệu cá nhân và văn bản sửa đổi/hướng dẫn; đủ 124 điều Nghị định 168 từ hai phần Công báo. Giữ nguyên 39 điều Luật 91 đã có, tránh nhập trùng. Runtime 69.154 bản ghi, 69.145 searchable.
- Sổ 12 công bố/12 quan hệ có ID điều, hash và URL chứng minh; hiển thị mốc chung, nguồn sửa đổi/thay thế và giới hạn trên UI, bản tải/sao chép. Không đồng nhất ngày hợp nhất với hiệu lực; không chứng nhận hiện hành toàn corpus, không loại bỏ nguồn lịch sử.
- Kiểm kê 38 lĩnh vực, 4.464 nhóm số hiệu/ngày khi có/nguồn; checklist và thiếu hụt ở `legal_data/COVERAGE_GAPS.md`. Chưa đủ để chứng nhận nhóm nào hoàn chỉnh/hiện hành. Phụ lục và biểu mẫu còn thiếu.
- Chỉ mục CPU mới 193.375 đoạn; xác minh và dùng lại 192.022 đoạn cũ cùng không gian, thêm 1.353 đoạn. Chỉ mục cũ được giữ. 156 kiểm thử đạt, UI production build đạt.
- Hồi quy ID nguồn cũ: main 41/52 → 40/52; followup 12/12 → 11/12; fresh cũ 12/16 giữ nguyên. Ca thuế lên luật mới; một ca hải quan không dấu còn hồi quy xếp hạng. Giữ nguyên nhãn, không gọi thêm dữ liệu là cải thiện mọi chỉ số. Xem `PRIORITY3_LEGAL_DATA.md` và `legal_data/`.

## Cập nhật 2026-10-27 — ưu tiên 2, hybrid và reranker CPU

- Đã xây chỉ mục độc lập 192.022 đoạn / 68.782 bản ghi eligible bằng Potion multilingual 256 chiều, khóa revision/hash và vị trí nguồn; không dùng lại vector Nemotron 4096-D. Runtime chặn network trong lúc nạp model/chạy bộ fresh đã kiểm tra: đạt.
- Đo BM25, dense CPU, RRF 60/10, BM25+MiniLM và hybrid+MiniLM. Chọn cpu_hybrid RRF10 + MiniLM INT8 (16 ứng viên, 256 token, 4 luồng), còn truy vấn không dấu ưu tiên nhánh BM25 đã chuẩn hóa. BGE INT8 quá chậm, dense/RRF đơn thuần không giữ đủ chất lượng nên không chọn.
- Bộ chính 36/52 → 41/52, MRR 0,569 → 0,679; bổ sung 11/12 → 12/12. Có một hồi quy về chủ trương đầu tư; giữ 35/36 ca dương tính cũ. 22 probe fresh khóa trước chọn: Hit@5 12/16 giữ nguyên, MRR 0,591 → 0,672; còn hai ca nhận diện sai. Chưa là gold chuyên gia hoặc tỷ lệ đúng pháp luật.
- Cấu hình mới đã chạy local, HTTP/proxy/SSE/source-detail/6 tình huống đạt. Đã thêm cài đặt tài sản CPU theo cấu hình và file dự phòng config.bm25.yaml. Chưa kiểm chứng clean-machine/Linux. Báo cáo: PRIORITY2_CPU_RETRIEVAL.md; kết quả máy đọc tại cpu_retrieval/.
- 150 kiểm thử kỹ thuật đạt. Qwen, NLI, huấn luyện/fine-tune vẫn hoãn; chế độ trả lời vẫn extractive.

## Cập nhật 2026-10-27 — sửa nhận diện và tìm kiếm tiếng Việt

- Đã triển khai tokenizer `vietnamese`: giữ BM25 có dấu, thêm postings bỏ dấu gọn cho câu không dấu, mở rộng viết tắt theo ranh giới từ. Không sửa nội dung nguồn hoặc gán vector mới. Trích đoạn giữ nguyên văn và offset.
- Sửa phân loại thuê/thuế; thêm từ vựng đấu thầu/vận tải/thương mại; phân biệt câu ngoài pháp lý có công ty/giám đốc. Không coi cụm thì công ty là thi công. Chặn đồng nhất vật với VAT khi mở rộng viết tắt.
- Bộ 68 câu: Hit@5 điều tham chiếu 29/52 → 36/52; câu tự nhiên 24/38 → 25/38, không dấu/viết tắt 3/12 → 9/12; nhận diện phạm vi 63/68 → 68/68; ngoài pháp lý 3/5 → 5/5. Không mất ca tìm được điều tham chiếu trong baseline.
- Bộ bổ sung 20 tình huống khóa trước sửa, 12 ID nguồn khác bộ 68: Hit@5 6/12 → 11/12; nhận diện phạm vi 15/20 → 20/20; ngoài pháp lý 0/3 → 3/3. Bộ do AI soạn và được dùng phân tích lỗi, không là held-out chuyên gia độc lập.
- 134 kiểm thử Python đạt. Các JSON *_accepted ghi đúng cấu hình/mã được chọn, *_baseline giữ nguyên. Bản thử bỏ dấu toàn bộ làm giảm nhóm câu có dấu nên không dùng. Báo cáo `VIETNAMESE_RETRIEVAL_IMPROVEMENT.md`.
- Vẫn còn 16/52 câu hụt điều tham chiếu và một trường hợp đoạn trích chưa chứa neo được chọn. Dense/hybrid, model sinh, reranker, NLI và huấn luyện vẫn chưa bật.

## Cập nhật 2026-10-27 — đánh giá tìm kiếm trên corpus mở rộng

- Đã thực hiện bước 1 với 68 tình huống, trong đó 52 câu có điều tham chiếu được chọn/đối chiếu nội dung bằng AI trước khi đo. Bộ v2 khóa SHA256; reviewed=false, chưa là gold pháp lý độc lập. Có hồ sơ nguồn nguyên văn và kiểm tra hash corpus/nguồn.
- Raw Hit@5 24/52 (46,2%); toàn pipeline 29/52 (55,8%). Câu tự nhiên 24/38 (63,2%); không dấu/viết tắt 3/12 (25%); án lệ chính thức 2/2. Đây là mức tìm được điều đã chọn, không phải tỷ lệ trả lời đúng pháp luật; nguồn hợp lệ thay thế chưa được gán nhãn đầy đủ.
- Hai câu ngoài pháp lý có công ty/giám đốc nhận nguồn sai phạm vi; ba mã án lệ vắng và bốn bộ lọc trống trả đúng no_evidence. Ghi nhận lỗi nhận diện đấu thầu/vận tải, nhập nhằng thue và xếp hạng nguồn.
- Chưa sửa thuật toán để giữ đường cơ sở trước nâng cấp. Báo cáo `ENTERPRISE_EVALUATION_V2.md`, kết quả JSON và hồ sơ `../eval/ENTERPRISE_SOURCE_REVIEW_V2.md`. 111 kiểm thử Python đạt; ứng dụng đang chạy giữ nguyên phiên bản.

## Cập nhật 2026-10-27 — mở rộng pháp lý doanh nghiệp

- Trước mở rộng: 4 nhóm có nguồn, 22 nhóm có trong dataset nhưng chưa nhập, 12 nhóm thiếu đề mục chuyên ngành. Báo cáo kiểm kê trước/sau nằm cùng thư mục.
- Nhập đủ 67.382 bản ghi có nội dung từ hai dataset, giữ đủ 10.136 ID đang phục vụ, thêm 57.246 ID. Corpus cũ giữ tại `data/processed-before-enterprise-full-20261027` trên máy. ETL streaming vector theo batch, kiểm tra hash và xung đột giữa shard.
- Bổ sung 1.407 điều từ 12 văn bản nền Công báo có số/ngày/URL/file SHA256, kiểm tra manifest khi khởi động. Runtime 68.791 bản ghi, 68.782 searchable; không sinh vector bổ sung.
- Nhận diện 38 nhóm nghiệp vụ và phân biệt thiếu nguồn với ngoài phạm vi. API `/api/v1/legal/coverage` và giao diện công khai độ phủ. Những nguồn nền mới là độ phủ một phần; chưa kết luận bao phủ mọi hướng dẫn/sửa đổi hoặc hiệu lực tại thời điểm tình huống.
- 108 kiểm thử Python đạt; 19 câu kiểm tra các nhóm mở rộng đạt, production build và HTTP/proxy/SSE/6 kịch bản đạt. Khóa nạp corpus ngăn khởi tạo lặp khi nhiều yêu cầu đầu tiên đến đồng thời. Năm câu hồi quy thương mại/lao động/thuế và hai án lệ chính thức đạt trên corpus mới. Các bài đo là kiểm tra kỹ thuật, chưa phải bộ kiểm định pháp lý độc lập.

## Cập nhật 2026-10-27 — ưu tiên sản phẩm

- Sửa lỗi câu “Khai khống thuế bị phạt như thế nào?” bị đánh dấu ngoài phạm vi: nhận diện riêng nhóm thuế, nhập thêm 2.361 điều chủ đề 33 và chỉ tìm trong nhóm nguồn này; mở rộng từ “khai khống” thành hai khái niệm tra cứu “khai sai”/“trốn thuế” mà không kết luận hành vi thuộc loại nào. Candidate giữ đủ 7.775 ID cũ. Runtime mới có 10.138 bản ghi, 10.129 đủ điều kiện tìm kiếm. Corpus trước khi thêm thuế được giữ tại `data/processed-before-tax-20261027`. Báo cáo `reports/corpus_tax_candidate_20261027.json` kiểm tra cả câu người dùng báo lỗi; 62 test đạt. Với corpus thiếu nguồn thuế/lao động, trả `no_evidence` thay cho `out_of_scope`.

### Các thay đổi trước khi bổ sung dữ liệu thuế

- Kiểm tra cài đặt với dataset thực cho thấy ETL hiện tạo 7.775 bản ghi: 7.656 điều (chủ đề 12, 20, 34) và 119 bản án nguồn. Bản cũ 6.360 thiếu 1.407 điều lao động và 8 bản án lao động. Candidate giữ đủ 6.360 ID cũ; bốn câu kiểm tra truy xuất cùng hai câu án lệ chính thức đạt. Chi tiết `reports/corpus_candidate_20261027.json`; đây là chẩn đoán kỹ thuật, không phải benchmark pháp lý. Bản cũ được giữ ở `data/processed-before-20261027` trên máy; candidate đã chuyển sang `data/processed`.
- Khi corpus có chủ đề 20, hệ thống mở phạm vi lao động; với corpus cũ không có chủ đề này, câu hỏi lao động được từ chối. Setup kiểm tra hash/số lượng và chỉ xuất corpus mới hoàn chỉnh, không ghi đè corpus hiện có. Đã chạy `setup.ps1` tạo `.venv`, cài dependencies và xác nhận corpus; 54 kiểm thử Python đạt trong môi trường mới. Chưa xác nhận cài đặt trên một máy khác.
- Đã có launcher một lệnh cho backend và UI, kiểm tra điều kiện đầu vào/cổng, build UI khi nguồn thay đổi, chạy Next standalone và dừng các tiến trình do launcher tạo. Xem `Start-VietLegal.ps1` ở gốc repository.
- UI đọc số nguồn thực tế, cho phép xem toàn bộ bản ghi, mở nguồn gốc, lưu 20 lượt trong trình duyệt, sao chép hoặc tải kết quả kèm nguồn. Các trạng thái không có nguồn, ngoài phạm vi và không thể sinh câu trả lời được phân biệt.
- Kiểm thử production qua HTTP thật qua proxy, SSE, truy xuất nguồn và 5 tình huống đạt; 49 kiểm thử Python đạt. Kiểm tra trình duyệt: tra Điều 301, mở toàn bộ nguồn, lưu/khôi phục lịch sử và bố cục rộng 390px. Kết quả máy đọc được tại `reports/product_smoke.json`. Kiểm thử này không chứng minh độ đúng pháp lý hoặc chất lượng mô hình.
- Theo yêu cầu người dùng, đã dừng tải Qwen/Ollama và hoãn huấn luyện model. Runtime vẫn ở chế độ trích nguồn BM25; phần trả lời tổng hợp, đánh giá chất lượng độc lập và cài đặt trên máy sạch còn phải làm. Xem `docs/PRODUCT_DELIVERY.md`.

## Cập nhật 2026-10-26

- Đã nhập **trích đoạn án lệ được công bố** của 44/2021/AL (đoạn [2], Công báo Chính phủ, Quyết định 594/QĐ-CA) và 67/2023/AL (đoạn [2]–[4], PDF TAND tối cao, Quyết định 364/QĐ-CA). Văn bản được đối chiếu với trang PDF đã render; mỗi bản ghi có URL, trang và phạm vi nội dung. Đây không phải toàn văn án lệ hoặc toàn văn quyết định nguồn. Chín bản án nguồn gắn nhãn án lệ trong dataset vẫn bị chặn ở retrieval.
- Runtime hiện có **6.362 bản ghi** (6.360 nguồn ETL + 2 trích đoạn chính thức). Smoke qua TestClient: tra mã án lệ 44/67 trả đúng ID trích đoạn chính thức; câu thương mại trả Điều 301 top 1; câu thời tiết ngoài phạm vi. 46 test đạt. Dense/QLoRA vẫn chưa bật.
- `eval/pilot_30_questions.v4.draft.jsonl` và `eval/heldout_15_questions.v3.draft.jsonl` gán ID trích đoạn chính thức cho câu án lệ 44/67. Trên câu có nhãn, Recall@5 pilot = 25/25, heldout draft = 12/13. Cả hai tập `reviewed=false`, được soạn từ corpus nên chỉ là chẩn đoán, chưa đo độ chính xác pháp lý thực tế. Câu heldout-02 bị hụt top 5 cần phân tích sau khi có nhãn chuyên gia.

### Lịch sử trước khi nhập trích đoạn chính thức

- `review/precedents-2026-10-19/publication_catalog.json` ghi 8 số án lệ riêng, 6 liên kết tới bản án/quyết định nguồn trong corpus, 2 chưa có nguồn đúng. **Chưa nhập toàn văn án lệ công bố**; một bản án nguồn không đồng nghĩa toàn bộ nội dung là án lệ. Bản ghi 86 chỉ khớp sơ bộ qua nguồn thứ cấp.
- `eval/pilot_30_questions.v2.draft.jsonl` và `eval/heldout_15_questions.v1.draft.jsonl` có 30/15 câu tách biệt. 24/12 câu luật trỏ tới ID nguồn. Câu án lệ 44 và 67 kỳ vọng no_evidence trong runtime hiện tại vì chưa nhập văn bản công bố. Cả hai tập đều **AI draft, reviewed=false**, chưa phải gold hoặc held-out đã khóa.
- BM25 bổ sung độ phủ từ khóa trong tiêu đề điều luật. Trên 24 câu luật pilot draft, Recall@5 tăng từ 0,4167 lên 1,0; trên 12 câu luật ở tập draft tách riêng là 0,9167. Đây là chẩn đoán có nguy cơ lạc quan vì câu hỏi được soạn từ corpus, chưa chứng minh chất lượng thực tế.
- Runtime hiện có 6.360 bản ghi, 9 nguồn án lệ chưa thẩm định bị loại khỏi câu trả lời; dense vẫn khóa vì chưa xác minh tương thích model/index. Chưa train GPU.
- Gọi toàn pipeline với cả 45 câu bản nháp: 0/45 trường hợp sai `expected_status` (evidence_only/no_evidence/out_of_scope). Phép kiểm này không đo độ đúng của nội dung trả lời; nhãn dự kiến cũng là AI draft.

## Cập nhật 2026-10-19 (ưu tiên hơn các số liệu lịch sử bên dưới)

**Đối chiếu án lệ đã thực hiện bởi AI:** `review/precedents-2026-10-19/ASSESSMENT.md` và `decisions.json` ghi 3 nhãn sai (44, bản 67 Đà Nẵng, 84), 5 bản khớp danh tính văn bản nguồn và 1 bản khớp sơ bộ (86). Đã kiểm tra hash nội dung của cả 9 hồ sơ trước khi lưu. Không còn chặn công việc để yêu cầu người dùng rà 9 nhãn. Cần thu thập riêng phần án lệ công bố và liên kết văn bản nguồn trước khi bật trả lời án lệ; chưa gán verified cho toàn bộ bản án nguồn. Đây là đánh giá AI có dẫn nguồn, không phải thẩm định con người hoặc xác nhận toàn văn/hiệu lực pháp lý.

- Checkout đang phát triển: `F:\DAP\github-publish`. API TestClient đã chạy với corpus 6.360 bản ghi tại checkout này; không khẳng định server/UI đang chạy nền đã được khởi động lại.
- 9 bản ghi `doc_type=precedent` chưa có `metadata.precedent_verification=verified` bị loại khỏi BM25, exact lookup và kết quả dense trước khi đưa vào trả lời. Dữ liệu gốc vẫn được giữ; còn 6.351 bản ghi đủ điều kiện tìm kiếm. Trạng thái verified chỉ dành cho nhãn đã được đối chiếu, không đặt hàng loạt để vượt cổng.
- Hồ sơ thủ công: `review/precedents-2026-10-19/README.md`, toàn văn 9 case và `decisions.json`. Cổng án lệ trả HTTP 502 trong lần truy cập bằng công cụ. Hai nguồn khác tòa/ngày cùng gắn nhãn 67/2023/AL cần được đối chiếu; chưa kết luận nguồn nào là án lệ chính thức.
- 41 kiểm thử đạt. `reports/runtime_smoke.json` là lần đo mới: hỏi Án lệ 44 trả no_evidence; thời tiết ngoài phạm vi; câu hỏi thương mại trả đoạn trích. BM25 còn xếp văn bản chưa sát nghĩa lên đầu; chưa đạt cổng chất lượng retrieval.
- Qdrant cũ vẫn 6.323 điểm ở checkout gốc, không được ghép với manifest mới. Dense tiếp tục tắt. Chưa train GPU.
- Chưa chuyển pilot nháp thành gold và chưa sinh dữ liệu train từ nhãn án lệ chưa xác minh. Người thẩm định cần ghi quyết định cùng nguồn chính thức trước khi tiếp tục phần dữ liệu án lệ.

Cập nhật đối chiếu nội dung: ETL mới xác minh `embedding_text_hash` bằng SHA-256 của văn bản UTF-8 gốc (32 ký tự hex đầu). Lần chạy riêng tại `data/hash-verified` nhận đủ 6.249 bản ghi pháp điển và 111 bản ghi nguồn tòa án, tổng 6.360; không còn dòng pháp điển bị cách ly. Baseline đang phục vụ và Qdrant vẫn là bản 6.323; chưa chuyển sang candidate. Xem `reports/hash_reconciliation.json`. Tính đúng nhãn án lệ là cổng thẩm định riêng, không được chứng minh bằng hash embedding.

Cập nhật GPU: người dùng chọn hướng xem xét Colab/Kaggle vì laptop không có CUDA. Đã thêm notebook portable, checkpoint/resume và hai test cho cloud support. Notebook mới kiểm tra cú pháp, chưa train cloud. Chi tiết: `docs/CLOUD_TRAINING.md`.

| Cổng | Đã có | Còn thiếu để đạt |
|---|---|---|
| Tuần 1: ETL/PostgreSQL/pilot | Profile toàn bộ shard, bộ lọc chủ đề đúng 12/34, 6.323 records, giữ vector gốc, cách ly 37 dòng, loader transaction, 30 câu pilot nháp | Docker/PostgreSQL chạy thật; thẩm định 9 nhãn án lệ và 30 câu pilot |
| Tuần 2: Hybrid/dataset | Qdrant local đủ 6.323 điểm; test self-vector và metadata filter; BM25/RRF; dense gate; script compatibility; đánh giá kỹ thuật; script sinh đề xuất 4 loại | Revision embedding gốc, model local, test CPU compatibility; 3 baseline thật trên pilot reviewed; đủ 200/300/400/300 mẫu và review/quota trap |
| Tuần 3: Train | CLI train PhoBERT 3 nhiệm vụ, QLoRA Qwen; cổng reviewed/split; log loss/metric/VRAM khi chạy | CUDA/weights/dataset reviewed; thực thi train; export GGUF; đo 4 model đồng thời; chưa kiểm thử integration training |
| Tuần 4: Pipeline | Scope rules, model adapters, BM25/identifier lookup, evidence per request, L1 hard block, L2 advisory/error fallback, API/SSE | Model thật; latency đầy đủ với dense/Qwen/PhoBERT; kiểm thử mất mạng vật lý |
| Tuần 5: UI/ablation | Trang Next.js /vietlegal, nguồn/excerpt, trạng thái, SSE; build thành công | QA trình duyệt trực quan, held-out 15 câu độc lập được khóa; ablation đúng tập/đúng models |
| Tuần 6: Đóng gói | Dockerfile/Compose, setup Windows/Linux, README lệnh chạy trực tiếp | Docker Desktop đang lỗi; clean-machine test; weights công khai/model cards, demo video, báo cáo/slides cuối |

## Kiểm chứng đã chạy

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests -q -p no:cacheprovider --basetemp F:\DAP\.test-temp-hash`: **38 passed**, gồm hồi quy hash và cloud support; một cảnh báo deprecation TestClient/httpx.
- Parse cú pháp 20 module Python: đạt. Việc này không chứng minh các dependency train hoặc model inference chạy được.
- `npm run build`: thành công, route `/vietlegal` được tạo.
- `reports/qdrant_smoke.json`: count 6.323, cả hai nguồn self-vector tìm thấy trong top10 và lọc nguồn đúng. Không phải kiểm chứng embedding câu hỏi.
- `reports/runtime_smoke.json`: kiểm thử API trên corpus thật trước bản sửa exact-reference; lưu để thấy lỗi truy xuất án lệ ban đầu.
- `reports/http_smoke.json` (khi lệnh hoàn tất): kiểm thử mới qua Next.js proxy với bản sửa exact-reference.
- `R1_diagnostic_bm25.json`: phép đo 26 câu title-derived chưa review của phiên bản trước exact-reference. Recall@5/MRR@5 khoảng 0,9615; **không phải benchmark pháp lý hoặc ablation**. 4 câu ngoài phạm vi không đưa vào mẫu số retrieval.

## Vấn đề môi trường

Docker Desktop báo lỗi `initializing Inference manager ... dockerInference` khi được khởi động để thử PostgreSQL. Chưa xác định nguyên nhân gốc; không reset dữ liệu, không thay cấu hình Docker. Tiếp tục bằng Python/Node và Qdrant file local.

Chưa phát hiện nvidia-smi/Ollama/checkpoint trong kiểm tra ban đầu; không suy ra rằng máy chắc chắn không có GPU. Cần xác định môi trường CUDA thực tế trước train.

Review độc lập đã được yêu cầu theo skill nhưng agent bị giới hạn usage trước khi đọc mã. Không coi là đã có review độc lập. Các sửa cuối được tự kiểm tra bằng test hồi quy.

## Quyết định giữ tính trung thực

Không gán reviewed=true cho mẫu chưa thẩm định; không tạo số đo train/held-out giả; không gọi API offline sinh dữ liệu khi chưa có key/model đã chọn; không upload weights hay công bố repo. Không gán vector toàn văn cho các excerpt mới.

