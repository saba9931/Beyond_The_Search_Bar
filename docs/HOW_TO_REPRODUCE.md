# How to reproduce the results

Tested with Python 3.13. Install once from the repository root:
```
pip install -r requirements.txt
```
Run the steps in this order. Each step reads the one before it.

| Step | Where | What to do | Result |
|---|---|---|---|
| D2 | `deliverables/d2_data_audit/` | `python scripts/clean_data.py --raw data/raw/FINAL_Data_v14.xlsx --out data/processed/data-v1.0`, then `cd data && sha256sum -c CHECKSUMS.sha256` | Cleaned data-v1.0. Every line of the check must say OK |
| D3 | `deliverables/d3_eda/` | Open `ANCP_TO_D3_eda.ipynb`, Restart and Run All | EDA numbers, figures, insight log |
| D4 | `deliverables/d4_modelling/` | Open `ANCP_TO_D4_modelling.ipynb`, Restart and Run All | Models, 51-run experiment log, `results_d4.json` |
| D5 | `deliverables/d5_evaluation/` | Open `ANCP_TO_D5_evaluation.ipynb`, Restart and Run All (about 2.5 minutes) | Evaluation numbers and figures. Reads the D4 split and settings |

Each notebook must be run from its own folder. Each notebook holds all its code in one file, in numbered stages with explanations.
Random seed is 42 everywhere.
