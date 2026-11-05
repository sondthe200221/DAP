"""Select complete paragraph groups; never trim a legal sentence at an arbitrary character."""
import re

def select_context(row,question,max_tokens=1800):
    content=row['content'];spans=[]
    # Legal paragraphs/clauses are preferable to arbitrary character windows.
    starts=[m.start() for m in re.finditer(r'(?m)^\s*\d+\.\s+',content)]
    if not starts:starts=[0]
    if starts[0]>0:starts.insert(0,0)
    for i,start in enumerate(starts):spans.append((start,starts[i+1] if i+1<len(starts) else len(content)))
    terms=set(re.findall(r'\w+',question.casefold()))
    focus=row.get('semantic_passage',{}).get('start')
    ranking=sorted(range(len(spans)),key=lambda i:(-(20 if focus is not None and spans[i][0]<=focus<spans[i][1] else 0)-
        len(terms & set(re.findall(r'\w+',content[spans[i][0]:spans[i][1]].casefold()))),i))
    selected=[];budget=max_tokens*3  # Conservative character guard; generator has a separate tokenizer budget.
    for i in ranking:
        a,b=spans[i]
        if b-a<=budget:
            selected.append((a,b));budget-=b-a
    if not selected:
        return {'excerpt':'','context_complete':False,'context_reason':'clause_exceeds_context_budget','context_segments':[]}
    selected.sort();text='\n\n'.join(content[a:b] for a,b in selected)
    return {'excerpt':text,'context_complete':len(selected)==len(spans),
            'context_segments':[{'start':a,'end':b} for a,b in selected],
            'excerpt_start':selected[0][0],'excerpt_end':selected[-1][1],
            'is_excerpt':len(selected)!=len(spans)}
