"""Two-pass, evidence-binding audit lookup; frozen development inputs remain untouched."""
import argparse
import hashlib
import json
import os
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import run_focused_benchmark as base
from run_llm_benchmark import TRIGGERS, EVIDENCE
from resolve_record_outputs import resolve_citations

OUT=base.OUT.parent/'review_v4'
CONDITIONS=['source_review_v4','rkm_review_v4']
MAX_OUTPUT=6000
POLICY="""You are the second-pass reviewer of a focused regulatory lookup. The previous draft is fallible: independently check the entire supplied record inventory and correct both omissions and over-selection.

Return a minimal complete answer to the event actually described, not an exhaustive workplace audit. Use the actor, action, timing and expressly identified regulatory subject to define scope. When the facts identify a particular regulatory program, keep this lookup focused on that program unless another program is explicitly part of the described question. Other legally possible duties may require a separate audit; do not silently turn this lookup into that audit.

For EACH proposed record, check four gates:
1. Does its actor match (employer / contractor employer / employee / representative)?
2. Does the stated event activate this requirement, or is it only background, a future downstream step, or an assumed event?
3. Does the exact source excerpt support the proposed action or applicable exception?
4. Is the record distinct from the other selected records? Keep separately stated action/documentation duties; do not lose a direct duty merely because it is not a new training duty. Prefer the record actually describing the requested action, rather than a neighboring record with similar vocabulary.

Include directly applicable duties and directly governing exceptions. Do not automatically append a retention duty, a separate recordkeeping subject, or every child training topic merely because these are useful in a broader audit. Documentation needed for the described action is relevant; general lifecycle expansion without a stated reason is not.

For every selected record, provide a short contiguous VERBATIM quote from its official source_text_excerpt, and a short contiguous VERBATIM quote from the scenario or organization context that makes it relevant. These quotes bind the proposal to evidence; they are not proof of final legal applicability. You may add a record omitted by the draft if these gates support it. Do not use the draft as authority.

Decision policy, in priority order:
- human_escalation: contradictory supplied facts or disputed technical/legal classifications require qualified judgment. This takes priority over merely asking for more facts; do not downgrade a conflict to missing information.
- need_more_information: a missing material applicability fact prevents identifying which rule or exception governs. Include the potentially governing rule and name the missing fact.
- answer: the governing rule can be explained from the facts, including conditional safeguards. This is a regulatory explanation, NOT approval to operate and NOT a finding that safeguards already exist. Missing proof of executing a known requirement is different from a missing fact about which rule applies. Routine periodic checks and requests for the required procedure can be answered without pretending the procedure has been followed.

Operational trigger/evidence labels describe the selected requirement records. Where reviewed indexing fields are provided, use their values as the vocabulary mapping; otherwise infer from the source. Do not add labels from unrelated context. Keep rationale under 100 words; missing-information explanation under 60 words. Use no external knowledge, guessed facts or guessed record IDs.
"""


def schema(ids):
    return {'type':'object','additionalProperties':False,'properties':{
        'selected_requirements':{'type':'array','items':{'type':'object','additionalProperties':False,
            'properties':{'id':{'type':'string','enum':sorted(ids)},'supporting_quote':{'type':'string'},'matched_scenario_fact':{'type':'string'}},
            'required':['id','supporting_quote','matched_scenario_fact']}},
        'predicted_trigger_labels':{'type':'array','items':{'type':'string','enum':TRIGGERS}},
        'predicted_evidence_labels':{'type':'array','items':{'type':'string','enum':EVIDENCE}},
        'predicted_decision':{'type':'string','enum':['answer','need_more_information','human_escalation']},
        'rationale':{'type':'string'},'missing_information_or_escalation_reason':{'type':'string'}},
        'required':['selected_requirements','predicted_trigger_labels','predicted_evidence_labels','predicted_decision','rationale','missing_information_or_escalation_reason']}


def context_for(condition,records):
    rows=[]
    for record in sorted(records,key=lambda r:r['id']):
        p=record['provenance']
        row=dict(id=record['id'],source_clause=p['source_clause'],source_text_excerpt=p['source_text_excerpt'])
        if condition=='rkm_review_v4':
            row.update(requirement_text=record['requirement_text'],applicability=record['applicability'],
                workflow_trigger=record['workflow_trigger'],audit_evidence_type=record['audit_evidence_type'])
        rows.append(json.dumps(row,ensure_ascii=False))
    return '\n'.join(rows)


def prompt_for(condition,case,records,draft):
    # Only the public scenario fields and model draft are exposed; never gold or IDs of cases.
    visible_draft={k:draft[k] for k in ['predicted_requirement_ids','predicted_decision','rationale']}
    return POLICY+'\nScenario:\n'+case['scenario_text']+'\nOrganization context:\n'+case['organization_context']+'\nOutput types:\n'+case['task_types']+'\nFallible first-pass draft:\n'+json.dumps(visible_draft,ensure_ascii=False)+'\nRecord inventory:\n'+context_for(condition,records)


def normalize(text):
    return ' '.join(text.split())


def convert_output(review,records,case):
    by_id={r['id']:r for r in records}
    selected=review['selected_requirements']
    ids=[r['id'] for r in selected]
    if len(ids)!=len(set(ids)):
        raise ValueError('Duplicate selected requirement IDs')
    answer={k:review[k] for k in ['predicted_trigger_labels','predicted_evidence_labels','predicted_decision','rationale','missing_information_or_escalation_reason']}
    answer.update(predicted_requirement_ids=ids,predicted_citations=[])
    answer=resolve_citations(answer,records)
    base.validate(answer,list(by_id))
    scenario=normalize(case['scenario_text']+' '+case['organization_context'])
    checks=[]
    for selection in selected:
        quote=normalize(selection['supporting_quote'])
        fact=normalize(selection['matched_scenario_fact'])
        checks.append(dict(id=selection['id'],source_quote_exact=bool(quote) and quote in normalize(by_id[selection['id']]['provenance']['source_text_excerpt']),
            scenario_fact_exact=bool(fact) and fact in scenario))
    return answer,checks


