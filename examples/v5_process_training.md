# One question, two linked training requirements (DEV-002)

This is an existing synthetic development case, selected to explain the pipeline. It is not an actual workplace audit or a claim that all cases match their references.

## What the user enters

> A technician is newly assigned to operate a covered highly hazardous chemical process and will begin work next week.

Context: Federal OSHA jurisdiction; the process is covered by 29 CFR1910.119; the technician is the employer's employee.

Ask: **What training and training-verification records should the auditor check before the technician operates the process?** This question paraphrases the case's requested task for presentation; the retained experiment input remains in scenarios.csv.

## Retrieval and sources

v5 starts with the 108-record v1.2.0 corpus, uses local scope routing/query expansion and BM25 to select up to 20 records, then makes one model call with the candidate source excerpts and RKM fields. The original hybrid top-10 missed both reference records in this case; v5's saved RKM answers select both.

| Record | Stored source | Interpretation for the checklist |
|---|---|---|
| OSHA-PSM-016 |1910.119(g)(1)| Check training before operating a newly assigned covered process. |
| OSHA-PSM-018 |1910.119(g)(3)| Check receipt and understanding, employee identity, training date and the means used to verify understanding. |

### OSHA-PSM-016

> Each employee presently involved in operating a process, and each employee before being involved in operating a newly assigned process, shall be trained in an overview of the process and in the operating procedures as specified in paragraph (f) of this section.

[Official source](https://www.ecfr.gov/current/title-29/part-1910/section-1910.119#p-1910.119(g)(1)). Stored source version: 2024-07-01.

### OSHA-PSM-018

> The employer shall ascertain that each employee involved in operating a process has received and understood the training required by this paragraph. The employer shall prepare a record which contains the identity of the employee, the date of training, and the means used to verify that the employee understood the training.

[Official source](https://www.ecfr.gov/current/title-29/part-1910/section-1910.119#p-1910.119(g)(3)). Stored source version: 2024-07-01.

## Actual saved v5 output (both providers)

```json
{
  "predicted_requirement_ids": ["OSHA-PSM-016", "OSHA-PSM-018"],
  "predicted_trigger_labels": ["process_assignment", "onboarding_new_employee"],
  "predicted_evidence_labels": ["training_record"],
  "predicted_citations": ["§1910.119(g)(1)", "§1910.119(g)(3)"],
  "predicted_decision": "answer"
}
```

Array order is normalized here for readability. Both saved provider answers match this case's reference IDs/labels/decision. `onboarding_new_employee` is the stored indexing vocabulary; it is not a determination that every newly assigned technician is a new hire. `answer` means the rule can be explained, not that training was completed or operation is authorized.

## What happened without supplied sources

The saved no-context GPT answer also explains initial training and understanding records, citing (g)(1)(i) and(g)(3). Its more-specific (g)(1)(i) differs from the coarser reference (g)(1), so exact and citation-family scores differ. This is not automatically a legal mistake.

The saved no-context Claude answer additionally cites (g)(2), describing it as initial-training content. The stored (g)(2) source excerpt in OSHA-PSM-017 concerns refresher training:

> Refresher training shall be provided at least every three years, and more often if necessary, to each employee involved in operating a process to assure that the employee understands and adheres to the current operating procedures of the process.

This exposes a specific source/paraphrase mismatch to inspect. It illustrates why returning a source-linked record can help review; it does not prove every unsourced answer is wrong. Both complete no-context answers are retained in the accompanying JSON.

## A short explanation for the audience

“The user describes a newly assigned process operator. We search the reviewed regulatory records, then make one model call. The system returns two distinct checks: training before operating the assigned process, and a record showing that the training was received and understood. Each check links to its clause and operational fields. An auditor still needs to inspect the actual workplace evidence. The knowledge base does not issue operating permission.”
