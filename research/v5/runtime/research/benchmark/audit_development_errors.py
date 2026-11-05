"""Audit frozen development outputs without changing annotations or predictions."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from bm25_baseline import BM25Index, record_text
from evaluate_benchmark import parse_set, retrieval_scores

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = HERE / 'runs/llm_development_20260927'
OUT = HERE / 'runs/improvement_20261103'


def load_inputs():
    dataset = ROOT / 'data/releases/v1.2.0/all_requirements.json'
    scenarios = HERE / 'scenarios_HUMAN_CONFIRMED_DEVELOPMENT.csv'
    records = json.loads(dataset.read_text(encoding='utf-8'))['requirements']
    with scenarios.open(encoding='utf-8-sig', newline='') as f:
        cases = list(csv.DictReader(f))
    return dataset, scenarios, records, cases


def main():
    dataset, scenario_file, records, cases = load_inputs()
    OUT.mkdir(parents=True, exist_ok=True)
    by_id = {r['id']: r for r in records}
    rankings = {}
    for system in ['bm25', 'dense', 'hybrid']:
        rows = [json.loads(x) for x in (HERE / 'runs/retrieval_provisional' / (system + '_predictions.jsonl')).read_text(encoding='utf-8').splitlines()]
        rankings[system] = {r['scenario_id']: r['ranked_requirement_ids'] for r in rows}
    audit = []
    decisions = []
    for provider in ['openai', 'anthropic']:
        for system in ['raw_full', 'bm25', 'dense', 'hybrid', 'rkm_agent']:
            for case in cases:
                sid = case['scenario_id']
                answer = json.loads((OLD / provider / system / (sid + '.json')).read_text(encoding='utf-8'))['answer']
                gold = parse_set(case['gold_requirement_ids'])
                pred = set(answer['predicted_requirement_ids'])
                candidates = set(by_id) if system == 'raw_full' else set(rankings['hybrid' if system == 'rkm_agent' else system][sid])
                missing_from_kb = gold - set(by_id)
                retrieval_misses = (gold & set(by_id)) - candidates
                selection_misses = (gold & candidates) - pred
                extras = pred - gold
                audit.append(dict(provider=provider, system=system, scenario_id=sid,
                    scenario_text=case['scenario_text'], organization_context=case['organization_context'],
                    gold_ids='|'.join(sorted(gold)), predicted_ids='|'.join(sorted(pred)),
                    missing_from_kb='|'.join(sorted(missing_from_kb)),
                    retrieval_misses='|'.join(sorted(retrieval_misses)),
                    selection_misses='|'.join(sorted(selection_misses)),
                    extra_predictions='|'.join(sorted(extras)),
                    candidate_recall=len(gold & candidates) / len(gold) if gold else 1,
                    gold_decision=case['gold_decision'], predicted_decision=answer['predicted_decision'],
                    decision_correct=answer['predicted_decision'] == case['gold_decision'],
                    rationale=answer.get('rationale', ''),
                    missing_information_or_escalation_reason=answer.get('missing_information_or_escalation_reason', ''),
                    interpretation_review='NOT_ADJUDICATED: extra predictions may expose incomplete gold, not necessarily model error'))
                if answer['predicted_decision'] != case['gold_decision']:
                    decisions.append(audit[-1])
    for name, rows in [('error_audit.csv', audit), ('decision_disagreements.csv', decisions)]:
        with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(audit[0]))
            w.writeheader()
            w.writerows(rows)
    index = BM25Index([(r['id'], record_text(r, ['requirement_text', 'source_text_excerpt'])) for r in records], 1.5, .75)
    sensitivity = []
    ranked = []
    for case in cases:
        query = case['scenario_text'] + '\n' + case['organization_context']
        ids = [r['id'] for r in index.search(query, len(records))]
        ranked.append({'scenario_id': case['scenario_id'], 'ranked_requirement_ids': ids})
        for k in [10, 20, 30, 50, len(records)]:
            recall, mrr, ndcg = retrieval_scores(parse_set(case['gold_requirement_ids']), ids, k)
            sensitivity.append(dict(scenario_id=case['scenario_id'], k=k, recall=recall, mrr=mrr, ndcg=ndcg))
    (OUT / 'bm25_full_rankings.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in ranked), encoding='utf-8')
    summary = dict(status='POST_HOC_DEVELOPMENT_DIAGNOSTIC_NOT_CONFIRMATORY',
        dataset_sha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),
        scenario_sha256=hashlib.sha256(scenario_file.read_bytes()).hexdigest(),
        n=len(cases), decision_distribution=dict(Counter(c['gold_decision'] for c in cases)),
        missing_gold_ids_from_kb=sorted({i for c in cases for i in parse_set(c['gold_requirement_ids']) if i not in by_id}),
        bm25_recall_sensitivity={str(k):sum(r['recall'] for r in sensitivity if r['k']==k)/len(cases) for k in [10,20,30,50,len(records)]},
        condition_diagnostics=[])
    for provider in ['openai', 'anthropic']:
        for system in ['raw_full', 'bm25', 'dense', 'hybrid', 'rkm_agent']:
            rows = [r for r in audit if r['provider']==provider and r['system']==system]
            summary['condition_diagnostics'].append(dict(provider=provider, system=system,
                scenarios_with_retrieval_miss=sum(bool(r['retrieval_misses']) for r in rows),
                scenarios_with_selection_miss=sum(bool(r['selection_misses']) for r in rows),
                scenarios_with_extra_prediction=sum(bool(r['extra_predictions']) for r in rows),
                decision_disagreement_ids=[r['scenario_id'] for r in rows if not r['decision_correct']]))
    (OUT / 'error_audit_summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
    for row in decisions:
        if row['system']=='rkm_agent':
            print('RKM DECISION DISAGREEMENT', row['provider'], row['scenario_id'], row['gold_decision'], row['predicted_decision'], row['rationale'])


if __name__ == '__main__':
    main()
