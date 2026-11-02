**Kết luận kiểm tra ba hook PhoBERT — 02/11/2026**

Cần cải thiện phân loại ý định/lĩnh vực và bổ sung đối chiếu ngữ nghĩa câu trả lời–nguồn. Rerank hiện có nhưng giảm điểm truy xuất trong bộ chẩn đoán. **Chưa có bằng chứng thử model cho thấy PhoBERT là lựa chọn tốt hơn**, vì cả ba thư mục checkpoint `models/phobert_classifier`, `models/phobert_reranker`, `models/phobert_nli` đều chưa tồn tại. Không bật module, tải model, huấn luyện hoặc đổi cấu hình phục vụ trong đợt kiểm tra này.

**1. Phân loại — đã có bằng chứng cần cải thiện**

Tạo trước khi chạy một bộ 52 câu mới: 40 câu pháp lý diễn đạt đời thường và 12 yêu cầu ngoài nhiệm vụ hỏi đáp pháp lý. Lưu bộ gốc và hash, không sửa nhãn sau khi xem kết quả. Nhãn do agent đặt, cho phép nhiều lĩnh vực hợp lý ở câu có giao thoa; chưa có chuyên gia độc lập thẩm định. Chạy thêm phiên bản bỏ dấu của cùng 52 câu; hai nhóm không độc lập.

Trên 52 câu gốc:

- Khớp một trong các lĩnh vực kỳ vọng: **35/52**, trong đó 30/40 câu pháp lý đúng lĩnh vực và 5/12 yêu cầu ngoài phạm vi được từ chối.
- Xét riêng ranh giới pháp lý/ngoài phạm vi: **42/52**; ba câu pháp lý bị từ chối và bảy yêu cầu ngoài nhiệm vụ vẫn được nhận vào.
- Bảy câu pháp lý khác được nhận vào nhưng lệch nhóm kỳ vọng, ví dụ lao động thành doanh nghiệp hoặc thi hành án thành án lệ.
- Phiên bản bỏ dấu có cùng số lượng đúng/sai; không cộng thành 104 ví dụ độc lập và không suy ra tỷ lệ lỗi của lưu lượng người dùng thật.

Ví dụ lỗi có nội dung rõ:

- `C01`: “Sếp giữ tiền công của tôi suốt ba tháng, tôi phải làm gì?” → `out_of_scope`.
- `C13`: đăng ảnh và số điện thoại của khách lên mạng khi chưa hỏi ý kiến → `out_of_scope`.
- `C16`: nhà máy xả nước chưa xử lý xuống sông → `out_of_scope`.
- `C30`: đã có bản án có hiệu lực, bên thua chưa trả tiền → `precedent`, do `rule_scope` bắt cụm “bản án” trước khi xét ý định thi hành án.
- `N04`: yêu cầu viết bài quảng cáo mỹ phẩm → `advertising_tourism`.
- `N10`: yêu cầu dịch câu về xuất nhập khẩu sang tiếng Anh → `customs`.

Sáu ví dụ trên được gửi tiếp qua HTTP thật tại `localhost:5173/backend-api`. C01/C13/C16 bị từ chối và không truy xuất; C30 trả `answered` với 5 nguồn; N04 trả `answered` với 5 nguồn; N10 truy xuất 5 nguồn rồi `citation_blocked`. Bằng chứng nguyên vẹn trong `live_routing.jsonl`. Đây là xác nhận hành vi định tuyến, chưa phải đánh giá chuyên gia về mọi nhận định phát sinh trong câu trả lời.

**Hạn chế hook PhoBERT hiện tại:** `LocalSequenceModel` và script huấn luyện chỉ chấp nhận bốn nhãn classifier `business`, `commerce`, `precedent`, `out_of_scope`; rule router hiện có 38 lĩnh vực chuyên ngành cộng án lệ/ngoài phạm vi. Pipeline chỉ gọi classifier khi nhãn rule thuộc bốn nhóm trên. Bật checkpoint bốn nhãn không tự khôi phục được nhóm lao động, thuế, xây dựng, dữ liệu cá nhân… khi rule đã định tuyến sai sang doanh nghiệp/ngoài phạm vi.