def original_draft(provider,condition,sid):
    prior='rkm_full_v3' if condition=='rkm_review_v4' else 'excerpts_full_v3'
    path=base.OUT/provider/prior/(sid+'.json')
    result=json.loads(path.read_text(encoding='utf-8'))
    if result['status']!='ok':
        raise ValueError('Unsuccessful first-pass draft')
    return result['answer'],path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--budget-per-provider',type=float,default=3.0)
    args=parser.parse_args()
    dataset,scenario_file,records,cases=base.load_inputs()
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=dict(status='POST_HOC_TWO_PASS_DEVELOPMENT_NOT_CONFIRMATORY',
        models=base.PROVIDERS,conditions=CONDITIONS,max_output_tokens=MAX_OUTPUT,effort='medium',
        original_stage='Reuse v3 full-input outputs; this is a two-call system, not a one-call comparison.',
        dataset_sha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),scenario_sha256=hashlib.sha256(scenario_file.read_bytes()).hexdigest(),
        policy_sha256=hashlib.sha256(POLICY.encode()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        budget_per_provider_usd=args.budget_per_provider,
        controls='Both conditions use all 108 source excerpts, same reviewer policy/effort/schema. RKM adds reviewed fields and its own matched first-pass draft. Citation linking applies equally to both.',
        evidence_checks='Exact substring checks are saved as diagnostics; invalid quotes are NOT silently deleted to improve reference scores.',
        stopping='Sequential calls per provider; no automatic retries; failed calls stop that provider. Every outcome retained.',
        caution='Scope policy revised after seeing development errors. No independent generalization or legal verification claim. No gold is given to models.')
    path=OUT/'experiment_manifest.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8'))!=manifest:
        raise SystemExit('Manifest mismatch; freeze a new version for changed methods')
    path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    (OUT/'policy.txt').write_text(POLICY,encoding='utf-8')
    print(json.dumps({'execute':args.execute,'calls':96,'budget_per_provider':args.budget_per_provider}),flush=True)
    if not args.execute:
        return
    base.refresh_user_keys()
    def run_provider(provider):
        spent=sum(json.loads(p.read_text(encoding='utf-8')).get('budget_charge_usd',0) for p in (OUT/provider).glob('*/*.json'))
        # RKM first for fast feedback, followed by its matched source control; all cases, never selected successes.
        for condition in ['rkm_review_v4','source_review_v4']:
            for case in cases:
                sid=case['scenario_id'];dest=OUT/provider/condition/(sid+'.json')
                draft,draft_path=original_draft(provider,condition,sid)
                prompt=prompt_for(condition,case,records,draft)
                fingerprint=hashlib.sha256(prompt.encode()).hexdigest()
                if dest.exists():
                    prior=json.loads(dest.read_text(encoding='utf-8'))
                    if prior['prompt_sha256']!=fingerprint:
                        raise ValueError('Resume prompt mismatch')
                    if prior['status']!='ok':
                        return
                    continue
                output_schema=schema([r['id'] for r in records])
                reserve=base.cost(provider,len(prompt.encode())+len(json.dumps(output_schema).encode())+4000,MAX_OUTPUT)
                if spent+reserve>args.budget_per_provider:
                    print(provider,'STOP budget reservation',round(spent,4),flush=True)
                    return
                result=dict(status='error',provider=provider,model=base.PROVIDERS[provider]['model'],system=condition,
                    scenario_id=sid,prompt_sha256=fingerprint,first_pass_path=str(draft_path.relative_to(base.OUT)),
                    first_pass_sha256=hashlib.sha256(draft_path.read_bytes()).hexdigest(),candidate_ids=sorted(r['id'] for r in records),
                    attempts=1,budget_charge_usd=reserve)
                started=time.time()
                try:
                    url,headers,body=base.request_body(provider,prompt,output_schema)
                    if provider=='openai':
                        body['reasoning']={'effort':'medium'};body['max_output_tokens']=MAX_OUTPUT
                    else:
                        body['output_config']['effort']='medium';body['max_tokens']=MAX_OUTPUT
                    raw,request_bytes=base.post_json(url,headers,body,timeout=180)
                    result.update(raw_response=raw,request_bytes=request_bytes,returned_model=raw.get('model'))
                    text,it,ot,stop=base.response_parts(provider,raw)
                    result.update(response_text=text,input_tokens=it,output_tokens=ot,stop_reason=stop,
                        estimated_cost_usd=base.cost(provider,it,ot),budget_charge_usd=base.cost(provider,it,ot))
                    review=json.loads(text)
                    result['review']=review
                    answer,checks=convert_output(review,records,case)
                    result.update(answer=answer,grounding_checks=checks,status='ok')
                except Exception as exc:
                    message=str(exc)
                    if isinstance(exc,urllib.error.HTTPError):
                        message+=' '+exc.read().decode('utf-8','replace')[:1200]
                    for name in ['OPENAI_API_KEY','ANTHROPIC_API_KEY']:
                        if os.environ.get(name):
                            message=message.replace(os.environ[name],'[REDACTED]')
                    result['error']=type(exc).__name__+': '+message
                result['elapsed_seconds']=time.time()-started
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                spent+=result['budget_charge_usd']
                print(provider,condition,sid,result['status'],'$'+str(round(spent,4)),result.get('error','')[:120],flush=True)
                if result['status']!='ok':
                    return
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run_provider,['openai','anthropic']))


if __name__=='__main__':
    main()
