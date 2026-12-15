import math
import subprocess
import sys
from pathlib import Path
import pytest
from eval.metrics import ndcg_at_k, precision_at_k, recall_at_k
from eval.pool import load_split, pool_rankings, topup_pool

def test_metrics_hand_calculated():
    labels={'a':3,'b':2,'c':1,'d':0,'e':2}
    ranking=['b','d','a','c']
    dcg=3+7/math.log2(4)+1/math.log2(5)
    ideal=7+3/math.log2(3)+3/math.log2(4)+1/math.log2(5)
    assert ndcg_at_k(ranking,labels,10)==pytest.approx(dcg/ideal)
    assert precision_at_k(ranking,labels,2)==pytest.approx(1/2)
    assert recall_at_k(ranking,labels,2)==pytest.approx(1/3)
    assert precision_at_k(ranking,labels,5)==pytest.approx(2/5)

def test_empty_relevance():
    assert ndcg_at_k(['a'],{},10)==0
    assert recall_at_k(['a'],{},10)==0

def test_locked_api_and_cli():
    with pytest.raises(PermissionError,match='--unlock-test'): load_split('test')
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('run.py')),'--split','test'],capture_output=True,text=True)
    assert p.returncode!=0 and '--unlock-test' in p.stderr
    profiles,_,_=load_split('test',True)
    assert len(profiles)==20

def test_pool():
    assert pool_rankings([['b','a'],['a','c']],2)==['a','b','c']
    assert topup_pool(['a'],['a','c'],2)==['c']
