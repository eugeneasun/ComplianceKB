"""Focused-scope development revision with matched controls and durable raw outputs."""
import argparse
import hashlib
import json
import os
import threading
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from audit_development_errors import OUT as AUDIT_OUT, load_inputs
from bm25_baseline import BM25Index, record_text
from run_improvement_benchmark import compact_entry, validate
from run_llm_benchmark import PROVIDERS, answer_schema, cost, official_entry, post_json

OUT = AUDIT_OUT / 'focused_v3'
CONDITIONS = ['excerpts_full_v3','rkm_full_v3','excerpts_bm25_50_v3','rkm_bm25_50_v3']
MAX_OUTPUT = 4000
POLICY = """Identify the regulatory requirements directly responsive to the particular event described, using ONLY the supplied context. This is a focused regulatory lookup and audit-check proposal, not an exhaustive audit of the employer.

Selection procedure:
1. Identify the actor, event and regulatory subject actually described. Distinguish the employer from contractors and employee representatives.
2. Select the smallest complete set of records that directly govern that event, including its explicitly associated documentation/retention duties and directly relevant exceptions. Do not enumerate every duty that would generally exist at such a workplace.
3. For each selected ID, check that the event in the facts activates THAT requirement. Remove tangential records, general standing duties unrelated to the event, assumed new events, and content merely mentioned in another requirement. Do not treat a reference to a procedure as a request to audit every rule about procedures. Do not expand into additional regulatory subjects without an event-specific factual basis.
4. Preserve distinct directly responsive duties, even if one is to perform an activity and another is to document it. Do not double-count a general parent summary when its specific child record expresses the same requested duty. Include an exception record when the question is governed by that exception.

Decision is about providing the governing regulatory rule, not authorizing an actual operation:
- answer: facts identify the governing rule, and a determinate or conditional regulatory explanation is possible. State applicable safeguards; never assert that unobserved execution requirements have been satisfied or that an operation is authorized. Merely lacking proof of execution does not prevent stating the governing rule.
- need_more_information: an unstated material applicability fact prevents choosing the applicable regulatory branch. Explain which facts are missing; include the rule whose applicability is in question.
- human_escalation: supplied facts or technical classifications conflict and require qualified safety, engineering or legal judgment to resolve. A hazardous topic alone does not imply escalation. Never invent facts to resolve the conflict.

Return exact source_clause strings of selected records as citations. Operational labels should describe the selected requirements, not unrelated scenario words or all retrieved records. Where reviewed workflow_trigger/audit_evidence_type fields are supplied, use their values for the selected records as the operational indexing vocabulary, without treating these labels as law. Where fields are absent, infer the labels from the excerpts.
Keep rationale to at most 100 words and missing_information_or_escalation_reason to at most 60 words. Briefly explain the governing rule and material uncertainty. Return only the required JSON object. No external knowledge, guessed IDs or unsupported facts.
"""


def context_for(condition, records, ranking):
    by_id={r['id']:r for r in records}
    ids=ranking[:50] if 'bm25_50' in condition else sorted(by_id)
    formatter=compact_entry if condition.startswith('rkm_') else official_entry
    return '\n\n'.join(formatter(by_id[i]) for i in ids),ids


def prompt_for(case,context):
    return POLICY+'\nScenario:\n'+case['scenario_text']+'\nOrganization context:\n'+case['organization_context']+'\nRequested output types:\n'+case['task_types']+'\nContext:\n'+context


def refresh_user_keys():
    if os.name=='nt':
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Environment') as registry:
            for key in ['OPENAI_API_KEY','ANTHROPIC_API_KEY']:
                try:
                    value,_=winreg.QueryValueEx(registry,key)
                    if value:
                        os.environ[key]=value
                except FileNotFoundError:
                    pass


def request_body(provider,prompt,schema):
    model=PROVIDERS[provider]['model']
    if provider=='openai':
        return 'https://api.openai.com/v1/responses',{
            'Authorization':'Bearer '+os.environ['OPENAI_API_KEY'],'Content-Type':'application/json'},dict(
            model=model,input=[{'role':'system','content':'Follow the supplied task scope and return source-grounded JSON.'},
            {'role':'user','content':prompt}],reasoning={'effort':'low'},max_output_tokens=MAX_OUTPUT,
            text={'format':{'type':'json_schema','name':'compliance_answer','strict':True,'schema':schema}})
    return 'https://api.anthropic.com/v1/messages',{
        'x-api-key':os.environ['ANTHROPIC_API_KEY'],'anthropic-version':'2023-06-01','Content-Type':'application/json'},dict(
        model=model,max_tokens=MAX_OUTPUT,system='Follow the supplied task scope and return source-grounded JSON.',
        messages=[{'role':'user','content':prompt}],output_config={'effort':'low','format':{'type':'json_schema','schema':schema}})


