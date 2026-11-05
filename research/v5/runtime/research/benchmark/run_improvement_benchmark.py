"""Bounded post-hoc development experiment; never edits frozen data or old runs."""
import argparse
import csv
import hashlib
import json
import os
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from audit_development_errors import HERE, ROOT, OUT as AUDIT_OUT, load_inputs
from bm25_baseline import BM25Index, record_text
from run_llm_benchmark import PROVIDERS, answer_schema, call_openai, call_anthropic, cost, official_entry

OUT = AUDIT_OUT / 'api_run'
CONDITIONS = ['excerpts_full_v2', 'rkm_full_v2', 'excerpts_bm25_20_v2', 'rkm_bm25_20_v2']
POLICY = """You produce a source-linked regulatory audit proposal, not authorization to operate and not a legal compliance verdict.
Use only the supplied records and facts. Read all candidate records before selecting.
Select directly responsive requirements, including separately represented documentation duties and necessary directly referenced prerequisites. Do not add merely related general duties, duplicate parent summaries of selected specific duties, contractor duties for the employer's own employees, or duties whose factual trigger is absent.
Preserve applicable exceptions. A record may be relevant to evaluating an exception even when it imposes no duty in this case. Do not infer that a condition is satisfied merely because it is not mentioned.
Decision is the ability to provide the requested regulatory guidance:
- answer: the supplied facts establish the applicable rule or procedure, which can be explained with explicit conditions. This is NOT a statement that an action is safe, authorized, or already compliant. Missing execution evidence does not by itself prevent explaining a determinate conditional rule.
- need_more_information: a missing material applicability predicate prevents determining which rule or branch governs. Identify the missing facts. Still list the candidate rule that makes those facts material.
- human_escalation: contradictory facts or an unresolved technical/legal classification require qualified judgment to resolve. Safety-critical subject matter alone is not sufficient to select this category; never authorize an unsafe action.
Operational labels refer to the selected records and scenario, not every item in the context. If reviewed operational fields are supplied, use the applicable records' labels as the primary vocabulary mapping, supplementing only where the scenario clearly requires it. Labels are indexing aids, not authoritative legal interpretations. For excerpt-only records infer labels from their text.
Return exact record IDs and exact source_clause citation strings for the selected records. Include every selected record's citation, without adding unrelated citations. Explain uncertainty in the rationale and missing-information field. Output only the required JSON object.
"""


def compact_entry(r):
    p = r['provenance']
    return json.dumps(dict(id=r['id'], source_clause=p['source_clause'],
        source_text_excerpt=p['source_text_excerpt'], requirement_text=r['requirement_text'],
        workflow_trigger=r['workflow_trigger'], audit_evidence_type=r['audit_evidence_type'],
        applicability=r['applicability'], requirement_type=r['requirement_type']), ensure_ascii=False)


def build_context(condition, records, ranking):
    by_id = {r['id']: r for r in records}
    ids = ranking[:20] if 'bm25_20' in condition else sorted(by_id)
    formatter = compact_entry if condition.startswith('rkm_') else official_entry
    return '\n\n'.join(formatter(by_id[i]) for i in ids), ids


def build_prompt(case, context):
    # Explicit whitelist: gold, ID, author, rationale and split never enter model input.
    return (POLICY + '\nScenario:\n' + case['scenario_text'] + '\nOrganization context:\n'
        + case['organization_context'] + '\nTasks:\n' + case['task_types'] + '\nRecords:\n' + context)


