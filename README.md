# Beyond the Search Bar

**Team O, Analytics Capstone Project (ANCP), XIME Bangalore, PGDM.** Faculty guide: Nikhil D Jonathan.
Team: Saba Gul (BA05051), Saurav Kumar (BA05053), Agnik Majumder (BA05006).

**What this project is.** A pilot study of how AI answer apps (ChatGPT, Claude, Gemini, Google AI Mode, Perplexity) name Sephora India, Nykaa and Tira when shoppers ask for beauty and skincare products in India, in English and Hinglish. The business question: where is Sephora India missing from AI shopping answers, and what should it fix first?

## Where to find things

| Folder | What is inside |
|---|---|
| `deliverables/d1_project_charter/` | **D1.** Project charter PDF and its source file |
| `deliverables/d2_data_audit/` | **D2.** Data audit report, the raw data, the cleaning script, and the cleaned dataset `data-v1.0` with its data dictionary and checksums |
| `deliverables/d3_eda/` | **D3.** EDA notebook, HTML copy, two-page summary PDF, insight log |
| `deliverables/d4_modelling/` | **D4.** Modelling checkpoint PDF, notebook, experiment log of all 51 runs |
| `deliverables/d5_evaluation/` | **D5.** Evaluation memo PDF, evaluation notebook, error tables |
| `docs/` | Data dictionary, hypotheses, business problem, literature review, how to reproduce, traceability and reuse |
| `data/design/` | The question panel, the run schedule and the data plan (how the data was planned) |
| `logs/` | AI-use log, decision log, meeting log |
| `archive/` | Older material kept for history only (first D3 submission, the earlier code pipeline built on 238 answers). Not part of the current work |

Every deliverable folder has its own `README.md` that says which file to open first.

## The current data
`data-v1.0`: 775 answers, 48 columns, in `deliverables/d2_data_audit/data/processed/data-v1.0/`. Raw file, cleaned files and their SHA-256 checksums are listed in `deliverables/d2_data_audit/data/CHECKSUMS.sha256`.

## Order of work
D1 charter, then D2 data, then D3 EDA, then D4 modelling, then D5 evaluation. Each step reads the one before it. Steps to rerun are in `docs/HOW_TO_REPRODUCE.md`.

## Rules for this repository
No API keys, no passwords, no personal data. Raw data is never edited; every cleaning step is in `deliverables/d2_data_audit/scripts/clean_data.py`.