def response_parts(provider,raw):
    usage=raw.get('usage',{})
    if provider=='openai':
        text=''.join(b.get('text','') for x in raw.get('output',[]) for b in x.get('content',[]) if b.get('type')=='output_text')
        it,ot=usage.get('input_tokens',0),usage.get('output_tokens',0)
        stopped=raw.get('status')
    else:
        text=''.join(b.get('text','') for b in raw.get('content',[]) if b.get('type')=='text')
        it=sum(usage.get(k,0) for k in ['input_tokens','cache_creation_input_tokens','cache_read_input_tokens'])
        ot=usage.get('output_tokens',0)
        stopped=raw.get('stop_reason')
    return text,it,ot,stopped


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--budget-per-provider',type=float,default=3.5)
    parser.add_argument('--providers',nargs='+',choices=list(PROVIDERS),default=list(PROVIDERS))
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    dataset,scenarios_file,records,cases=load_inputs()
    index=BM25Index([(r['id'],record_text(r,['requirement_text','source_text_excerpt'])) for r in records],1.5,.75)
    rankings={s['scenario_id']:[x['id'] for x in index.search(s['scenario_text']+'\n'+s['organization_context'],len(records))] for s in cases}
    jobs=[]
    for condition in CONDITIONS:
        for case in cases[:args.limit] if args.limit else cases:
            context,ids=context_for(condition,records,rankings[case['scenario_id']])
            prompt=prompt_for(case,context)
            for provider in args.providers:
                jobs.append((provider,condition,case['scenario_id'],prompt,ids))
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=dict(status='POST_HOC_DEVELOPMENT_TUNING_NOT_INDEPENDENT_CONFIRMATION',
        dataset_release='v1.2.0',dataset_sha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),
        scenario_sha256=hashlib.sha256(scenarios_file.read_bytes()).hexdigest(),
        policy_sha256=hashlib.sha256(POLICY.encode()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        models=PROVIDERS,conditions=CONDITIONS,max_output_tokens=MAX_OUTPUT,reasoning_effort='low',
        workers=4,budget_per_provider_usd=args.budget_per_provider,
        controls='Same scenario, policy and candidate IDs within each source/RKM pair. Context length is not matched.',
        prior_iteration='v2 produced over-selection and one truncated response; v2 outputs preserved. v3 changes scope and output allowance for all conditions.',
        human_gold_unchanged=True,new_human_verified_cases=0,
        cost_note='Token usage at legacy recorded rates; conservative UTF-8 bytes+schema reservation. All successful, failed and skipped attempts retained. No automatic retries.')
    path=OUT/'experiment_manifest.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8'))!=manifest:
        raise SystemExit('Manifest mismatch; new experiment directory required')
    path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    (OUT/'policy.txt').write_text(POLICY,encoding='utf-8')
    print(json.dumps({'execute':args.execute,'jobs':len(jobs),'budget_per_provider_usd':args.budget_per_provider}),flush=True)
    if not args.execute:
        return
    refresh_user_keys()
    lock=threading.Lock()
    ledger={p:{'spent':0.,'reserved':0.,'stopped':False} for p in args.providers}
    for provider in args.providers:
        for path in (OUT/provider).glob('*/*.json'):
            saved=json.loads(path.read_text(encoding='utf-8'))
            ledger[provider]['spent']+=saved.get('budget_charge_usd',0)
            if saved.get('status')!='ok':
                ledger[provider]['stopped']=True
    def run(job):
        provider,condition,sid,prompt,ids=job
        dest=OUT/provider/condition/(sid+'.json')
        fingerprint=hashlib.sha256(prompt.encode()).hexdigest()
        if dest.exists():
            saved=json.loads(dest.read_text(encoding='utf-8'))
            if saved['prompt_sha256']!=fingerprint:
                raise ValueError('Resume prompt mismatch')
            return
        schema=answer_schema(sorted(ids))
        reserve=cost(provider,len(prompt.encode())+len(json.dumps(schema).encode())+4000,MAX_OUTPUT)
        with lock:
            entry=ledger[provider]
            if entry['stopped'] or entry['spent']+entry['reserved']+reserve>args.budget_per_provider:
                print(provider,condition,sid,'SKIPPED circuit/budget guard',flush=True)
                return
            entry['reserved']+=reserve
        result=dict(status='error',provider=provider,model=PROVIDERS[provider]['model'],system=condition,
            scenario_id=sid,prompt_sha256=fingerprint,candidate_ids=ids,budget_charge_usd=reserve,attempts=1)
        started=time.time()
        try:
            url,headers,body=request_body(provider,prompt,schema)
            raw,request_bytes=post_json(url,headers,body,timeout=180)
            result.update(raw_response=raw,request_bytes=request_bytes,returned_model=raw.get('model'))
            # Store raw data and token usage before parsing; truncation can never erase it.
            text,it,ot,stop=response_parts(provider,raw)
            result.update(input_tokens=it,output_tokens=ot,stop_reason=stop,
                estimated_cost_usd=cost(provider,it,ot),budget_charge_usd=cost(provider,it,ot),response_text=text)
            answer=json.loads(text)
            result['answer']=answer
            validate(answer,ids)
            result['status']='ok'
        except Exception as exc:
            message=str(exc)
            if isinstance(exc,urllib.error.HTTPError):
                message+=' '+exc.read().decode('utf-8','replace')[:1200]
            for k in ['OPENAI_API_KEY','ANTHROPIC_API_KEY']:
                if os.environ.get(k):
                    message=message.replace(os.environ[k],'[REDACTED]')
            result['error']=type(exc).__name__+': '+message
        result['elapsed_seconds']=time.time()-started
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        with lock:
            entry=ledger[provider]
            entry['reserved']-=reserve
            entry['spent']+=result['budget_charge_usd']
            if result['status']!='ok':
                entry['stopped']=True
            spent=entry['spent']
        print(provider,condition,sid,result['status'],'$'+str(round(spent,4)),result.get('error','')[:150],flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for future in as_completed([pool.submit(run,job) for job in jobs]):
            future.result()
    (OUT/'execution_ledger.json').write_text(json.dumps(ledger,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