**Quyết định:** nên bổ sung nhận diện ngữ nghĩa về nhiệm vụ pháp lý và cải thiện định tuyến lĩnh vực. PhoBERT là ứng viên để fine-tune, không phải checkpoint sẵn có để bật. Cần thiết kế nhãn/hook phù hợp phạm vi hiện tại, hỗ trợ câu giao thoa hoặc hỏi bổ sung, đo riêng false reject/false accept và lỗi dẫn tới lọc sai nguồn. Chưa có cơ sở xác nhận phải dùng PhoBERT thay vì cải thiện router bằng phương án khác.

**2. Rerank — cần sửa, chưa đủ cơ sở thay bằng PhoBERT**

So sánh từ ID kết quả thật đã lưu trong đợt nghiệm thu Hybrid + Qwen, cùng hash pipeline/config đang dùng. Có **78 câu có nguồn tham chiếu và đi Hybrid**; tách hai câu tra án lệ chính xác vì không qua rerank. Không chạy lại model, không mô phỏng điểm PhoBERT, không thay cấu hình sản phẩm.

- BM25 trước hợp nhất: đúng nguồn tham chiếu trong top 5 ở **58/78**.
- BGE trước hợp nhất: **54/78**.
- RRF trước rerank: **66/78 (84,6%)**, MRR@5 = 0,6312.
- MiniLM sau rerank: **58/78 (74,4%)**, MRR@5 = 0,5868.
- MiniLM cứu được 5 ca nhưng làm mất 13 ca đang có đúng nguồn trong RRF top 5; giảm ròng 8 ca.
- Pool RRF top 16 có nguồn tham chiếu ở 74/78 ca, top 60 ở 75/78. Pool không có đúng nguồn thì reranker không thể tự tạo lại nguồn đó.
- Trong 12 câu không dấu/viết tắt của bộ chính, RRF đúng 9/12, MiniLM còn 6/12. Đây là nhóm trộn câu không dấu và viết tắt, không tách thành một đánh giá độc lập riêng về bỏ dấu.

Trên 38 câu tự nhiên, BGE đúng 36/38, RRF 33/38, MiniLM 30/38. Vì vậy chất lượng còn phụ thuộc hợp nhất và cách cấp đoạn cho reranker, không chỉ kích thước model.

Các con số đo nguồn tham chiếu đã chọn, không chứng nhận câu trả lời đúng ngữ nghĩa và không đánh giá đầy đủ nguồn thay thế. Bộ dữ liệu cũ do AI soạn, đã dùng trước đây. Trace ghi đủ pool và các thời gian để chẩn đoán; chưa có A/B thời gian với PhoBERT.

**Hạn chế hook PhoBERT hiện tại:** bật `reranker.enabled` sẽ tắt nhánh MiniLM và chạy PhoBERT trên các ứng viên qua vòng lặp từng cặp. Adapter hiện tải model lên CPU, giới hạn 256 token; không có đoạn chuyển model sang CUDA. Thay model vẫn có rủi ro cắt mất điều kiện khi cặp hỏi–nguồn dài. Không thể suy lợi ích/tốc độ từ số tham số.

**Quyết định:** ưu tiên kiểm tra cửa sổ đoạn nguồn, hạn chế cắt ngữ cảnh, pool ứng viên và cách phối hợp RRF/MiniLM trên bộ độc lập. Có thể huấn luyện PhoBERT reranker làm đối chứng nếu có cặp liên quan/không liên quan được thẩm định; chưa nên mặc định thay MiniLM bằng PhoBERT hoặc tắt MiniLM chỉ theo bộ hiện tại. Giữ nguyên runtime trong đợt này.

**3. NLI — nhu cầu rõ nhất, nhưng bật model chưa đủ**

Dùng hai đoạn nguồn thật của snapshot: Điều đặt cọc (`702eee6c732f95d9d2e5d484237d0b39`) và Điều mức phạt vi phạm (`b15f0c3e3c26e2c9f70076f1b68f7778`). Tạo 12 nhận định chẩn đoán gồm 4 hỗ trợ, 5 mâu thuẫn văn bản và 3 chưa đủ căn cứ trong đoạn. Các ca phủ đảo vai trò, sai tỷ lệ/căn cứ tính, bỏ ngoại lệ và khẳng định hiệu lực/thời hạn không có trong nguồn. Lưu nguyên văn premise, hash, nguồn, nhãn kỳ vọng và cờ chưa được chuyên gia review; không đưa vào dữ liệu huấn luyện.

