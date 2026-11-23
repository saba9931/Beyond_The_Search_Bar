# Traceability and reuse

## Traceability: from a number in a report back to its source
| Deliverable | Report file | Code | Reads | Writes |
|---|---|---|---|---|
| D2 | `d2_data_audit/ANCP_TO_D2_v1.pdf` | `scripts/clean_data.py`, `scripts/make_figures.py` | `deliverables/d2_data_audit/data/raw/FINAL_Data_v14.xlsx` | `data/processed/data-v1.0/*`, `CHECKSUMS.sha256` |
| D3 | `d3_eda/ANCP_TO_D3_summary.pdf` | `ANCP_TO_D3_eda.ipynb` | data-v1.0 | `results_d3.json`, `insight_log_d3_v1.csv`, `figs/` |
| D4 | `d4_modelling/ANCP_TO_D4_v1.pdf` | `ANCP_TO_D4_modelling.ipynb` | data-v1.0 | `results_d4.json`, `experiment_log_d4_v1.csv`, `validation_design_d4.json` |
| D5 | `d5_evaluation/ANCP_TO_D5_v1.pdf` | `ANCP_TO_D5_evaluation.ipynb` | data-v1.0, D4 split and settings | `results_d5.json`, error and repeat-test CSVs, `figs/` |

- Every number in a report is written to a `results_*.json` file by its notebook.
- Every model run is one row in `experiment_log_d4_v1.csv`: date, data version, features, parameters, seed, metric.
- The data version is fixed by checksum: `deliverables/d2_data_audit/data/CHECKSUMS.sha256`.
- Choices and their reasons are in `logs/DECISION_LOG.md`. Use of AI tools is in `logs/AI_USE_LOG.md`.

## Reuse: running the same study for another retailer or category
1. Collect answers in the same layout as `deliverables/d2_data_audit/data/raw/FINAL_Data_v14.xlsx` (one row per answer).
2. In `scripts/clean_data.py`, change the `BRANDS` list to the retailers you want to count.
3. Run the cleaning step. A new data version needs a new folder name (for example `data-v2.0`) and a new checksum.
4. Point each notebook to the new data folder (the data path is near the top of each notebook) and rerun D3 to D5.
The question panel in `docs/data_plan/` shows how questions were grouped (app, category, question type, language) so the new panel can be built the same way.
