# Beyond the Search Bar

**Team O, Analytics Capstone Project (ANCP), XIME Bangalore, PGDM.** Faculty guide: Nikhil D Jonathan.
Team: Saba Gul (BA05051), Saurav Kumar (BA05053), Agnik Majumder (BA05006).

**What this project is.** A pilot study of how AI answer apps (ChatGPT, Claude, Gemini, Google AI Mode, Perplexity) name Sephora India, Nykaa and Tira when shoppers ask for beauty and skincare products in India, in English and Hinglish. The business question: where is Sephora India missing from AI shopping answers, and what should it fix first?

## The repository has only three folders

| Folder | What is inside |
|---|---|
| `deliverables/` | The submissions and the prototype, one folder each (below) |
| `docs/` | Supporting documents: data dictionary, hypotheses, business problem, literature review, how to reproduce, traceability and reuse, and the data plan |
| `logs/` | AI-use log, decision log, meeting log |

## The deliverables (in order)

| Folder | Deliverable | Open this first |
|---|---|---|
| `deliverables/d1_project_charter/` | D1 Project charter | `ANCP_TO_D1_v1.pdf` |
| `deliverables/d2_data_audit/` | D2 Data audit and datasheet. Also holds the raw data, the cleaning script and the cleaned dataset `data-v1.0` | `ANCP_TO_D2_v1.pdf` |
| `deliverables/d3_eda/` | D3 EDA notebook and insight summary | `ANCP_TO_D3_summary.pdf`, then `ANCP_TO_D3_eda.ipynb` |
| `deliverables/d4_modelling/` | D4 Modelling checkpoint (51 logged runs) | `ANCP_TO_D4_v1.pdf`, then `ANCP_TO_D4_modelling.ipynb` |
| `deliverables/d5_evaluation/` | D5 Evaluation memo | `ANCP_TO_D5_v1.pdf`, then `ANCP_TO_D5_evaluation.ipynb` |
| `deliverables/d6_prototype/` | D6 Prototype: Streamlit app + working agent | `agent/README.md`, `app.py` |

Each folder has its own `README.md` listing its files.

## The data
`data-v1.0`: 775 answers, 48 columns, in `deliverables/d2_data_audit/data/processed/data-v1.0/`. Raw file, cleaned files and SHA-256 checksums are in `deliverables/d2_data_audit/data/`. Column meanings: `docs/DATA_DICTIONARY.md`.

## Order of work and how to rerun
D1 charter, then D2 data, then D3 EDA, then D4 modelling, then D5 evaluation. Each step reads the one before it. Steps: `docs/HOW_TO_REPRODUCE.md`. Python packages: `requirements.txt`.

## Rules for this repository
No API keys, no passwords, no personal data. Raw data is never edited; every cleaning step is in `deliverables/d2_data_audit/scripts/clean_data.py`. Earlier versions of this repository are in the git history (before the reorganisation: commit 558fa53).
