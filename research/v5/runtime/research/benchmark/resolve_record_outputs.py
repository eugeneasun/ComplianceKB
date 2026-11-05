"""Resolve selected IDs to exact stored citations; never infer legal applicability."""
from copy import deepcopy


def resolve_citations(answer,records):
    by_id={r['id']:r for r in records}
    ids=answer['predicted_requirement_ids']
    unknown=set(ids)-set(by_id)
    if unknown:
        raise ValueError('Unknown selected IDs: '+', '.join(sorted(unknown)))
    linked=deepcopy(answer)
    linked['predicted_citations']=sorted({by_id[i]['provenance']['source_clause'] for i in ids})
    return linked


def project_operational_labels(answer,records):
    """Explicit annotation readback, not independent label reasoning or legal truth."""
    by_id={r['id']:r for r in records}
    linked=resolve_citations(answer,records)
    ids=answer['predicted_requirement_ids']
    linked['predicted_trigger_labels']=sorted({by_id[i]['workflow_trigger'] for i in ids})
    linked['predicted_evidence_labels']=sorted({by_id[i]['audit_evidence_type'] for i in ids})
    return linked
