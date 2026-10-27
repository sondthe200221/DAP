"""Pinned multilingual MiniLM cross-encoder, local INT8 ONNX on CPU only."""
import json
from pathlib import Path
import numpy as np
from .cpu_dense import hash_file
from .domains import fold

MODEL_ID='cross-encoder/mmarco-mMiniLMv2-L12-H384-v1'
REVISION='1427fd652930e4ba29e8149678df786c240d8825'
MODEL_FILE='onnx/model_quint8_avx2.onnx'
BACKEND_ALIAS='vietlegal/mmarco-minilm-int8'


class CpuCrossEncoder:
    def __init__(self,config):
        root=Path(config['model_path']);manifest_path=root/'artifact_manifest.json'
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        if (manifest.get('model_id')!=MODEL_ID or manifest.get('revision')!=REVISION
                or manifest.get('model_file')!=MODEL_FILE
                or hash_file(manifest_path)!=config.get('artifact_sha256')):
            raise ValueError('Unpinned or mismatched CPU reranker artifact')
        for entry in manifest['files']:
            path=root/entry['name']
            if not path.resolve().is_relative_to(root.resolve()) or hash_file(path)!=entry['sha256']:
                raise ValueError('CPU reranker file hash mismatch')
        from fastembed.common.model_description import ModelSource
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        if not any(m['model'].lower()==BACKEND_ALIAS for m in TextCrossEncoder.list_supported_models()):
            TextCrossEncoder.add_custom_model(model=BACKEND_ALIAS,sources=ModelSource(hf=MODEL_ID),
                model_file=MODEL_FILE,license='apache-2.0',description='Pinned multilingual MiniLM INT8 reranker')
        self.model=TextCrossEncoder(model_name=BACKEND_ALIAS,specific_model_path=str(root),local_files_only=True,
                                  providers=['CPUExecutionProvider'],threads=config.get('threads',4))
        self.model.model.tokenizer.enable_truncation(max_length=config.get('max_tokens',384))
        self.candidate_k=config.get('candidate_k',30)
        self.accented_only=config.get('accented_only',True)
        if not 5<=self.candidate_k<=60:raise ValueError('CPU reranker candidate count must be 5..60')

    def applies(self,question):
        return not self.accented_only or question.casefold()!=fold(question)

    def rerank(self,question,rows,texts):
        if not rows:return []
        if len(rows)!=len(texts):raise ValueError('Reranker inputs do not match candidates')
        try:
            scores=list(self.model.rerank(question,texts,batch_size=4))
            if len(scores)!=len(rows) or not np.isfinite(scores).all():raise ValueError('Invalid reranker scores')
            ranked=[{**row,'rerank_score':float(score),'rerank_model':MODEL_ID,'rerank_status':'applied',
                     'retrieval_source':row.get('retrieval_source','')+'+cpu_rerank'} for row,score in zip(rows,scores)]
            return sorted(ranked,key=lambda r:(-r['rerank_score'],r['id']))
        except Exception as error:
            # ONNX bindings use backend-specific exception classes.
            return [{**row,'rerank_status':'fallback','rerank_error_type':type(error).__name__} for row in rows]
