# v5: focused BM25 retrieval and one model call

This is the version used for the AIAS+ 2026 poster. It does not use the later joint multi-provider workflow. No foundation-model weights were trained.

## Pipeline

User scenario and organization context -> focused framework routing -> generic query-term expansion -> BM25 (k1=1.5, b=0.75, up to 20 records) -> excerpts or excerpts plus RKM -> one call to either GPT or Claude -> source-linked JSON/checklist. Identical candidate IDs are used within each excerpt/RKM pair. Routing and BM25 run locally, without a preliminary LLM call.

Both providers use medium reasoning/effort and a 6,000-token output cap. Exact recorded IDs: gpt-5.6-terra and claude-sonnet-5. The runtime defaults to API-free preview. An explicit --execute is required for a new paid answer.

## Complete matched results

24 existing AI-assisted, author-confirmed development scenarios x 2 inputs x 2 models = 96 saved successful answers. Frozen dataset: v1.2.0, 108 records.

| Model | Input | Req F1 | Trigger F1 | Evidence F1 | Decision |
|---|---|---:|---:|---:|---:|
|GPT-5.6-terra|BM25 excerpts|0.894|0.669|0.559|0.958|
|GPT-5.6-terra|BM25 excerpts + RKM|0.912|0.986|0.940|0.958|
|Claude Sonnet 5|BM25 excerpts|0.876|0.436|0.633|0.958|
|Claude Sonnet 5|BM25 excerpts + RKM|0.859|0.888|0.890|1.000|

Trigger/evidence scores above use model-generated labels, not deterministic annotation readback. Citation strings are linked from selected record IDs. Requirement and linked citation F1 are consequently identical here; citation linking is not an independent legal-reasoning gain. The public output files expose annotation_projection separately for inspection.

Both models improve trigger/evidence recovery against matched excerpt inputs. GPT requirement F1 rises, Claude requirement F1 falls. GPT decisions tie; Claude gains 1 of 24. No universal/all-metric superiority is claimed.

## Paired intervals and limitations

The chart uses RKM minus matched v5 excerpts,10,000 paired row bootstrap samples, NumPy default_rng(20261103), percentile 95% intervals. Both trigger/evidence intervals exclude zero. Requirement/citation intervals include zero. Claude's decision interval touches zero.

The 24 scenarios were repeatedly inspected during development. They are not an untouched holdout. Operational references share the database taxonomy; stored trigger/evidence field unions reconstruct those reference labels. Additional RKM fields also increase context information/tokens. These results measure recovery of reference labels, not expert-confirmed legal correctness, field safety, calibrated uncertainty or measured labor savings. The historical manuscript/ESS experiment used240 answers and different prompts; it is retained separately. The 133-record extension is not validated by these 96 calls.

## Files and reproduction

- results/summary.csv and per_scenario.csv: complete metrics, no case deletion.
- results/paired.json: paired differences and95% intervals used in the poster.
- outputs/: all 96 portable saved answers, review evidence, candidate lists and token/cost metadata. Provider envelopes/opaque encrypted transport are excluded.
- runtime/: isolated exact current v5 adapter and its standard-library dependencies; no benchmark references are used by its live query path.
- scenarios.csv: the unchanged development reference file.

From repository root: `python tools/reproduce_v5.py`. This rescores the96 saved answers with zero API calls. NumPy, if installed, additionally verifies all stored bootstrap endpoints. A missing NumPy package skips only the optional interval recomputation and is reported.

Default preview: `python tools/run_v5.py "What annual energy-control inspection records should be checked?" --organization-context "Federal OSHA LOTO coverage is confirmed. Explain audit requirements, not permission to operate." --output generated/v5_preview.json`

New model answer: add --execute and use a NEW output filename. --provider openai is the default; --provider anthropic uses Claude. Supply only that provider's API key in your environment. --release v1.5.0 uses 133 records and is outside the reported evaluation. --top-k is an operational setting, not permission to claim the top-20 scores at a different cutoff.

Historical token-cost estimates for the 24 RKM calls: OpenAI USD 0.379536; Anthropic USD 0.548386. These are recorded estimates, not invoices or current pricing guarantees. No API calls were made to publish this update.

## Supplementary no-context control

[48 new single-call baseline answers on the same24 scenarios](../closed_book_20261105/), compared using common clause/label metrics rather than forcing a model to guess internal IDs. The finalized v5 poster and its96-call results remain unchanged.