def validate(answer, ids):
    schema = answer_schema(sorted(ids))
    if set(answer) != set(schema['required']):
        raise ValueError('Missing or extra answer fields')
    for field, prop in schema['properties'].items():
        value = answer[field]
        if prop['type'] == 'array':
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                raise ValueError('Non-string array: ' + field)
            allowed = prop['items'].get('enum')
            if allowed and any(x not in allowed for x in value):
                raise ValueError('Out-of-vocabulary: ' + field)
        elif not isinstance(value, str) or ('enum' in prop and value not in prop['enum']):
            raise ValueError('Invalid string: ' + field)
    if not set(answer['predicted_requirement_ids']) <= set(ids):
        raise ValueError('Prediction outside supplied candidates')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--providers', nargs='+', choices=list(PROVIDERS), default=list(PROVIDERS))
    parser.add_argument('--conditions', nargs='+', choices=CONDITIONS, default=CONDITIONS)
    parser.add_argument('--budget-per-provider', type=float, default=3.5)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    dataset, scenario_file, records, cases = load_inputs()
    ranking_index = BM25Index([(r['id'], record_text(r, ['requirement_text', 'source_text_excerpt'])) for r in records], 1.5, .75)
    rankings = {s['scenario_id']: [x['id'] for x in ranking_index.search(s['scenario_text']+'\n'+s['organization_context'], len(records))] for s in cases}
    jobs = []
    for condition in args.conditions:
        for case in cases[:args.limit] if args.limit else cases:
            context, ids = build_context(condition, records, rankings[case['scenario_id']])
            prompt = build_prompt(case, context)
            jobs.append((condition, case['scenario_id'], prompt, ids))
    manifest = dict(status='POST_HOC_DEVELOPMENT_TUNING_NOT_INDEPENDENT_CONFIRMATION',
        n=24, dataset='v1.2.0', dataset_sha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),
        scenario_sha256=hashlib.sha256(scenario_file.read_bytes()).hexdigest(),
        policy_sha256=hashlib.sha256(POLICY.encode()).hexdigest(),
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        conditions=CONDITIONS, models=PROVIDERS, reasoning_effort='low', max_output_tokens=2000,
        matched_controls='Identical decision/selection policy and candidate IDs within each excerpt/RKM pair. Representation and input length differ.',
        budget_per_provider_usd=args.budget_per_provider,
        cost_note='Uses legacy recorded rates for these exact models; estimates, not billing receipts. Reservation uses UTF-8 bytes plus schema as conservative token bound. Failed calls reserved in full; no automatic retries.',
        gold_changed=False, outcomes='Every attempt retained, including regressions. No scenario-specific prompt rules or gold input.')
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'experiment_manifest.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8')) != manifest:
        raise SystemExit('Manifest mismatch; use a new output directory for a changed experiment')
    path.write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(execute=args.execute, jobs_per_provider=len(jobs), budget_per_provider=args.budget_per_provider,
        prompt_bytes_range=[min(len(x[2].encode()) for x in jobs), max(len(x[2].encode()) for x in jobs)])), flush=True)
    if not args.execute:
        return

    def run_provider(provider):
        total = 0.0
        for old in (OUT / provider).glob('*/*.json'):
            r = json.loads(old.read_text(encoding='utf-8'))
            total += r.get('budget_charge_usd', 0)
        for condition, sid, prompt, ids in jobs:
            dest = OUT / provider / condition / (sid+'.json')
            fingerprint = hashlib.sha256(prompt.encode()).hexdigest()
            if dest.exists():
                saved = json.loads(dest.read_text(encoding='utf-8'))
                if saved['prompt_sha256'] != fingerprint:
                    raise ValueError('Resume prompt mismatch')
                if saved['status'] != 'ok':
                    print(provider, 'STOP: prior unsuccessful call retained', flush=True)
                    return
                continue
            schema = answer_schema(sorted(ids))
            reserve = cost(provider, len(prompt.encode()) + len(json.dumps(schema).encode()) + 4000, 2000)
            if total + reserve > args.budget_per_provider:
                print(provider, 'STOP budget guard', round(total,4), flush=True)
                return
            result = dict(provider=provider, model=PROVIDERS[provider]['model'], system=condition,
                scenario_id=sid, prompt_sha256=fingerprint, candidate_ids=ids, status='error',
                budget_charge_usd=reserve, estimated_cost_usd=None, attempts=1)
            started = time.time()
            try:
                caller = call_openai if provider=='openai' else call_anthropic
                raw, answer, it, ot, request_bytes = caller(prompt, schema, PROVIDERS[provider]['model'])
                # Persist valid raw responses even if downstream validation fails.
                result.update(raw_response=raw, answer=answer, input_tokens=it, output_tokens=ot,
                    request_bytes=request_bytes, estimated_cost_usd=cost(provider,it,ot),
                    budget_charge_usd=cost(provider,it,ot))
                validate(answer, ids)
                result['status'] = 'ok'
            except Exception as exc:
                message = str(exc)
                if isinstance(exc, urllib.error.HTTPError):
                    message += ' ' + exc.read().decode('utf-8','replace')[:1500]
                for key in ['OPENAI_API_KEY','ANTHROPIC_API_KEY']:
                    secret = os.environ.get(key)
                    if secret:
                        message = message.replace(secret, '[REDACTED]')
                result['error'] = type(exc).__name__+': '+message
            result['elapsed_seconds'] = time.time()-started
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
            total += result['budget_charge_usd']
            print(provider, condition, sid, result['status'], '$'+str(round(total,4)), result.get('error','')[:180], flush=True)
            if result['status'] != 'ok':
                return
    with ThreadPoolExecutor(max_workers=len(args.providers)) as pool:
        list(pool.map(run_provider,args.providers))


if __name__ == '__main__':
    main()
