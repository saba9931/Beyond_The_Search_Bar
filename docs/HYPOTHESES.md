# Hypotheses (updated for data-v1.0)

H1 to H6 were written on 30 October 2026, before the larger data-v1.0 file existed, and their wording was not changed afterwards. They are stated before the analysis, not formally pre-registered, because the team had seen early partial data (D3 notebook, Stage 0.3).
The results below are from D3 on data-v1.0 (706 answers in the analysis set). The earlier results on 238 answers are kept in `archive/pipeline_v0.9/docs/HYPOTHESES_v0.9.md`.

| # | Hypothesis | Test | Effect | p-value | Verdict |
|---|---|---|---|---|---|
| H1 | In unbranded prompts, Nykaa is named in a larger share of answers than Sephora India | Paired McNemar | gap 26.9 points | p < 0.001 (Holm < 0.001) | supported |
| H2 | Sephora India is named more often when the shopper asks where to buy (retailer question) than when they ask for a product (need, budget or shortlist question) | Fisher exact | 94% vs 12% | p < 0.001 (Holm < 0.001) | supported |
| H3 | Sephora India mention rate differs by AI app | Chi-square (4 df) | 5% to 22% | p 0.003 (Holm 0.003) | supported |
| H4 | Sephora India mention rate differs by category, and is higher for fragrance than for haircare | Chi-square (5 df) + Fisher | 1% to 26% | p < 0.001 (Holm < 0.001) | supported |
| H5 | When an answer links to a retailer, it links to Nykaa more often than to Sephora India | Paired McNemar on links | 43% vs 17% | p < 0.001 (Holm < 0.001) | supported |
| H6 | The same question on the same app gives different cited websites across repeat runs (overlap below 1) | Jaccard overlap + bootstrap CI | 89% of pairs differ | not a hypothesis test (mean overlap 0.32, 95% CI 0.26 to 0.40) | supported |

## Exploratory questions added after the D2 audit (not pre-stated)
| # | Question | Result |
|---|---|---|
| E1 | Does the Sephora mention rate differ between English and Hinglish questions? | English 15.3% vs Hinglish 16.3%, Fisher p = 0.73. No difference found. Hinglish is under-represented (27.8% of rows against a 40% plan). |
| E2 | Does it differ between fresh chats / API runs and long batched chats? | Fresh or API 9.0% (n = 89) vs batched 16.5% (n = 617), Fisher p = 0.084. Possible bias, low confidence. |

Full numbers, figures and the insight log are in `deliverables/d3_eda/`.
