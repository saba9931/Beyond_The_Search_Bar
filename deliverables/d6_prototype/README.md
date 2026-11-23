# D6 Prototype (Team O)

A small web app built with Streamlit. One file: `app.py`.

| Tab | What it shows |
|---|---|
| 1. Visibility dashboard | How often Sephora, Nykaa and Tira are named, by AI app, by category and by question type (data-v1.0) |
| 2. Score a question | Pick app, language, question type and category. The logistic regression from D4 gives the chance that Sephora is named |
| 3. What to fix first | App and category combinations where Sephora trails Nykaa most, and who should act |

The footer shows the data version, the checksum check against D2, the row count and the seed.

## Run it
```
pip install -r requirements.txt
streamlit run app.py
```
Run it from this folder. It reads the data from `../d2_data_audit/data/processed/data-v1.0/`.

## Notes
- The model is trained when the app starts, on the 671 product-question answers used in D4 (inputs: app, language, question type, category; C = 1; seed 42).
- It is a triage score. On unseen questions (D4 test) it scored PR-AUC 0.393 against 0.100 for guessing.

## Web version (no installation)
`web/index.html` is the same prototype as one self-contained web page. It holds the rates and the model weights from data-v1.0 inside the page, so it opens in any browser (or on any static host) with no Python. The Streamlit app (`app.py`) is the version that trains the model itself.
