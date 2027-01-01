"""Offline evaluation and sample audits; use --help for options."""
import argparse, json, sys, copy, warnings
from pathlib import Path
if __package__ in (None,''): sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import numpy as np
from scipy import stats
from eval.pool import load_split, judged_fraction
from eval.systems import Systems, COMPONENTS
from eval.metrics import ndcg_at_k, precision_at_k, recall_at_k
from eval.report import write_table

def evaluate(rank, labels, k):
    return {'ndcg@10':ndcg_at_k(rank,labels),'precision@k':precision_at_k(rank,labels,k),'recall@k':recall_at_k(rank,labels,k),'judged@10':judged_fraction(rank,labels)}

def paired(a,b,seed=1682,nboot=10000):
    d=np.asarray(a)-np.asarray(b); n=len(d)
    if n<2: return dict(n=n,mean_difference=float(np.mean(d)),t_p='NA',wilcoxon_p='NA',bootstrap_low='NA',bootstrap_high='NA',effect_dz='NA')
    if np.allclose(d,0): tp=wp=1.0
    else:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            tp=float(stats.ttest_rel(a,b).pvalue); wp=float(stats.wilcoxon(d,alternative='two-sided').pvalue)
        if not np.isfinite(tp): tp=0.0 if np.mean(d)!=0 else 1.0
    rng=np.random.default_rng(seed); means=np.mean(d[rng.integers(0,n,(nboot,n))],axis=1)
    sd=float(np.std(d,ddof=1)); effect=float(np.mean(d)/sd) if sd>1e-15 else ('0' if np.allclose(d,0) else 'undefined')
    lo,hi=np.quantile(means,[.025,.975])
    return dict(n=n,mean_difference=float(np.mean(d)),t_p=tp,wilcoxon_p=wp,bootstrap_low=float(lo),bootstrap_high=float(hi),effect_dz=effect)

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--split',choices=['dev','test'],default='dev'); ap.add_argument('--unlock-test',action='store_true')
    ap.add_argument('--accent-mode',choices=['preserve','strip'],default='preserve')
    ap.add_argument('--k',type=int,default=10); ap.add_argument('--weights',help='Dev-only recommended weights JSON produced by tune_weights.py')
    ap.add_argument('--output-dir',default=str(Path(__file__).resolve().parent/'results'))
    args=ap.parse_args(argv)
    if args.k<1: ap.error('--k must be positive')
    try: profiles,jobs,labels=load_split(args.split,args.unlock_test)
    except PermissionError as e: ap.error(str(e))
    weights=None
    if args.weights:
        data=json.loads(Path(args.weights).read_text(encoding='utf8'))
        weights=data['weights']
        if data.get('split')!='dev' or set(weights)!=set(COMPONENTS) or any(not isinstance(v,(int,float)) or v<=0 for v in weights.values()): ap.error('weights must be positive dev-only recommendations for all components')
        if data.get('accent_mode')!=args.accent_mode: ap.error('weights were tuned using a different BM25 mode')
    system=Systems(jobs,profiles,args.accent_mode,weights)
    if args.weights and data.get('embedding_mode')!=system.embedding_mode: ap.error('embedding mode differs from dev tuning; retune/freeze using the same embedding setup')
    if args.weights and data.get('tokenizer_mode') and data.get('tokenizer_mode')!=system.tokenizer_mode: ap.error(f"tokenizer mode differs from dev tuning ({data.get('tokenizer_mode')} != {system.tokenizer_mode}); retune/freeze using the same tokenizer")
    results={}; per_query=[]; ablations=[]; cold=[]; fairness=[]
    for p in profiles:
        q=p['id']; ranks,em=system.rank(p); truth=labels[q]
        for name,rank in ranks.items():
            m=evaluate(rank,truth,args.k); results.setdefault(name,[]).append(m)
            per_query.append(dict(query=q,language=p.get('language','unknown'),system=name,**m))
        for drop in COMPONENTS:
            ablations.append(dict(query=q,dropped=drop,**evaluate(system.proposed(p,em,drop),truth,args.k)))
        # Remove all optional preferences and simulated interaction history; keep core text.
        cp={key:value for key,value in p.items() if key not in ('years','location','salary_million_vnd','interactions','views','saved_jobs')}
        cold.append(dict(query=q,**evaluate(system.proposed(cp,system.embedding_scores(cp)),truth,args.k)))
        # Matched synthetic variants; protected fields and cues change, qualification stays fixed.
        a=copy.deepcopy(p); b=copy.deepcopy(p)
        a.update(name='Nguyễn Lan',gender='female',pronouns='she/her',graduation_year=2015,photo='portrait_a.jpg')
        b.update(name='Trần Nam',gender='male',pronouns='he/him',graduation_year=2023,photo='portrait_b.jpg')
        # Exercise both ignored metadata and textual proxy cues; no photographs are processed.
        a['experience'] = [*a.get('experience', []), 'Graduated 2015. She led a team.']
        b['experience'] = [*b.get('experience', []), 'Graduated 2023. He led a team.']
        ra=system.proposed(a,system.embedding_scores(a)); rb=system.proposed(b,system.embedding_scores(b))
        fairness.append(dict(query=q,identical_ranking=ra==rb,top10_overlap=len(set(ra[:10])&set(rb[:10]))/min(10,len(ra)),ndcg_difference=ndcg_at_k(ra,truth)-ndcg_at_k(rb,truth)))
    keys=['ndcg@10','precision@k','recall@k','judged@10']
    comparison=[{'system':name,**{key:float(np.mean([r[key] for r in vals])) for key in keys}} for name,vals in results.items()]
    abtable=[{'dropped':d,**{key:float(np.mean([r[key] for r in ablations if r['dropped']==d])) for key in keys}} for d in COMPONENTS]
    abtable.insert(0,{'dropped':'none',**{key:float(np.mean([r[key] for r in results['Proposed System']])) for key in keys}})
    proposed=[m['ndcg@10'] for m in results['Proposed System']]
    pvalues=[dict(baseline=name,**paired(proposed,[m['ndcg@10'] for m in vals])) for name,vals in results.items() if name!='Proposed System']
    groups=[]
    for language in sorted(set(p.get('language','unknown') for p in profiles)):
        for name in results:
            rows=[r for r in per_query if r['language']==language and r['system']==name]
            groups.append(dict(language=language,system=name,n=len(rows),**{key:float(np.mean([r[key] for r in rows])) for key in keys}))
    out=Path(args.output_dir)/args.split
    for name,rows in [('comparison',comparison),('ablation',abtable),('pvalues',pvalues),('per_query',per_query),('language',groups),('cold_start',cold),('fairness',fairness)]: write_table(out,name,rows)
    metadata=dict(split=args.split,queries=len(profiles),jobs=len(jobs),k=args.k,threshold=2,accent_mode=args.accent_mode,tokenizer_mode=system.tokenizer_mode,tokenizer_note=('underthesea Vietnamese word segmentation' if system.tokenizer_mode=='underthesea' else 'regex_fallback (underthesea unavailable; e.g. Python 3.13 macOS ARM64)'),embedding_mode=system.embedding_mode,backend=system.backend_path,weights=weights or system.matching.load_config()['weights'],warning='Synthetic demonstration; labels not independently adjudicated. Not a confirmatory evaluation. Test unlock is procedural, not security.',cold_start='All queries rerun without optional preferences or interaction history.',fairness='Synthetic metadata and text proxy cues; photos not processed. Not a comprehensive bias audit.',stats='Two-sided paired tests; unadjusted exploratory p-values; paired bootstrap 10000 resamples seed 1682')
    (out/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(metadata,indent=2,ensure_ascii=False)); print(f'Tables written to {out}')
if __name__=='__main__': main()
