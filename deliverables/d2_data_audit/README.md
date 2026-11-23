# Beyond the Search Bar: D2 data package (data-v1.0)
Team O, ANCP, XIME Bangalore. Pilot: how often AI answer apps name Sephora India, Nykaa and Tira for beauty and skincare questions (English and Hinglish).

## What is in this folder
| Path | What it is |
|---|---|
| `data/raw/FINAL_Data_v14.xlsx` | Raw team workbook (775 answer rows + 30 off-panel questions). Never edited. |
| `scripts/clean_data.py` | Cleaning script. Raw in, cleaned data out. No row is deleted. |
| `requirements.txt` | Python packages (exact versions tested). |
| `scripts/make_figures.py` | Draws the six report figures from the cleaned data. |
| `data/processed/data-v1.0/responses_clean_v1.0.csv` | Cleaned dataset: 775 rows, 48 columns. |
| `data/processed/data-v1.0/prompt_panel_v1.0.csv` | The 40 panel questions plus 30 off-panel questions. |
| `data/processed/data-v1.0/data_dictionary_v1.0.csv` | Meaning of each of the 48 columns. |
| `data/processed/data-v1.0/results.json` | Every number quoted in the D2 report. |
| `data/CHECKSUMS.sha256` | SHA-256 of the raw file and the cleaned files. |

## Rebuild the cleaned data (about 10 seconds)
```
pip install -r requirements.txt
python scripts/clean_data.py --raw data/raw/FINAL_Data_v14.xlsx --out data/processed/data-v1.0
cd data && sha256sum -c CHECKSUMS.sha256
```
The script overwrites the cleaned CSV files and results.json only. The data dictionary is written by hand and is not touched by the script. Tested with Python 3.13 and pandas 3.0 (needs openpyxl to read the workbook). The check passes when every line says OK. The script also stops with an error if its own brand-word search disagrees with the team's columns on any row.

## Version tag
Git tag: `data-v1.0`. A new tag is needed for any change to the raw file or the script.

## Rules for this repository
- No API keys, no personal data, no real names inside answer text (scan found no e-mail or mobile number).
- The raw workbook is the only source of truth. All cleaning is in `clean_data.py`.
- Answers were copied by the team from public AI apps for research only. Do not re-publish `full_response_text` outside the course.
