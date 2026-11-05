"""Single ZeroGPU worker: Qwen on GPU, original BGE/BM25/MiniLM on CPU."""
import os
from pathlib import Path
import spaces  # Must precede torch: activates ZeroGPU CUDA emulation at startup.
import torch
import gradio as gr
from transformers import AutoTokenizer, AutoModelForCausalLM
from transformers import PreTrainedTokenizerBase
import transformers.tokenization_utils as legacy_tokenizers
# lm-format-enforcer 0.11.x imports the old tokenizer namespace removed in Transformers 5.
# Alias the public base class without replacing the tokenizer or its pinned tokenization recipe.
if not hasattr(legacy_tokenizers, 'PreTrainedTokenizerBase'):
    legacy_tokenizers.PreTrainedTokenizerBase = PreTrainedTokenizerBase
from lmformatenforcer import JsonSchemaParser
from lmformatenforcer.integrations.transformers import (build_transformers_prefix_allowed_tokens_fn,
                                                       build_token_enforcer_tokenizer_data)
from bootstrap import prepare_assets, start_bge
from format_tokens import strict_json_tokens, strict_json_parser

from vietlegal.space_rpc import secret
secret()  # Fail closed before loading/downloading a model.

MODEL = 'Qwen/Qwen2.5-7B-Instruct'
REVISION = 'a09a35458c702b33eeacc393d103063234e8bc28'
tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, trust_remote_code=False)
tokenizer_data = strict_json_tokens(build_token_enforcer_tokenizer_data(tokenizer))
# BF16 fits the documented 48GB ZeroGPU card. CPU peak/Space startup still needs cloud acceptance.
model = AutoModelForCausalLM.from_pretrained(MODEL, revision=REVISION, dtype=torch.bfloat16,
                                            low_cpu_mem_usage=True, trust_remote_code=False).to('cuda').eval()


@spaces.GPU(duration=60)
def gpu_generate(payload):
    messages = payload['messages']
    tokens = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                           return_tensors='pt', return_dict=True).to('cuda')
    length = tokens['input_ids'].shape[-1]
    if length + payload['max_tokens'] + 128 > payload['num_ctx']:
        raise ValueError('Prompt exceeds actual Qwen context budget')
    kwargs = {}
    if payload.get('schema'):
        kwargs['prefix_allowed_tokens_fn'] = build_transformers_prefix_allowed_tokens_fn(
            tokenizer_data, strict_json_parser(payload['schema'],tokenizer_data))
    with torch.inference_mode():
        output = model.generate(**tokens, max_new_tokens=payload['max_tokens'], do_sample=False,
                                pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
                                **kwargs)[0, length:]
    eos = model.generation_config.eos_token_id
    eos = eos if isinstance(eos, list) else [eos]
    ended = bool(output.numel()) and int(output[-1]) in eos
    return {'content': tokenizer.decode(output, skip_special_tokens=True),
            'finish_reason': 'stop' if ended else 'length', 'output_tokens': int(output.numel()),
            'model': MODEL, 'revision': REVISION}


ROOT = Path(__file__).resolve().parent
prepare_assets(ROOT)
os.environ['VIETLEGAL_CONFIG'] = str(ROOT/'config.cloud-free.yaml')
os.environ['VIETLEGAL_EMBEDDING_URL'] = 'http://127.0.0.1:11434'
os.environ.pop('VIETLEGAL_MODEL_URL', None)
os.environ.pop('VIETLEGAL_MODEL_API_KEY', None)
os.environ.pop('VIETLEGAL_EMBEDDING_API_KEY', None)
bge_process = start_bge(ROOT)

from vietlegal.api import load_pipeline
from vietlegal.space_worker import SpaceWorker
worker = SpaceWorker(load_pipeline, gpu_generate)

# This worker keeps durable PG jobs moving only while the Space is awake. It is not an always-on SLA.
import subprocess
import sys
upload_process = subprocess.Popen([sys.executable, 'scripts/upload_worker.py', '--config',
                                   str(ROOT/'config.cloud-free.yaml')], cwd=ROOT)

with gr.Blocks(analytics_enabled=False) as demo:
    gr.Markdown('# VietLegal — dịch vụ xử lý demo\n'
                'Mở giao diện VietLegal trên Render để trao đổi. API yêu cầu chữ ký của backend. '
                'GPU miễn phí có hạn mức và có thể phải chờ.')
    wire = gr.Textbox(visible=False)
    signature = gr.Textbox(visible=False)
    response = gr.JSON(visible=False)
    trigger = gr.Button('Backend RPC', visible=False)
    trigger.click(worker.handle, inputs=[wire, signature], outputs=response, api_name='rpc',
                  concurrency_limit=1)
demo.queue(max_size=8).launch(server_name='0.0.0.0', server_port=7860, show_error=False)
