"""Pinned multilingual NLI on CPU. Never silently truncate a cited premise."""
import json
import re
from pathlib import Path
import numpy as np
from .cpu_dense import hash_file
from .domains import fold

MODEL_ID = 'MoritzLaurer/mDeBERTa-v3-base-mnli-xnli'
REVISION = '8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c'
MODEL_FILE = 'onnx/model_quantized.onnx'
MODEL_FILES={MODEL_FILE,'onnx/model.onnx'}
LABELS = {'entailment', 'neutral', 'contradiction'}


class CpuNliAuditor:
    def __init__(self, config):
        root = Path(config['model_path']).resolve()
        manifest_path = root / 'artifact_manifest.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        model_file=manifest.get('model_file')
        if (hash_file(manifest_path) != config.get('artifact_sha256') or manifest.get('model_id') != MODEL_ID
                or manifest.get('revision') != REVISION or model_file not in MODEL_FILES):
            raise ValueError('Unpinned or incompatible NLI artifact')
        files = {entry['name']: entry for entry in manifest['files']}
        if not {'config.json', 'tokenizer.json', model_file} <= files.keys():
            raise ValueError('Incomplete NLI artifact')
        for entry in files.values():
            path = (root / entry['name']).resolve()
            if not path.is_relative_to(root) or hash_file(path) != entry['sha256']:
                raise ValueError('NLI file hash mismatch')
        labels = json.loads((root / 'config.json').read_text(encoding='utf-8'))['id2label']
        if set(labels.values()) != LABELS or set(labels) != {'0', '1', '2'} or labels != manifest['id2label']:
            raise ValueError('NLI label mapping mismatch')
        self.labels = [labels[str(i)] for i in range(3)]
        self.max_tokens = config.get('max_tokens', 384)
        self.max_claim_tokens = config.get('max_claim_tokens', 160)
        self.max_windows = config.get('max_windows', 8)
        self.overlap = config.get('overlap_tokens', 32)
        if not 128 <= self.max_tokens <= 512 or not 16 <= self.max_claim_tokens < self.max_tokens - 40:
            raise ValueError('Invalid NLI token budget')
        if not 1 <= self.max_windows <= 16 or not 0 <= self.overlap <= 64:
            raise ValueError('Invalid NLI window budget')
        self.entailment_threshold = config.get('entailment_threshold', .8)
        self.contradiction_threshold = config.get('contradiction_threshold', .8)
        if (config.get('policy','advisory') not in {'advisory','enforce'}
                or not .5 <= self.entailment_threshold <= 1 or not .5 <= self.contradiction_threshold <= 1):
            raise ValueError('Invalid NLI policy or threshold')
        from tokenizers import Tokenizer
        import onnxruntime as ort
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        settings = ort.SessionOptions()
        settings.intra_op_num_threads = config.get('threads', 4)
        settings.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(root / model_file), settings, providers=['CPUExecutionProvider'])
        self.inputs = [i.name for i in self.session.get_inputs()]
        if set(self.inputs) - {'input_ids', 'attention_mask', 'token_type_ids'}:
            raise ValueError('Unsupported NLI graph inputs')
        self.manifest = manifest

    @staticmethod
    def unknown(reason):
        return {'label': 'unverified', 'confidence': 0., 'reason': reason, 'evaluated_pairs': 0}

    def _pairs(self, premise, claim):
        if not premise.strip() or not claim.strip():
            return [], 'empty_input'
        h = self.tokenizer.encode(claim, add_special_tokens=False)
        if len(h.ids) > self.max_claim_tokens:
            return [], 'claim_too_long'
        p = self.tokenizer.encode(premise, add_special_tokens=False)
        budget = self.max_tokens - len(h.ids) - 12
        if budget <= self.overlap:
            return [], 'claim_too_long'
        pairs = []
        start = 0
        while start < len(p.ids):
            end = min(len(p.ids), start + budget)
            text = premise[p.offsets[start][0]:p.offsets[end - 1][1]]
            pair = self.tokenizer.encode(text, claim)
            if len(pair.ids) > self.max_tokens:
                return [], 'pair_token_budget_exceeded'
            pairs.append(pair)
            if end == len(p.ids):
                break
            start = end - self.overlap
        return pairs, None

    @staticmethod
    def conditional_view(premise,claim):
        """Keep opposing 'if X then Y' branches from supporting the wrong X.

        Only exact textual conditions (ignoring punctuation and 'việc') align.
        Pronouns and paraphrases are unresolved, never guessed. Source strings
        are selected verbatim, including the trailing exception in that sentence.
        This is a conservative textual guard, not a legal applicability rule.
        """
        pattern=r'\bnếu\s+([^;\n]+?)\s+thì\s+([^;\n]+)'
        groups=[list(re.finditer(pattern,part,re.I)) for part in premise.split('\n\n')]
        groups=[branches for branches in groups if len(branches)>=2]
        if not groups or not re.search(r'\bnếu\b',claim,re.I):return premise,None,False
        hypothesis=re.search(pattern,claim,re.I)
        if hypothesis is None:return premise,'conditional_subject_unresolved',False
        def key(text):
            return re.sub(r'\s+',' ',re.sub(r'\bviec\b','',re.sub(r'[^\w\s]',' ',fold(text)))).strip()
        matches=[(b,branches) for branches in groups for b in branches if key(b.group(1))==key(hypothesis.group(1))]
        if len(matches)!=1:return premise,'conditional_subject_unresolved',False
        branch,branches=matches[0]
        selected=branch.group(0)
        if 'trừ' not in selected.casefold():
            # A terminal exception belongs to the compound source sentence.
            last=branches[-1].group(0)
            exception=re.search(r'\btrừ\s+[^.;\n]+[.]?\s*$',last,re.I)
            if exception:selected=selected+'; '+exception.group(0)
        return selected,None,True

    def predict(self, premise, claim):
        return self.predict_with_budget(premise, claim, self.max_windows)

    def predict_with_budget(self, premise, claim, remaining_pairs):
        premise,condition_reason,aligned=self.conditional_view(premise,claim)
        if condition_reason:return self.unknown(condition_reason)
        source_exceptions=re.findall(r'\btrừ\s+[^;\n]+',premise,re.I)
        claim_exceptions=re.findall(r'\btrừ\s+[^;\n]+',claim,re.I)
        def exception_key(text):
            text=re.sub(r'[^\w\s]',' ',fold(text))
            for phrase in ['tru','truong hop','quy dinh','tai','cua luat nay']:
                text=re.sub(r'\b'+phrase+r'\b',' ',text)
            return re.sub(r'\s+',' ',text).strip()
        if claim_exceptions and any(not any(exception_key(c)==exception_key(s) for s in source_exceptions) for c in claim_exceptions):
            return self.unknown('exception_not_preserved')
        universal=re.search(r'\b(?:khong qua|toi da|luon|bat ky|trong moi)\b',fold(claim))
        if source_exceptions and not claim_exceptions and (aligned or universal):
            return self.unknown('exception_omitted')
        pairs, reason = self._pairs(premise, claim)
        if reason:
            return self.unknown(reason)
        if not pairs or len(pairs) > min(self.max_windows, remaining_pairs):
            return self.unknown('source_window_budget_exceeded')
        probabilities = []
        for pair in pairs:
            values = {'input_ids': pair.ids, 'attention_mask': pair.attention_mask, 'token_type_ids': pair.type_ids}
            feeds = {name: np.asarray([values[name]], dtype=np.int64) for name in self.inputs}
            logits = np.asarray(self.session.run(None, feeds)[0], dtype=np.float64).reshape(-1)
            if logits.shape != (3,) or not np.isfinite(logits).all():
                raise ValueError('Invalid NLI logits')
            scores = np.exp(logits - np.max(logits))
            scores /= scores.sum()
            probabilities.append(dict(zip(self.labels, map(float, scores))))
        contradiction = max(probabilities, key=lambda s: s['contradiction'])
        supported = max(probabilities, key=lambda s: s['entailment'])
        chosen = contradiction if contradiction['contradiction'] >= self.contradiction_threshold else supported
        label = max(chosen, key=chosen.get)
        return {'label': label, 'confidence': chosen[label], 'scores': chosen,
                'evaluated_pairs': len(pairs), 'context_coverage': 'matched_conditional_branch' if aligned else 'complete',
                'model_id': MODEL_ID}