**Cả 12 ca đều qua L1** vì có mã E1 đúng tập nguồn. Tám ca mâu thuẫn/chưa đủ căn cứ vẫn qua. Đây là bằng chứng giới hạn thiết kế của L1, **không phải tỷ lệ bỏ sót hay điểm chính xác của PhoBERT NLI**. L1 chỉ làm kiểm tra mã, không được thiết kế để suy luận nội dung.

Bằng chứng sinh thật đã có: `enterprise-v1-067` trả lời về đặt cọc đảo vai trò và dẫn sang đoạn không hỗ trợ, nhưng L1 vẫn qua (`reports/gpu_hybrid_20261102/qa/main_evaluation.json`).

Kiểm tra đường nối NLI bằng một test double được ghi rõ, trả `contradiction`, confidence 0,99 trên một nhận định sai tỷ lệ. Pipeline thực sự trả **`answered`**, L2 chỉ ghi **`warning`**. Đây là kiểm tra hợp đồng tích hợp, không chạy inference model và không giả làm kết quả PhoBERT. Test có sẵn `test_nli_warning_does_not_block_answer` cũng xác nhận hành vi này.

**Quyết định:** ưu tiên phát triển đối chiếu ngữ nghĩa theo từng nhận định–đoạn trích dẫn. PhoBERT NLI là ứng viên có thể huấn luyện và thử nghiệm, nhưng phải đo với bộ chuyên gia độc lập, false alarm, thiếu dữ kiện, phủ định, ngoại lệ, số tiền và chủ thể. Thiết kế cách phản ứng khi nghi ngờ: sửa có kiểm chứng, hỏi thêm, cảnh báo hoặc giữ lại kết luận tùy mức độ và độ tin cậy đã hiệu chỉnh. Không chặn mọi câu theo một nhãn NLI chưa được kiểm chứng. NLI hỗ trợ văn bản không tự chứng minh hiệu lực theo thời điểm; vẫn cần bước xử lý phiên bản và chuyển tiếp riêng.

**Điều kiện để thật sự thử PhoBERT**

Kho chính thức mô tả [PhoBERT](https://github.com/VinAIResearch/PhoBERT) là mô hình tiền huấn luyện tiếng Việt; các bản được liệt kê có giới hạn 256 token và yêu cầu đầu vào đã tách từ. Kết quả task NLI trong nghiên cứu không chứng minh chất lượng kiểm định pháp lý trên corpus này. Script dự án đã có huấn luyện từng head nhưng cần dữ liệu đúng task, người review, chia train/validation/test và tách bộ đánh giá đã dùng. Không tạo checkpoint bằng đầu ngẫu nhiên để lấy số A/B.

Thứ tự đề xuất: **NLI/grounding và xử lý đầu ra → phân loại ý định/lĩnh vực → đánh giá lại rerank**. Có thể chuẩn bị dữ liệu NLI và classifier song song về mặt công việc, nhưng việc chạy model và phân bổ RAM/VRAM phải đo sau khi có checkpoint; đợt này không phát sinh thêm tải model trên GPU.

**Bằng chứng và cách tái hiện**

- `classification_probes.json`: 52 câu mới, nhãn giữ nguyên trước khi chạy và sáu câu giao thoa không chấm điểm.
- `diagnosis.json`: toàn bộ kết quả classifier, thứ hạng trước/sau rerank, 12 ca văn bản và phép thử hợp đồng NLI, cùng tình trạng checkpoint.
- `live_routing.jsonl`: sáu phản hồi HTTP thật, giữ đầy đủ câu hỏi, nguồn và audit.
- `hook-tests.txt`: **41 passed, 35 deselected**, một cảnh báo deprecation Starlette/httpx. Không thay production code/config trong đợt chẩn đoán.
- `diagnose.py` tổng hợp trực tiếp mã và trace đã lưu; `live_probe.py` gọi ứng dụng đang chạy. Script giữ kết quả bằng chế độ không ghi đè; để chạy lại hãy lưu một bộ kết quả mới hoặc dùng checkout riêng.

Chưa chạy so sánh PhoBERT với baseline: thiếu cả ba checkpoint theo task. Kết luận “cần chức năng” đã có bằng chứng; kết luận “PhoBERT tốt hơn” vẫn cần thử nghiệm sau huấn luyện/kiểm chứng.
