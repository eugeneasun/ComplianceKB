# Paper 73 excerpt-version comparison

The comparison uses the same 24 development questions, 108 record IDs,
reference labels and model settings. The verified condition substitutes
the v1.5.1 text for 26 excerpt fields and leaves the other benchmark fields
fixed. Both input conditions share each version's retrieval candidates.
The v1.2.0 reproduction archive remains the reference for the original
evaluation, and the v1.5.1 data release contains the verified source text.

| RKM condition | Requirement F1 | Trigger F1 | Evidence F1 | Route |
|---|---:|---:|---:|---:|
| GPT, frozen excerpts | .912 | .986 | .940 | 23/24 |
| GPT, verified excerpts | .899 | .978 | .927 | 22/24 |
| Claude, frozen excerpts | .859 | .888 | .890 | 24/24 |
| Claude, verified excerpts | .900 | .864 | .926 | 23/24 |

Recall@10 was .938 and Recall@20 was .974 with both versions. Recall@5
was .815 and .794, respectively. On the 23 GPT questions with valid
answers in both verified-excerpt conditions, requirement F1 was .897
for both contexts. The corresponding Claude values were .867 for
excerpts and .900 for RKM on all 24 questions. Both models recovered
trigger and evidence labels more accurately with RKM.

The supplement includes single-generation development scores, saved
responses, frozen prompt and candidate mappings, and the fresh
fixed-candidate comparison on 13 development scenarios. Public-source
and human review experiments use their separate archived inputs.
