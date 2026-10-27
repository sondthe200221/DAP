"""Compare immutable evaluation results without rewriting source labels or baselines."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def compare(before,after):
 a=json.loads((ROOT/'reports'/before).read_text(encoding='utf-8'))
 b=json.loads((ROOT/'reports'/after).read_text(encoding='utf-8'))
 for key in ('question_sha256','corpus_sha256','official_laws_sha256'):
  if a['suite_manifest'][key]!=b['suite_manifest'][key]:raise ValueError('Cannot compare changed '+key)
 if [(c['id'],c['question'],c['relevant_ids']) for c in a['results']]!=[(c['id'],c['question'],c['relevant_ids']) for c in b['results']]:
  raise ValueError('Case labels changed')
 gains=[];losses=[]
 for old,new in zip(a['results'],b['results']):
  if not old['relevant_ids']:continue
  if old['routed']['recall']==0 and new['routed']['recall']>0:gains.append(new['id'])
  if old['routed']['recall']>0 and new['routed']['recall']==0:losses.append(new['id'])
 return a,b,{'before':before,'after':after,'new_anchor_hits':gains,'lost_anchor_hits':losses}


if __name__=='__main__':
 old,new,main=compare('enterprise_evaluation_v2_baseline.json','enterprise_evaluation_v2_vietnamese_accepted.json')
 extra_old,extra_new,extra=compare('followup20_baseline.json','followup20_vietnamese_accepted.json')
 p=lambda x:f'{100*x:.1f}%'
 lines=['# Cải thiện nhận diện và tìm kiếm tiếng Việt — 27/10/2026','',
 '## Thay đổi đã kiểm chứng','',
 '- Giữ BM25 có dấu cho câu có dấu. Với câu không dấu, dùng nhánh BM25 bỏ dấu được xây từ cùng văn bản và tần suất từ; không dùng vector hoặc model mới.',
 '- Nhánh bỏ dấu lưu postings gọn và tính điểm theo cùng công thức BM25Okapi; có kiểm thử so sánh số điểm với rank_bm25 trên corpus nhỏ có từ trùng sau bỏ dấu.',
 '- Mở rộng các viết tắt BHXH, BHYT, PCCC, TNHH, GTGT/VAT, TNDN/TNCN theo ranh giới từ. Mở rộng trước khi bỏ dấu để vật không bị biến thành viết tắt VAT.',
 '- Phân biệt thuê/thuế theo ngữ cảnh; thêm từ vựng nhà thầu, xe tải/nhà xe và mua hàng; không tự nhận câu về thực đơn/thời tiết/kết quả bóng đá là pháp lý chỉ vì có công ty/giám đốc. Câu có nội dung hợp đồng, quyền, nghĩa vụ, xử phạt vẫn được xem xét như pháp lý.',
 '- Loại trường hợp thì công ty bị nhận thành thi công sau khi bỏ dấu. Chọn cửa sổ đoạn trích bằng token chuẩn hóa nhưng giữ nguyên văn bản và offset gốc.',
 '- Trình đánh giá từ chối ghi đè kết quả cũ. API trạng thái công khai tokenizer hiện dùng.',
 '', '## Kết quả trên cùng câu hỏi, nhãn và corpus','',
 'Đo khả năng tìm được điều tham chiếu đã chọn trong top 5. Không phải tỷ lệ trả lời đúng pháp luật.','',
 '| Nhóm | Trước sửa | Bản được chọn |','|---|---:|---:|']
 for key,label in [('natural','38 câu tự nhiên'),('unaccented_or_acronym','12 câu không dấu/viết tắt'),('verified_precedent','2 mã án lệ')]:
  lines.append(f"| {label} | {p(old['summary']['by_kind'][key]['routed_hit_at_5'])} | {p(new['summary']['by_kind'][key]['routed_hit_at_5'])} |")
 lines += [f"| Tổng 52 câu có nguồn tham chiếu | {p(old['summary']['retrieval']['routed_hit_at_5'])} | {p(new['summary']['retrieval']['routed_hit_at_5'])} |",
 f"| 12 câu có nguồn trong bộ bổ sung | {p(extra_old['summary']['retrieval']['routed_hit_at_5'])} | {p(extra_new['summary']['retrieval']['routed_hit_at_5'])} |",'',
 f"- Bộ 68 câu: MRR@5 qua pipeline {old['summary']['retrieval']['routed_mrr_at_5']:.3f} → {new['summary']['retrieval']['routed_mrr_at_5']:.3f}. Nhận diện đúng nhãn phạm vi {p(old['summary']['scope_exact_match'])} → {p(new['summary']['scope_exact_match'])}.",
 f"- Ca tìm thêm được điều tham chiếu: {', '.join(main['new_anchor_hits']) or 'không có'}. Ca trước tìm được nhưng nay mất: {', '.join(main['lost_anchor_hits']) or 'không có'}.",
 f"- Bộ bổ sung: nhận diện đúng phạm vi {p(extra_old['summary']['scope_exact_match'])} → {p(extra_new['summary']['scope_exact_match'])}. Ca mất điều tham chiếu: {', '.join(extra['lost_anchor_hits']) or 'không có'}.",
 f"- Câu ngoài pháp lý: bộ chính {old['summary']['negative_controls']['correctly_rejected']}/5 → {new['summary']['negative_controls']['correctly_rejected']}/5; bộ bổ sung {extra_old['summary']['negative_controls']['correctly_rejected']}/3 → {extra_new['summary']['negative_controls']['correctly_rejected']}/3.",
 f"- Khởi tạo trên lần đo này: {new['startup_ms']/1000:.2f}s (trước: {old['startup_ms']/1000:.2f}s). Truy vấn pipeline p50 {new['summary']['latency_ms']['routed_p50']/1000:.3f}s, p95 {new['summary']['latency_ms']['routed_p95']/1000:.3f}s. Không phải phép đo nhiều người dùng.",
 '', '## Thiết kế và giới hạn phép đo','',
 '- Bộ 68 đã được dùng phân tích/sửa nên nay là bộ hồi quy đã lộ, không phải held-out. Manifest gốc giữ lịch sử lúc khóa; trường production_tuning_on_this_set=false trong manifest mô tả thời điểm tạo bộ, không mô tả việc sửa thuật toán lần này.',
 '- Bộ bổ sung 20 tình huống được khóa trước khi sửa: 12 câu có nguồn tham chiếu khác ID bộ 68, 3 câu ngoài pháp lý, 3 câu kiểm tra phạm vi và 2 bộ lọc rỗng. Cũng do AI soạn sau khi đọc nguồn; kết quả trước/sau được dùng phân tích nên không phải đánh giá chuyên gia độc lập hoặc bộ mù.',
 '- Không sửa nhãn hoặc thêm ID nguồn kỳ vọng dựa theo kết quả. Baseline và dữ liệu khóa giữ nguyên. Số lượng nguồn hợp lệ thay thế chưa được chú giải đầy đủ.',
 '- Thử nghiệm trung gian bỏ dấu toàn bộ đạt 34/52 nhưng câu tự nhiên tụt từ 24/38 xuống 23/38; không chọn để chạy. Bản dùng hai cách tìm đạt kết quả trong bảng. Thử nghiệm trung gian có thay đổi luật phạm vi cùng thời điểm, không phải ablation tách riêng từng yếu tố.',
 '- 134 kiểm thử Python đạt, gồm điểm BM25 nhánh postings, xử lý dấu/viết tắt/ngữ cảnh và trích đoạn đúng offset. Kiểm thử kỹ thuật không chứng minh đúng pháp luật.',
 '', '## Phần còn thiếu','',
 '- Các câu đời thường về thời hiệu, điều kiện và khái niệm vẫn có thể không tìm đúng điều đã chọn. Cần tiếp tục cải thiện xếp hạng và gán nhãn nhiều nguồn hợp lệ.',
 '- Một số câu tìm được đúng bản ghi nhưng cửa sổ đoạn trích chưa chứa neo nội dung được chọn trong bộ đo. Cần cải thiện chọn đoạn theo mệnh đề và đánh giá đủ ngữ cảnh.',
 '- Câu nhập lẫn có dấu/không dấu, viết sai chính tả và các cách nói chưa có trong quy tắc chưa được kiểm chứng rộng.',
 '- Chưa bật dense/hybrid, reranker, NLI hay model sinh; vẫn giữ yêu cầu hoãn Qwen/huấn luyện.',
 '', '## Tái lập','',
 '```powershell',
 '.venv/Scripts/python.exe eval/run_enterprise_evaluation.py --output reports/repeat-vietnamese-68.json',
 '.venv/Scripts/python.exe eval/run_enterprise_evaluation.py --questions eval/enterprise_followup20.v1.diagnostic.jsonl --output reports/repeat-vietnamese-20.json',
 '```','',
 'Chọn tên đầu ra mới nếu tệp đã có. Chạy `eval/compare_vietnamese_runs.py` để tạo lại bảng so sánh. Các JSON *_baseline giữ bản cũ; *_accepted là bản đã chọn.']
 (ROOT/'reports/VIETNAMESE_RETRIEVAL_IMPROVEMENT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 (ROOT/'reports/vietnamese_retrieval_comparison.json').write_text(json.dumps({'diagnostic_only':True,'independent_expert_gold':False,'known_regression_sets':True,'comparisons':[main,extra]},ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'main':new['summary']['retrieval'],'supplementary':extra_new['summary']['retrieval']},ensure_ascii=False))
