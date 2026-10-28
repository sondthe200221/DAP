"""Pin a separate batch of official implementing decrees, including original annexes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.prepare_foundation_sources import prepare
from scripts.import_guidance import layout_pdf_lines
ROOT=Path(__file__).resolve().parents[1]
SOURCES=[
 ('data_guidance','165/2025/NĐ-CP','Quy định chi tiết một số điều và biện pháp thi hành Luật Dữ liệu','nghi-dinh-so-165-2025-nd-cp-45395.htm','2025-06-30','2025-07-01','personal_data',3),
 ('labor_registration','318/2025/NĐ-CP','Quy định chi tiết một số điều của Luật Việc làm về đăng ký lao động và hệ thống thông tin thị trường lao động','nghi-dinh-so-318-2025-nd-cp-46804/60300.htm','2025-12-12','2026-01-01','social_insurance',20),
 ('employment_services','352/2025/NĐ-CP','Quy định chi tiết một số điều của Luật Việc làm về dịch vụ việc làm','nghi-dinh-so-352-2025-nd-cp-468351.htm','2025-12-30','2026-01-01','social_insurance',20),
 ('unemployment','374/2025/NĐ-CP','Quy định chi tiết một số điều của Luật Việc làm về bảo hiểm thất nghiệp','nghi-dinh-so-374-2025-nd-cp-468724.htm','2025-12-31','2026-01-01','social_insurance',20),
]
if __name__=='__main__':
 prepare(SOURCES,ROOT/'data/official/guidance-20261028',ROOT/'official/guidance_sources_20261028.json',layout_pdf_lines)
