# ComplianceKB v1.5.1 source verification

Use v1.5.1 for the corrected 133-record catalog. Paper 73 and its saved
responses use the original 108-record v1.2.0 benchmark. Reproduce the
paper with the frozen benchmark and existing reproduction archive.

The post-experiment eCFR comparison found 82 normalized verbatim matches
and 26 discrepancies in the benchmark. Five were material to the
supporting excerpt. Both source-backed development conditions received the
same candidate excerpts for each scenario. The 96 saved response records
show that 24 of the 26 flagged records were among the candidates and
13 of 24 scenarios received at least one materially discrepant excerpt.
Saved scores describe the frozen runs. The effect of corrected excerpts
on retrieval and model answers has not been measured.

Release v1.5.1 replaces 29 excerpts and corrects provenance. All 133
excerpts pass normalized string comparison against the archived
2026-12-17 eCFR text. This checks source fidelity. Restated obligations,
applicability and labels require separate review. Claude assisted with
audit tooling and proposed replacement spans. The first author reviewed
the replacements.

Early Claude drafting used limited snippets and model knowledge. Dated
author instructions survive. Exact model identifiers, full model inputs
and generation settings are unavailable. September author-reviewed
worksheets partly relied on summarized source fetches.

To verify the release after extraction, install beautifulsoup4 and lxml,
then run: python tests/test_v1_5_1_release.py. The archive includes the
dated source files, correction table, test, two dataset versions needed
for the regression check, and candidate-exposure CSV.
