"""Extract guidance PDFs by layout, keeping fragmented glyph runs on their visual line."""
from io import BytesIO
from pathlib import Path
import re
import sys
from pypdf import PdfReader
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.import_legal_updates import build
from scripts.import_foundations import foundation_articles
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={'data_guidance':34,'labor_registration':25,'employment_services':29,'unemployment':46}

def layout_pdf_lines(data):
    lines=[]
    for page_number,page in enumerate(PdfReader(BytesIO(data)).pages,1):
        for raw in page.extract_text(extraction_mode='layout').splitlines():
            line=raw.strip()
            if not line or 'CÔNG BÁO/Số' in line or re.fullmatch(r'\d+',line):continue
            lines.append((line,page_number))
    return lines

if __name__=='__main__':
    build(ROOT/'official/guidance_sources_20261028.json',ROOT/'data/official/guidance-20261028',
          ROOT/'official/guidance_20261028.jsonl',EXPECTED,foundation_articles,layout_pdf_lines)
