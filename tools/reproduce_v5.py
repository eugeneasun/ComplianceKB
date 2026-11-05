"""Rescore96 retained v5 answers. Never calls an API."""
import csv,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];V5=ROOT/'research/v5'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def parts(s):return {v for v in s.split('|') if v}
def f1(g,p):
    g,p=set(g),set(p)
    return 2*len(g&p)/(len(g)+len(p)) if g or p else 1.
def main():
    cases={r['scenario_id']:r for r in csv.DictReader((V5/'scenarios.csv').open(encoding='utf-8-sig'))}
    summaries=list(csv.DictReader((V5/'results/summary.csv').open(encoding='utf-8-sig')));diffs={};count=0
    for s in summaries:
        provider,system=s['provider'],s['system'];rows=[]
        for sid,c in sorted(cases.items()):
            r=read(V5/'outputs'/provider/system/(sid+'.json'));assert r['status']=='ok';a=r['answer'];count+=1
            if system=='rkm_scoped_v5':assert r['candidate_ids']==read(V5/'outputs'/provider/'source_scoped_v5'/(sid+'.json'))['candidate_ids']
            row={m:f1(parts(c[g]),a[p]) for m,g,p in [('requirements_f1','gold_requirement_ids','predicted_requirement_ids'),('triggers_f1','gold_trigger_labels','predicted_trigger_labels'),('evidence_f1','gold_evidence_labels','predicted_evidence_labels'),('citations_f1','gold_citations','predicted_citations')]}
            row['decision_accuracy']=float(c['gold_decision']==a['predicted_decision']);rows.append(row)
        assert len(rows)==24
        for m in rows[0]:assert math.isclose(sum(r[m] for r in rows)/24,float(s[m]),abs_tol=1e-12),(provider,system,m)
        diffs[provider,system]=rows
    assert count==96
    paired=read(V5/'results/paired.json')
    try:import numpy as np
    except ImportError:np=None
    for r in paired:
        provider,m=r['provider'],r['metric'];values=[a[m]-b[m] for a,b in zip(diffs[provider,'rkm_scoped_v5'],diffs[provider,'source_scoped_v5'])]
        assert math.isclose(sum(values)/24,r['difference'],abs_tol=1e-12)
        if np is not None:
            a=np.array(values);rng=np.random.default_rng(20261103);ci=np.quantile(a[rng.integers(0,24,size=(10000,24))].mean(axis=1),[.025,.975])
            assert np.allclose(ci,[r['lower'],r['upper']],atol=1e-12)
    print('PASS:96 answers, four matched summaries and10 paired differences; zero API calls.')
    print('PASS: bootstrap endpoints reproduced.' if np is not None else 'NumPy absent: optional exact interval recomputation skipped; saved endpoints retained.')
if __name__=='__main__':main()
