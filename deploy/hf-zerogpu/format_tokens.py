"""Conservative output vocabulary for strict JSON; input tokenization is unchanged."""
from lmformatenforcer import TokenEnforcerTokenizerData
from lmformatenforcer import JsonSchemaParser,CharacterLevelParserConfig


def strict_json_parser(schema,data):
    # minLength strings cache their alphabet during parser construction. Setting
    # only TokenEnforcer's later config leaves that cache ASCII-only for Vietnamese.
    return JsonSchemaParser(schema,config=CharacterLevelParserConfig(alphabet=data.tokenizer_alphabet))


def strict_json_tokens(data):
    # LMFE's freetext optimization rejects CR/LF but can admit raw tabs, which are
    # illegal inside JSON strings and may force an early EOS. Excluding C0 output
    # tokens still permits compact JSON, Unicode text, and properly escaped \n/\t.
    regular=[entry for entry in data.regular_tokens
             if entry[1] and all(ord(char)>=32 for char in entry[1])]
    fixed=TokenEnforcerTokenizerData(regular,data.decoder,data.eos_token_id,
                                    data.use_bitmask,data.vocab_size)
    # Byte-level BPE may put a Vietnamese letter only in the middle of a token.
    # Root-token first characters alone are not the full Unicode alphabet.
    fixed.tokenizer_alphabet=''.join(sorted({char for _,text,_ in regular for char in text}))
    return fixed
