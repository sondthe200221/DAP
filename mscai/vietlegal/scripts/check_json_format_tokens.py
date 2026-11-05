"""Reproduce the raw-tab grammar failure and verify escaped Unicode JSON remains possible."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'deploy/hf-zerogpu'))
from format_tokens import strict_json_tokens,strict_json_parser
from lmformatenforcer import TokenEnforcerTokenizerData,TokenEnforcer,JsonSchemaParser

if __name__=='__main__':
    pieces=['"','Hồ sơ','\t','\n','\\t','\\n',' ', 'Cổ đông']
    regular=[(i,text,True) for i,text in enumerate(pieces)]
    data=TokenEnforcerTokenizerData(regular,lambda ids:''.join(pieces[i] for i in ids if i<len(pieces)),99,False,100)
    fixed=strict_json_tokens(data)
    enforce=TokenEnforcer(fixed,strict_json_parser({'type':'string'},fixed))
    initial=enforce.get_allowed_tokens([88]).allowed_tokens
    assert 0 in initial and 99 not in initial
    allowed=enforce.get_allowed_tokens([88,0]).allowed_tokens
    assert 2 not in allowed and 3 not in allowed and 99 not in allowed
    assert 1 in allowed and 7 in allowed and 4 in allowed and 5 in allowed
    after_text=enforce.get_allowed_tokens([88,0,1]).allowed_tokens
    assert 0 in after_text and 99 not in after_text
    after_quote=enforce.get_allowed_tokens([88,0,1,0]).allowed_tokens
    assert 99 in after_quote
    print('PASS: raw controls blocked; Vietnamese text/escaped controls valid; EOS only after closing quote')
