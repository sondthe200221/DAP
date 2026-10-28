"""Pin newer consolidated editions separately for version comparison."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.prepare_foundation_sources import prepare
ROOT=Path(__file__).resolve().parents[1]
SOURCES=[
 ('credit_202609','143/2026/VBHN-LQ-VPQH','Luật Các tổ chức tín dụng — hợp nhất 23/09/2026','van-ban-hop-nhat-so-143-2026-vbhn-lq-vpqh-470556/68770.htm','2026-09-23',None,'banking',22),
 ('water_202609','150/2026/VBHN-LQ-VPQH','Luật Tài nguyên nước — hợp nhất 25/09/2026','van-ban-hop-nhat-so-150-2026-vbhn-lq-vpqh-470647.htm','2026-09-25',None,'resources',27),
 ('geology_202609','149/2026/VBHN-LQ-VPQH','Luật Địa chất và khoáng sản — hợp nhất 25/09/2026','van-ban-hop-nhat-so-149-2026-vbhn-lq-vpqh-470646.htm','2026-09-25',None,'resources',27),
]
if __name__=='__main__':prepare(SOURCES,ROOT/'data/official/versions-20261028',ROOT/'official/version_sources_20261028.json')
