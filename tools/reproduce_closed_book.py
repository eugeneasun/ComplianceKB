"""Recompute the closed-book/v5 comparison, zero API calls."""
import csv,json,math,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def f1(g,p):
    g,p=set(g),set(p)
    return 2*len(g&p)/(len(g)+len(p)) if g or p else 1.
def parts(v):return {s for s in v.split('|') if s}
def clauses(value):
    found=[]
    for s in value:
        text=str(s).lower().replace(' ','').replace('\u00a0','')
        matches=re.findall(r'(?:1910|1904)\.\d+(?:\([a-z0-9]+\))*',text)
        found.extend(matches if matches else ['UNPARSED:'+text])
    return set(found)

def compatible(a,b):return a==b or (not a.startswith('UNPARSED:') and not b.startswith('UNPARSED:') and (a.startswith(b+'(') or b.startswith(a+'(')))

def family_f1(g,p):
    gold=sorted(g);pred=sorted(p);matched={}
    def visit(i,seen):
        for j,v in enumerate(pred):
            if j not in seen and compatible(gold[i],v):
                seen.add(j)
                if j not in matched or visit(matched[j],seen):matched[j]=i;return True
        return False
    hits=sum(visit(i,set()) for i in range(len(gold)))
    return 2*hits/(len(gold)+len(pred)) if gold or pred else 1.
def main():
    base=ROOT/'research/closed_book_20261105'
    cases={r['scenario_id']:r for r in csv.DictReader((ROOT/'research/v5/scenarios.csv').open(encoding='utf-8-sig'))}
    saved=[json.loads(line) for line in (base/'results/all_answers.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(saved)==144
    groups={}
    for r in saved:
        a=r['answer'];c=cases[r['scenario_id']];citations=[v['source_clause'] for v in a['selected_requirements']] if r['system']=='closed_book' else a['predicted_citations']
        gold,pred=clauses(c['gold_citations'].split('|')),clauses(citations)
        score=dict(normalized_clause_f1=f1(gold,pred),citation_family_f1=family_f1(gold,pred),triggers_f1=f1(parts(c['gold_trigger_labels']),a['predicted_trigger_labels']),evidence_f1=f1(parts(c['gold_evidence_labels']),a['predicted_evidence_labels']),decision_accuracy=float(c['gold_decision']==a['predicted_decision']))
        groups.setdefault((r['provider'],r['system']),[]).append(score)
    reference=read(base/'results/metrics.json')['summary']
    for s in reference:
        rows=groups[s['provider'],s['system']];assert len(rows)==24
        for m in rows[0]:assert math.isclose(sum(r[m] for r in rows)/24,s[m],abs_tol=1e-12),(s,m)
    print('PASS:144 outputs, six complete conditions, exact citation/family/native-label/decision scores; zero API calls.')
if __name__=='__main__':main()
