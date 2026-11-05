"""Focused lookup routing and lexical concept expansion; no reference labels used."""
import re
from bm25_baseline import BM25Index, record_text

EXPLICIT={
    'OSHA_PSM':r'\bpsm\b|1910\.119|process safety management',
    'OSHA_HAZCOM':r'hazard communication|\bhazcom\b|1910\.1200',
    'OSHA_LOTO':r'\bloto\b|lockout|tagout|1910\.147',
    'OSHA_RECORDKEEPING':r'\brecordkeeping\b|\b1904\b|osha\s+(?:form\s+)?(?:300a?|301)\b',
}
# Broad vocabulary bridges for terms often implicit in operational descriptions.
# These contain no requirement IDs or scenario IDs and are applied to any query.
CONCEPTS=[
    (r'newly assigned|initial assignment|new employee|onboard', 'employee training process assignment received understood document'),
    (r'anniversary|annually|annual|periodic', 'annual periodic inspection review certification'),
    (r'modif|equipment change|component|replacement|restart', 'management change replacement in kind process safety information pre startup review'),
    (r'near miss|catastrophic|investigat', 'incident investigation initiate findings recommendations affected personnel'),
    (r'contractor|outside vendor', 'contract employer safety performance programs known hazards coordination'),
    (r'fatali|\bdies\b|\bdied\b|death', 'fatality death reporting recordable OSHA log incident report'),
    (r'amputat|hospital', 'inpatient hospitalization amputation report recordable case'),
    (r'clear a jam|stored.*energy|unexpected.*start|maintenance', 'servicing maintenance hazardous energy isolation stored energy control procedure'),
    (r'injury.*report|report.*injur', 'injury illness reporting procedure employee discrimination'),
    (r'safety data sheet|\bsds\b', 'safety data sheets readily accessible each work shift'),
]


def route_frameworks(query):
    lower=query.lower()
    explicit=[framework for framework,pattern in EXPLICIT.items() if re.search(pattern,lower)]
    if explicit:
        return explicit,'explicit_focused_subject'
    inferred=[]
    if re.search(r'hazardous chemical|hazardous.*solvent|new solvent|labeled drum|portable container',lower):
        inferred.append('OSHA_HAZCOM')
    if re.search(r'energy.control|stored.*energy|unexpected.*start|lock still|lock.*attached',lower):
        inferred.append('OSHA_LOTO')
    if re.search(r'work.related.*(?:injur|amputat|hospital|die)|injur.*work.related',lower):
        inferred.append('OSHA_RECORDKEEPING')
    return inferred,'inferred_focused_subject' if inferred else 'unrestricted_fallback'


def expand_query(query):
    extra=[expansion for pattern,expansion in CONCEPTS if re.search(pattern,query,re.I)]
    return query+'\n'+'\n'.join(extra)


class ScopedRetriever:
    def __init__(self,records):
        self.records=records

    def search(self,scenario_text,organization_context='',top_k=10,expanded=True,scoped=True):
        query=scenario_text+'\n'+organization_context
        frameworks,reason=route_frameworks(query)
        subset=[r for r in self.records if not scoped or not frameworks or r['provenance']['source_framework'] in frameworks]
        if not subset:
            subset=self.records
            reason='empty_scope_fallback'
        index=BM25Index([(r['id'],record_text(r,['requirement_text','source_text_excerpt'])) for r in subset],1.5,.75)
        search_text=expand_query(query) if expanded else query
        return dict(frameworks=frameworks,scope_reason=reason,expanded_query=search_text,
            candidate_pool_size=len(subset),results=index.search(search_text,top_k))
