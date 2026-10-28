"""Import a separate batch, supporting NFC headings and inserted lettered articles."""
import json
from pathlib import Path
import re
import sys
import unicodedata
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.import_legal_updates import build
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={'credit':213,'data':46,'cybersecurity':45,'vocational':45,'employment':55,
          'water':86,'geology':115,'electronic_transactions':53,'anti_money_laundering':66}

def foundation_articles(lines):
    articles=[];current=None;last=(0,'')
    for original,position in lines:
        text=re.sub(r'[ \t]+',' ',original).strip()
        if not text:continue
        if current and (text in {'Nơi nhận:','TM. CHÍNH PHỦ','CHỦ TỊCH QUỐC HỘI','VĂN PHÒNG QUỐC HỘI','XÁC THỰC VĂN BẢN HỢP NHẤT'}
                        or text.startswith(('Phụ lục I','PHỤ LỤC I'))):break
        heading=unicodedata.normalize('NFC',text)
        spaced=re.match(r'^Đ\s*i\s*ề\s*u\s+([\d\s]+)\.\s*(.*)',heading)
        if spaced:heading='Điều '+spaced[1].replace(' ','')+'. '+spaced[2]
        match=re.match(r'^Điều\s+(\d+)([a-zđ]?)\.\s*(.*)',heading)
        if match:
            order=(int(match[1]),match[2])
            sequential=(order==(last[0]+1,'')) or (order[0]==last[0] and order[1] and
                         ord(order[1])==(ord(last[1])+1 if last[1] else ord('a')))
            if sequential:
                current={'number':match[1]+match[2],'title':heading,'parts':[],'start':position,'end':position}
                articles.append(current);last=order
        if current:current['parts'].append(text);current['end']=position
    if not articles:raise ValueError('No sequential main-body articles')
    return articles

if __name__=='__main__':
    build(ROOT/'official/foundation_sources_20261028.json',ROOT/'data/official/foundations-20261028',
          ROOT/'official/foundations_20261028.jsonl',EXPECTED,foundation_articles)
