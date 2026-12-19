# ComplianceKB

**Source-linked regulatory records for human-supervised compliance AI.**

ComplianceKB (Compliance Knowledge Base) implements the Regulatory Knowledge Model (RKM): selected OSHA requirements linked to applicability descriptions, source excerpts, workflow triggers, evidence categories and verification methods. Research by **Eugene Sun and Dupeng Liu**, conducted during a **TrusOne** internship.

**Current presentation: v5, BM25 retrieval + one model call.** No preliminary model call, dual-model voting or fine-tuning is required.

**[AIAS+ v5 poster](poster/ComplianceKB_AIAS_2026_v5.pdf)** · [Editable A0 PowerPoint](poster/ComplianceKB_AIAS_2026_v5.pptx) · [Manuscript (original study)](paper/ComplianceKB_Manuscript.pdf) · [Hugging Face dataset](https://huggingface.co/datasets/eugeneasun/ComplianceKB) · [Experimental108-record snapshot](data/releases/v1.2.0/) · [Exact v5 methods/results](docs/V5_RESULTS.md)

Prepared for **AIAS+ 2026 / Chen Institute Symposium for AI Advancing Science and Society, November 6, 2026**. Proceedings publication is not asserted. [Publication status](docs/PUBLICATION_STATUS.md)

## Dataset correction, v1.5.1

Use the 133-record v1.5.1 catalog for corrected excerpts and provenance. The 108-record v1.2.0 benchmark and saved Paper 73 experiments remain available at their original versions. The source audit found 26 discrepancies in the benchmark, including five material discrepancies. Effects on model answers using corrected excerpts have not been measured.

[Verified Hugging Face release](https://huggingface.co/datasets/eugeneasun/ComplianceKB/tree/86ea4ac48bdb5bcc6ff4b20570de345b57304248) · [Audit note](SOURCE_VERIFICATION_v1.5.1.md) · [Verification archive](ComplianceKB_v1.5.1_Source_Verification.zip) · [Development candidate exposure](development_candidate_exposure.csv)

## Paper 73 excerpt-version comparison

A matched development analysis compares the frozen inputs with verified excerpts on the same 108 IDs and 24 questions. Recall@20 is .974 in both versions. With verified excerpts, RKM improves trigger and evidence-label recovery for both models. [Results summary](Excerpt_Version_Results.md) · [Saved runs and analysis](Paper73_Excerpt_Version_Study.zip)

## How the v5 system works

![Source, reviewed record, audit proposal and human verification.](docs/figures/how_it_works.png)

1. A user supplies a scenario and workplace context.
2. Local framework routing and query-term expansion guide BM25 retrieval of up to 20 records.
3. One call to either GPT or Claude receives the source excerpts plus optional RKM fields and proposes requirement IDs, labels, citations and a routing decision.
4. Linked records make the answer inspectable. People check scope, exceptions, authentic workplace evidence and final judgments.

`answer`, `need_more_information` and `human_escalation` describe response routing, not whether a facility passed an audit. The runtime's optional stored-field projection is separate from model-generated labels.

## v5 results: a matched representation comparison

**24 development scenarios x 2 inputs x 2 models = 96 saved answers**, using the frozen 108-record v1.2.0 corpus. Both inputs receive the same BM25 candidate IDs. One call per model/condition/case, medium effort,6,000-token cap.

| Model | Input | Req F1 | Trigger F1 | Evidence F1 | Decision |
|---|---|---:|---:|---:|---:|
|GPT-5.6-terra|BM25 excerpts|0.894|0.669|0.559|0.958|
|GPT-5.6-terra|BM25 excerpts + RKM|0.912|0.986|0.940|0.958|
|Claude Sonnet 5|BM25 excerpts|0.876|0.436|0.633|0.958|
|Claude Sonnet 5|BM25 excerpts + RKM|0.859|0.888|0.890|1.000|

**RKM improves trigger and evidence recovery for both models. Requirement-selection gains vary by model.** GPT decisions tie; Claude improves by 1/24. Scores are model-generated labels; they do not silently substitute database field readback. Citations link selected IDs to stored clauses.

![v5 RKM minus matched BM25 excerpt scores, with paired 95% bootstrap intervals.](docs/figures/paired_results_v5.png)

These are repeatedly inspected development cases, not an independent holdout or a legal-correctness guarantee. Reference operational labels share the curated taxonomy, and RKM adds information/tokens. Requirement/citation intervals include zero. [Full results,96 answers and caveats](research/v5/)

## Additional control: no external context

The same 24 cases were answered without source excerpts, RKM records, retrieval or internal dataset IDs: 48 new calls, with no score-based retry. In the common normalized-clause comparison, closed-book F1 is .429 (GPT) / .445 (Claude), versus .912 / .859 for v5 RKM. A more permissive citation-family diagnostic is also reported to expose granularity effects. Closed-book models can know OSHA from pretraining; clause matching is not a legal-correctness verdict. [Complete six-condition comparison and 48 answers](research/closed_book_20261105/) · [One real saved presentation example](examples/v5_process_training.md)

## A concrete record

**OSHA-PSM-018, 29 CFR1910.119(g)(3)** links a stored training-record clause to `training_record`, `record_review`, and training-related workflow triggers. A record lets readers inspect the source and interpretation; it does not establish that a workplace actually completed training or that the stored excerpt is the current legal version. [PSM training example](examples/v5_process_training.md) · [Detailed source-to-output walkthrough](docs/WALKTHROUGH.md)

## Try it without an API key

```bash
python tools/run_v5.py "What annual energy-control inspection records should be checked?" --output generated/v5_preview.json
python tools/reproduce_v5.py
python tools/check_release.py
```

The first command previews retrieval only. The second rescores all 96 saved v5 answers. Neither calls a model or downloads an embedding model. Add --execute to run a NEW paid v5 answer with your own selected provider key. [Setup and boundaries](docs/REPRODUCIBILITY.md)

## Materials and versions

| Material | Location |
|---|---|
| Experimental database,108 records | [v1.2.0 JSON/CSV/JSON-LD/SQL](data/releases/v1.2.0/) |
| Later extension,133 records | [v1.5.0](data/releases/v1.5.0/), outside the reported v5 evaluation |
| Hugging Face | [Two clearly separated dataset configurations](https://huggingface.co/datasets/eugeneasun/ComplianceKB) |
| Current single-call runtime,96 answers and scoring | [research/v5/](research/v5/) |
| Current A0 poster | [PDF](poster/ComplianceKB_AIAS_2026_v5.pdf) · [Editable PPTX](poster/ComplianceKB_AIAS_2026_v5.pptx) |
| Original manuscript and ESS poster | [paper/](paper/) · [poster/](poster/) |
| Original240-call experiment, retrieval audit and scoring | [research/benchmark/](research/benchmark/), preserved for historical reproduction |
| Review, correction and independent annotation artifacts | [Source review](research/source_review/) · [Paired labels](research/annotation/) |

The original manuscript describes the earlier study, not the new v5 experiment. All earlier release files and 240 saved outputs remain unchanged. Later exploratory joint multi-model systems are not presented as the v5 method.

## Scope and human review

Selected requirements across PSM, HazCom, Recordkeeping and LOTO are represented, not complete OSHA coverage. The experimental108 records received author source review with AI assistance. Independent second-person labeling covered 50 retained IDs from the original 89-record pool: unadjudicated nominal kappa risk .234, evidence .642, trigger .443. Agreement measures consistency, not expert legal truth.

Applicability is descriptive. Excerpt hashes detect stored-text changes, not legal validity or temporal reasoning. No measured labor savings, independently calibrated confidence, production safety certification or guaranteed model superiority is claimed. [Dataset card](docs/DATASET_CARD.md) · [Related resources](docs/RELATED_RESOURCES.md)

## Sharing and licensing

Share **https://github.com/eugeneasun/ComplianceKB** or the [existing QR code](sharing/ComplianceKB_QR.png). The repository homepage URL has not changed, so the QR code does not need replacement. [Sharing guide](sharing/README.md)

Code: [MIT](LICENSE-CODE.txt). Data/annotations: [CC BY 4.0](LICENSE-DATA.txt). Presentation and third-party assets have their own attribution boundaries: [NOTICE](NOTICE.md). [Citation](CITATION.cff).
