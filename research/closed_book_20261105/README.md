# No-external-context control for the v5 study

## What changed

The same 24 development scenarios were sent once to each provider without any legal excerpts, database records, RKM fields, candidate/source URL list, internal-ID enum, previous answers or browsing tools. Pretrained knowledge remains available. The global trigger/evidence vocabulary and focused task/decision policy remain supplied for comparable structured output; this is not an unprompted consumer-chat benchmark.

48 NEW calls: 24 x 2 providers. Medium effort,6,000-token output cap, same recorded provider IDs as v5. Existing 96 v5 outputs are reused unchanged, not rerun. These are additional conditions on the SAME 24 cases, not 48 new scenarios or a new independent test set.

## Complete comparison

| Model | Input | Clause F1 | Citation-family F1* | Trigger F1 | Evidence F1 | Decision |
|---|---|---:|---:|---:|---:|---:|
|GPT-5.6-terra|No external context|0.429|0.565|0.540|0.637|0.875|
|GPT-5.6-terra|v5 BM25 excerpts|0.894|0.894|0.669|0.559|0.958|
|GPT-5.6-terra|v5 BM25 excerpts + RKM|0.912|0.912|0.986|0.940|0.958|
|Claude Sonnet 5|No external context|0.445|0.577|0.510|0.596|0.958|
|Claude Sonnet 5|v5 BM25 excerpts|0.876|0.876|0.436|0.633|0.958|
|Claude Sonnet 5|v5 BM25 excerpts + RKM|0.859|0.859|0.888|0.890|1.000|

**Clause F1 is not record-ID Requirement F1.** Closed-book models were not given our private internal IDs and were not penalized for failing to guess them. All three inputs are compared on identically normalized CFR clause sets. Textual requirements and exact answers remain available for inspection; no model judge maps them into dataset IDs.

*Citation-family F1 is a secondary syntactic matching diagnostic. It permits ancestor/descendant paragraph matches with one-to-one assignment, preventing a single parent citation from matching every child. It does not establish semantic equivalence or legal correctness. For example, a correct more-specific paragraph can fail exact matching against a coarser reference.

The closed-book controls recovered fewer reference clauses and fewer operational labels on this development set. They could still produce useful and sometimes correct regulatory explanations. The comparison does not prove every low exact-match score is a legal mistake. RKM supplies the operational mapping being measured, while v5 citations link selected IDs to stored source clauses; these advantages should be understood as source/indexing support, not independent legal-expert reasoning.

## Reproducibility and costs

- PROTOCOL.json and SCORING_LOCK.json freeze the prompt, output vocabulary, scoring code and metrics before new calls.
- PUBLIC_INPUTS.json exposes the exact 24 model prompts and their hashes, excluding references/internal IDs.
- outputs/ retains 48 parsed model answers, response IDs/model metadata where retained, token counts and prompt hashes. Opaque provider envelopes and keys are excluded.
- results/summary.csv, per_scenario.csv, paired.csv and metrics.json retain all outcomes. No difficult case or valid low-scoring answer was deleted.
- Estimated cost: OpenAI USD 0.518424 + Anthropic USD 0.268620 = USD 0.787044 at recorded script rates, not an account invoice.
- `python tools/reproduce_closed_book.py` recomputes the 144 case/condition scores with zero API calls. It does not rerun inference or require model downloads.

The normalized exact-citation scorer removes spacing/section-symbol variants. Unsupported/unparsed citations remain in the prediction set. Granularity, reference incompleteness, shared label taxonomy, post-hoc development use and model pretraining remain limitations. Final legal applicability and free-text answer correctness require human review.

## Presentation example

[DEV-002: a newly assigned PSM process operator](../../examples/v5_process_training.md) shows the real scenario, two stored source records, both saved v5 RKM answers and both no-context answers. The example illustrates inspectability; it is not a new evaluated workplace or a substitute for the full comparison.
