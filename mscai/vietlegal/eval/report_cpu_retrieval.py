"""Render the measured CPU retrieval decision and its remaining limitations."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];D=ROOT/'reports/cpu_retrieval'

def read(name):return json.loads((D/name).read_text(encoding='utf-8'))

if __name__=='__main__':
 selection=read('profile_selection_before_fresh.json');gate=read('deployment_gate.json')
 if not gate['accepted']:raise ValueError('No accepted CPU profile')
 p=lambda x:f'{100*x:.1f}%'
 old=read('bm25-main68.json');chosen=read('cpu_hybrid-minilm16-main68.json');follow=read('cpu_hybrid-minilm16-followup20.json')
 fresh_before=read('bm25-fresh22.json');fresh=read('selected-fresh22.json')
 lines=['# Ưu tiên 2 — tìm kiếm hybrid và reranker chạy CPU','',
 'Ngày 27/10/2026. Đã triển khai chỉ mục CPU riêng, đo đối chứng, chọn cấu hình và kiểm tra qua ứng dụng local. Không tải/chạy Qwen, không huấn luyện hoặc fine-tune.','',
 '## Cấu hình đã chọn','',
 '- BM25 tiếng Việt giữ nhánh có dấu và nhánh bỏ dấu như bản trước.',
 '- Dense mới: `minishlab/potion-multilingual-128M`, 256 chiều, revision `73908c3438cf03b6a01bcb9611d62b23d0726f08`. Đây là static embedding chạy NumPy trên CPU, không phải Nemotron và không dùng vector 4096 chiều cũ.',
 '- Chỉ mục gồm **192.022 đoạn** từ **68.782 bản ghi đủ điều kiện tìm kiếm**. Đoạn thân tối đa 256 token, chồng lấn 32 token; phần tiêu đề tối đa 96 token. Lưu vị trí ký tự nguyên văn và mã nguồn; chín bản án gắn nhãn án lệ chưa xác minh không được đưa vào chỉ mục.',
 '- Hợp nhất BM25/dense bằng RRF, k=10, lấy 60 ứng viên mỗi nhánh. Cross-encoder xét lại 16 ứng viên đầu trước khi trả top 5.',
 '- Reranker: `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, bản ONNX `model_quint8_avx2.onnx`, revision `1427fd652930e4ba29e8149678df786c240d8825`, context 256 token, 4 luồng, chỉ `CPUExecutionProvider`.',
 '- Truy vấn không dấu thường bỏ qua dense/reranker để giữ kết quả BM25 đã chuẩn hóa; truy vấn được mở rộng thành thuật ngữ có dấu có thể đi qua model. Tra mã án lệ chính thức vẫn dùng đối chiếu mã trực tiếp.',
 '- Model và chỉ mục được khóa bằng revision/SHA256; runtime kiểm tra snapshot nguồn, file vector, ánh xạ mã nguồn và vị trí đoạn. Lỗi artifact không được bỏ qua để ghép vector khác không gian.',
 '- Đã thử chặn mọi kết nối socket trong khi nạp model và chạy bộ fresh 22: đạt. Model chỉ được tải ở bước chuẩn bị/cài đặt; runtime dùng đường dẫn local, local_files_only.',
 '', '## So sánh trên bộ đã biết','',
 'Hit@5 là tìm được điều tham chiếu đã chọn trong top 5, không phải độ chính xác kết luận pháp lý. Hai ca mã án lệ được tra trực tiếp, không dùng để chứng minh chất lượng dense/reranker.','',
 '| Cấu hình | Hit@5 bộ chính /52 | MRR@5 chính | Hit@5 bổ sung /12 | p95 lớn nhất (ms) | Quyết định |',
 '|---|---:|---:|---:|---:|---|']
 for s in selection['profiles']:
  reason='Được chọn' if s['profile']==selection['selected_profile'] else '; '.join(s['rejection_reasons']) or 'Không đứng đầu tiêu chí chọn'
  lines.append(f"| {s['profile']} | {s['main_hits']}/52 | {s['main_mrr']:.3f} | {s['followup_hits']}/12 | {s['p95_ms']:.0f} | {reason} |")
 lines += ['',
 '- BM25 → cấu hình chọn: **36/52 → 41/52**, MRR@5 **0,569 → 0,679**. Riêng 38 câu tự nhiên: **25/38 → 30/38**; không dấu/viết tắt giữ **9/12**.',
 '- Bộ bổ sung: **11/12 → 12/12**, MRR@5 **0,767 → 0,794**.',
 '- Cấu hình chọn giữ 35/36 ca trước đã tìm được điều tham chiếu; mất ca enterprise-v1-005 về chủ trương đầu tư. Có sáu ca tìm thêm được. Không coi cải thiện tổng thể là không có hồi quy.',
 '- Reranker BGE-v2-m3 INT8 thử trên CPU tốn 10,31 giây cho 16 cặp ở context 256/4 luồng nên không bật. MiniLM nhỏ hơn được kiểm tra tiếp và đáp ứng mốc p95 2,5 giây trên bộ đo pipeline.',
 '- Dense riêng làm nhóm không dấu giảm mạnh; RRF đơn thuần không đạt đồng thời chất lượng vị trí và độ phủ nên không chọn mặc định.',
 '', '## Kiểm tra fresh trước triển khai','',
 '- Khóa thêm 22 tình huống trước chọn profile: 16 câu có ID nguồn khác hai bộ 68/20 trước đó, 4 câu ngoài pháp lý, 2 bộ lọc không có dữ liệu.',
 '- Chọn cấu hình bằng hai bộ đã biết rồi lưu `profile_selection_before_fresh.json`; sau đó mới đo fresh. Không sửa nhãn hoặc tham số theo kết quả fresh.',
 f"- Fresh Hit@5: **{round(fresh_before['summary']['retrieval']['routed_hit_at_5']*16)}/16 → {round(fresh['summary']['retrieval']['routed_hit_at_5']*16)}/16**. MRR@5: **{fresh_before['summary']['retrieval']['routed_mrr_at_5']:.3f} → {fresh['summary']['retrieval']['routed_mrr_at_5']:.3f}**. Tức là số câu tìm được điều tham chiếu không tăng ở bộ này, nhưng thứ hạng có cải thiện.",
 '- Cả 4 câu ngoài pháp lý và 2 bộ lọc trống trả đúng trạng thái. Nhận diện lĩnh vực đúng 20/22 ở cả hai bản; còn hiểu nhầm nợ công ty thành nợ công và thiếu cách nói sử dụng đất.',
 f"- p95 pipeline trên fresh: {fresh['summary']['latency_ms']['routed_p95']/1000:.2f} giây; trên bộ chính: {chosen['summary']['latency_ms']['routed_p95']/1000:.2f} giây. Đây là phép đo từng yêu cầu trên máy hiện tại, chưa là kiểm thử tải nhiều người dùng.",
 '- Nhãn do AI soạn/đối chiếu corpus, reviewed=false; không phải bộ gold do chuyên gia độc lập thẩm định. Bộ fresh cũng nhỏ và nguồn tham chiếu chưa liệt kê mọi văn bản hợp lệ. Sau khi công bố, bộ này không được coi là held-out cho lần chỉnh tiếp theo.',
 '', '## Trạng thái bàn giao','',
 '- API `/api/v1/legal/status` công khai mode cpu_hybrid, model/revision/chỉ mục và reranker; dữ liệu vẫn 68.791 bản ghi, 68.782 đủ điều kiện tìm kiếm.',
 '- 150 kiểm thử Python đạt; đã kiểm tra production UI qua HTTP/proxy, SSE, đọc nguồn và 6 kịch bản người dùng. Giao diện frontend không thay đổi ở bước này.',
 '- `setup.ps1` / `setup.sh` tự chọn extra cpu-retrieval và chuẩn bị/kiểm tra tài sản khi cấu hình cần CPU model. Đã kiểm tra tài sản và preflight trên máy hiện tại; chưa nghiệm thu cài đặt trên một máy sạch khác hoặc Linux.',
 '- `config.bm25.yaml` giữ cấu hình dự phòng không cần model mới. `Start-VietLegal.ps1` nhận thêm `-Config` để chọn cấu hình này.',
 '', '## Chạy và tái lập','',
 '```powershell',
 '.\\mscai\\vietlegal\\setup.ps1 -DatasetRoot F:\\DAP',
 '.\\Start-VietLegal.ps1 -BackendPort 8123 -UiPort 5273',
 '# Dự phòng BM25, sau khi dừng phiên đang chạy:',
 '.\\Start-VietLegal.ps1 -Config .\\mscai\\vietlegal\\config.bm25.yaml -BackendPort 8123 -UiPort 5273',
 '```','',
 'Thời gian xây chỉ mục mới trên lần chạy này khoảng 467 giây; không chạy lại nếu snapshot và tài sản hiện tại vẫn hợp lệ. Khi nguồn thay đổi, xây chỉ mục ở thư mục mới và cập nhật đường dẫn, không ghi đè bản đang phục vụ.','',
 'Từ mscai/vietlegal, chọn một thư mục kết quả mới để giữ nguyên baseline:','',
 '```powershell',
 '.venv/Scripts/python.exe eval/compare_cpu_profiles.py --output-dir reports/cpu-repeat',
 '.venv/Scripts/python.exe eval/compare_cpu_reranker_profiles.py --output-dir reports/cpu-repeat',
 '.venv/Scripts/python.exe eval/select_cpu_profile.py --output-dir reports/cpu-repeat',
 '.venv/Scripts/python.exe eval/run_enterprise_evaluation.py --skip-raw --output reports/serving-repeat.json',
 '```','',
 'Các script thí nghiệm tạo baseline BM25 tường minh, không kế thừa model đang bật mặc định. Các lượt reranker/fresh đo luồng người dùng; raw metrics để null khi không đo, không tạo số thay thế.',
 '', '## Phần còn thiếu','',
 '- 11/52 câu bộ chính vẫn hụt điều tham chiếu đã chọn; 4/16 câu fresh còn hụt, trong đó có lỗi nhận diện lĩnh vực. Cần tiếp tục gán nhãn nguồn thay thế và phân tích lỗi, không tối ưu lại trên bộ fresh đã dùng.',
 '- Một ca bản ghi đã tìm đúng nhưng cửa sổ đoạn trích chưa chứa neo nội dung được chọn. Reranker chỉ xét view văn bản có giới hạn, không đọc mọi điều kiện/ngoại lệ của toàn văn.',
 '- Chưa xác minh hiệu lực toàn bộ pháp luật, chưa có chuyên gia đánh giá độc lập, chưa bật model trả lời tổng hợp hoặc NLI. Không gọi kết quả này là sản phẩm tư vấn pháp lý đã hoàn thiện.',
 '', '## Nguồn model','',
 '- [Model2Vec Potion multilingual model card](https://huggingface.co/minishlab/potion-multilingual-128M).',
 '- [MiniLM mMARCO cross-encoder upstream](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1).',
 '- [BGE reranker upstream, thử nghiệm không chọn](https://huggingface.co/BAAI/bge-reranker-v2-m3).',
 '- [FastEmbed supported models](https://qdrant.github.io/fastembed/examples/Supported_Models/).']
 (ROOT/'reports/PRIORITY2_CPU_RETRIEVAL.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 print('Priority 2 report generated')
