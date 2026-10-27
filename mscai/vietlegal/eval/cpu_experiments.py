"""Construct explicit experiment baselines independently of the deployed default profile."""
from copy import deepcopy
from vietlegal.api import load_snapshot
from vietlegal.pipeline import Pipeline


def baseline_engine():
 records,config,manifest=load_snapshot();config=deepcopy(config)
 config['retrieval']['mode']='bm25'
 config['retrieval'].setdefault('cpu_reranker',{})['enabled']=False
 return Pipeline(records,config,manifest=manifest)
