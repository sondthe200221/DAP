"""Teacher-force valid Vietnamese JSON through the real pinned tokenizer/grammar, without model inference."""
import functools
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parents[1]/'deploy/hf-zerogpu'))
from format_tokens import strict_json_tokens,strict_json_parser
from lmformatenforcer import TokenEnforcerTokenizerData,TokenEnforcer,JsonSchemaParser
from transformers import AutoTokenizer

if __name__=='__main__':
    tokenizer=AutoTokenizer.from_pretrained('Qwen/Qwen2.5-7B-Instruct',revision='a09a35458c702b33eeacc393d103063234e8bc28',trust_remote_code=False)
    zero=tokenizer.encode('0')[-1];special=set(tokenizer.all_special_ids);regular=[]
    for i in range(len(tokenizer)):
        if i in special:continue
        after=tokenizer.decode([zero,i])[1:]
        regular.append((i,after,len(after)>len(tokenizer.decode([i]))))
    data=TokenEnforcerTokenizerData(regular,lambda ids:tokenizer.decode(ids).rstrip('�'),tokenizer.eos_token_id,False,len(tokenizer))
    data=strict_json_tokens(data)
    schema={'type':'object','properties':{'source_quote':{'type':'string','minLength':4,'maxLength':1200},
        'current_topic':{'type':'string'}},'required':['source_quote','current_topic'],'additionalProperties':False}
    value={'source_quote':'Cổ đông phổ thông có quyền gì?\nDòng hai có tab\tđược mã hóa đúng.',
           'current_topic':'Quyền của cổ đông tại công ty cổ phần'}
    text=json.dumps(value,ensure_ascii=False,separators=(',',':'))
    prefix=[zero];offset=0;generated=[]
    enforce=TokenEnforcer(data,strict_json_parser(schema,data))
    # Constrained decoding can require a different punctuation segmentation than
    # greedy encode(), e.g. separate closing quote/comma tokens. Find a legal path.
    while offset<len(text):
        allowed=set(enforce.get_allowed_tokens(prefix).allowed_tokens)
        node=data.tokenizer_tree.root;best=None
        for end in range(offset,len(text)):
            if text[end] not in node.children:break
            node=node.children[text[end]]
            choices=[token for token in node.tokens if token in allowed]
            if choices:best=(choices[0],end+1)
        if best is None:raise AssertionError('No valid JSON token path at character '+str(offset))
        token,offset=best;prefix.append(token);generated.append(token)
    if tokenizer.eos_token_id not in enforce.get_allowed_tokens(prefix).allowed_tokens:
        raise AssertionError('Complete JSON cannot terminate')
    assert tokenizer.decode(generated)==text
    print(json.dumps({'passed':True,'real_qwen_tokenizer':True,'valid_vietnamese_json_tokens':len(generated),
                     'escaped_controls_preserved':True,'model_inference_executed':False}))
