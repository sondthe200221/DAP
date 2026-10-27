"""Real-corpus smoke checks for enterprise coverage, without a legal-gold claim."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_pipeline

CASES=[
 ('Khi nào doanh nghiệp mất khả năng thanh toán được yêu cầu phá sản?','bankruptcy'),
 ('Đăng ký nhãn hiệu của doanh nghiệp cần điều kiện gì?','ip'),
 ('Doanh nghiệp được thuê đất trả tiền hằng năm không?','land'),
 ('Điều kiện chỉ định thầu là gì?','bidding'),
 ('Dự án nào phải chấp thuận chủ trương đầu tư?','investment'),
 ('Điều kiện kinh doanh bất động sản là gì?','real_estate'),
 ('Công trình nào phải có giấy phép xây dựng?','construction'),
 ('Đối tượng nào phải có giấy phép môi trường?','environment_permits'),
 ('Người sử dụng lao động phải đóng BHXH cho ai?','social_insurance'),
 ('Trách nhiệm phòng cháy chữa cháy của cơ sở?','fire_safety'),
 ('Điều kiện kinh doanh vận tải đường bộ?','road_transport'),
 ('Doanh nghiệp xử lý dữ liệu cá nhân của khách hàng thế nào?','personal_data'),
 ('Trách nhiệm lập báo cáo tài chính của đơn vị kế toán?','accounting'),
 ('Tờ khai hải quan cần chứng từ gì?','customs'),
 ('Quy định quản lý ngoại hối?','banking'),
 ('Điều kiện hợp đồng thế chấp tài sản?','civil'),
 ('Thời hiệu khởi kiện tranh chấp trọng tài?','dispute'),
 ('Trách nhiệm kê biên thi hành án?','enforcement'),
 ('Khai khống thuế bị phạt như thế nào?','tax'),
]

if __name__=='__main__':
 engine=load_pipeline(); results=[]
 for question,scope in CASES:
  response=engine.answer(question)
  evidence=list(response['evidence'].values())
  assert response['scope']==scope,(question,response['scope'])
  assert response['status']=='evidence_only' and evidence,(question,response['status'])
  if scope in {r['metadata'].get('enterprise_domain') for r in engine.records if r.get('source')=='official_gazette_law'}:
   assert any(e.get('metadata',{}).get('enterprise_domain')==scope for e in evidence),(scope,'official source absent from top 5')
  results.append({'question':question,'scope':scope,'status':response['status'],'sources':[{'id':e['id'],'article':e['article'],'law':e['law_name']} for e in evidence]})
  print(scope+': passed',flush=True)
 output={'record_count':len(engine.records),'areas':len(engine.coverage),'cases':results,'legal_correctness_verified':False,'diagnostic_only':True}
 Path('reports/enterprise_retrieval_smoke.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
