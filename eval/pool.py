"""Deterministic deduplicated pooling and split-locked fixture loading."""
import json
from pathlib import Path
DATA=Path(__file__).resolve().parent/'data'
def load_split(split='dev', unlock_test=False):
    if split not in ('dev','test'): raise ValueError('split must be dev or test')
    if split=='test' and not unlock_test: raise PermissionError('Test split is locked; pass --unlock-test to evaluate it explicitly.')
    d=json.loads((DATA/f'{split}.json').read_text(encoding='utf8'))
    profiles=d['profiles']; jobs=d['jobs']; labels=d['labels']
    qids={p['id'] for p in profiles}; jids={j['id'] for j in jobs}
    if len(qids)!=len(profiles) or len(jids)!=len(jobs): raise ValueError('Duplicate profile/job ID')
    judgements={q:{} for q in qids}
    for row in labels:
        q,j,g=row['query_id'],row['job_id'],row['grade']
        if q not in qids or j not in jids or j in judgements[q] or not isinstance(g,(int,float)) or not 0<=g<=3: raise ValueError('Invalid judgement')
        judgements[q][j]=g
    return profiles,jobs,judgements

def pool_rankings(rankings, depth=10):
    return sorted({j for rank in rankings for j in rank[:depth]})

def topup_pool(existing, ranking, depth=10):
    return sorted(set(ranking[:depth])-set(existing))

def judged_fraction(ranking, labels, k=10):
    return sum(j in labels for j in ranking[:k])/min(k,len(ranking)) if ranking else 0.0
