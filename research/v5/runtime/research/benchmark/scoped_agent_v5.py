"""Runnable source-bound lookup agent: focused routing, retrieval, generation and checks."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import review_agent_v4 as review
from scoped_retriever import ScopedRetriever
from resolve_record_outputs import project_operational_labels
from audit_development_errors import ROOT

OUT=review.OUT.parent/'scoped_v5'
CONDITIONS=['source_scoped_v5','rkm_scoped_v5']
POLICY=review.POLICY.replace('You are the second-pass reviewer of a focused regulatory lookup. The previous draft is fallible: independently check the entire supplied record inventory and correct both omissions and over-selection.',
    'Perform a focused regulatory lookup using the retrieved record inventory. Independently verify each selection against the source and scenario.')
POLICY=POLICY.replace('You may add a record omitted by the draft if these gates support it. Do not use the draft as authority.',
    'Select only IDs present in the supplied inventory. If the context cannot support the requested regulatory subject, return no guessed IDs and explain the coverage limitation.')


def prompt_for(condition,case,records,candidate_ids):
    by_id={r['id']:r for r in records}
    selected=[by_id[i] for i in candidate_ids]
    representation='rkm_review_v4' if condition=='rkm_scoped_v5' else 'source_review_v4'
    return POLICY+'\nScenario:\n'+case['scenario_text']+'\nOrganization context:\n'+case['organization_context']+'\nRequested output types:\n'+case['task_types']+'\nRetrieved record inventory:\n'+review.context_for(representation,selected)


def ask(provider,condition,case,records,top_k=20):
    started=time.time()
    retrieval=ScopedRetriever(records).search(case['scenario_text'],case['organization_context'],top_k=top_k)
    ids=[r['id'] for r in retrieval['results']]
    prompt=prompt_for(condition,case,records,ids)
    schema=review.schema(ids)
    url,headers,body=review.base.request_body(provider,prompt,schema)
    if provider=='openai':
        body['reasoning']={'effort':'medium'};body['max_output_tokens']=6000
    else:
        body['output_config']['effort']='medium';body['max_tokens']=6000
    raw,request_bytes=review.base.post_json(url,headers,body,timeout=180)
    text,it,ot,stop=review.base.response_parts(provider,raw)
    result=dict(status='error',provider=provider,model=review.base.PROVIDERS[provider]['model'],system=condition,
        candidate_ids=ids,retrieval=retrieval,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
        raw_response=raw,response_text=text,input_tokens=it,output_tokens=ot,stop_reason=stop,
        returned_model=raw.get('model'),request_bytes=request_bytes,
        estimated_cost_usd=review.base.cost(provider,it,ot),budget_charge_usd=review.base.cost(provider,it,ot))
    try:
        parsed=json.loads(text)
        result['review']=parsed
        answer,checks=review.convert_output(parsed,records,case)
        if not set(answer['predicted_requirement_ids'])<=set(ids):
            raise ValueError('Prediction outside retrieved inventory')
        result.update(status='ok',answer=answer,grounding_checks=checks)
        # Explicitly separate generated-label metrics from an operational readback option.
        result['annotation_projection']=project_operational_labels(answer,records)
        by_id={r['id']:r for r in records}
        result['source_linked_checklist']=[dict(id=i,requirement_text=by_id[i]['requirement_text'],
            source_clause=by_id[i]['provenance']['source_clause'],source_url=by_id[i]['provenance']['source_url'],
            source_text_hash=by_id[i]['provenance']['source_text_hash'],workflow_trigger=by_id[i]['workflow_trigger'],
            evidence_to_request=by_id[i]['audit_evidence_type'],human_review_required=True) for i in answer['predicted_requirement_ids']]
    except (ValueError,KeyError,TypeError) as exc:
        result['error']=type(exc).__name__+': '+str(exc)
    result['elapsed_seconds']=time.time()-started
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('query')
    parser.add_argument('--organization-context',default='')
    parser.add_argument('--provider',choices=list(review.base.PROVIDERS),default='openai')
    parser.add_argument('--release',default='v1.2.0')
    parser.add_argument('--top-k',type=int,default=20)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    path=ROOT/'data/releases'/args.release/'all_requirements.json'
    records=json.loads(path.read_text(encoding='utf-8'))['requirements']
    case=dict(scenario_text=args.query,organization_context=args.organization_context,
        task_types='applicability|workflow_trigger|evidence|citation|decision_and_escalation')
    if args.execute:
        review.base.refresh_user_keys()
        result=ask(args.provider,'rkm_scoped_v5',case,records,args.top_k)
    else:
        result=dict(status='RETRIEVAL_PREVIEW_NO_PAID_CALL',retrieval=ScopedRetriever(records).search(args.query,args.organization_context,args.top_k))
    if args.output.exists():
        raise SystemExit('Refusing to overwrite an existing user output')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'output':str(args.output),'candidates':len(result.get('candidate_ids',result.get('retrieval',{}).get('results',[])))}))


if __name__=='__main__':main()
