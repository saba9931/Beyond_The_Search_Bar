# Data dictionary (data-v1.0)

**Dataset:** `deliverables/d2_data_audit/data/processed/data-v1.0/responses_clean_v1.0.csv`. One row is one answer from one AI app to one question. 775 rows and 48 columns. Nothing was deleted in D2; weak rows are flagged, not removed.
The master copy of this dictionary is `data_dictionary_v1.0.csv` in the same folder. This page shows the same content in a readable form.

The first group comes from the team workbook. The second group was made by the D2 cleaning script (the column `origin` in the CSV names the cleaning step).

## Columns copied from the raw workbook
| Column | Type | Meaning | Values or note |
|---|---|---|---|
| `run_id` | string | Unique row id from the raw workbook. The first letter (S, T, G, X) shows the import batch, not the collector. | Primary key; 775 unique values |
| `collector` | string | Team member who ran the question: Saba, Agnik, Saurav. | 3 values |
| `engine` | string | AI app: chatgpt, claude, gemini, google_ai_mode, perplexity. | 5 values |
| `run_no` | integer | Repeat number of the same question on the same app (1 to 9). | Integer >= 1 |
| `prompt_id` | string | Question id. Panel questions look like B07E (English) or B07H (Hinglish). Off-panel ids start with OP. | Join key to prompt_panel_v1.0.csv |
| `language` | string | en or hinglish. | 2 values |
| `question_type` | string | need, budget, shortlist, compare, where_to_buy, or off_panel. | 6 values |
| `category` | string | Product category of the question (foundation, sunscreen, and so on; retailer = retailer-comparison question). | 11 values |
| `question_names_brand` | string | yes if the question text itself names a retailer. | yes/no |
| `run_date_raw` | string | Run date exactly as typed by the collector. | Text; 223 rows NOT RECORDED |
| `model_version_used` | string | Model name as typed by the collector. | Text; NOT RECORDED kept as is |
| `plan_tier` | string | Plan and login note as typed by the collector. Empty when blank in raw. | Text; 149 empty, 223 NOT RECORDED |
| `response_status` | string | valid (fresh chat), contaminated (answered inside a long batched chat), api_run. | 3 values |
| `collection_method` | string | single_chat, batched_chat, or api. | 3 values |
| `source` | string | Note on where the row came from, including split match score where relevant. | Text |
| `full_response_text` | string | The answer text copied from the app, only trimmed at both ends. | Never empty |
| `citation_urls` | string | Links shown by the app as sources, as copied. | Empty for 558 rows |

## Columns made in D2 (derived)
| Column | Type | Meaning | Values or note |
|---|---|---|---|
| `base_id` | string | Question id without the language letter (B07). Links the English and Hinglish version of one question. | Same as prompt_id for off-panel |
| `is_hinglish` | bool | TRUE when language is hinglish. | TRUE/FALSE |
| `is_panel_question` | bool | TRUE when prompt_id matches the fixed panel pattern BnnE/BnnH. | 30 rows FALSE |
| `run_date_iso` | date | Date part of run_date_raw as YYYY-MM-DD. Empty when not recorded. | 2026-10-27 to 2026-11-20 |
| `run_date_precision` | string | How exact the date is: exact_time, time_or_window, day, day_collector_stated, none. | 5 values |
| `model_label` | string | model_version_used with the note in brackets removed. 'not recorded' when missing. | Text |
| `model_status` | string | stated (version given), label_only (app shows only a label such as Auto), not_recorded. | 3 values |
| `plan_group` | string | free, paid, or unknown. | 3 values |
| `logged_in` | string | yes, no, or unknown, read from plan_tier text. | 3 values |
| `fresh_chat` | string | yes (single chat), no (batched chat), n/a (API). | 3 values |
| `prompt_match_score` | float | Match score 0 to 1 when a batched answer was split and matched to a question. Empty otherwise. | 140 rows have a score |
| `prompt_match_low` | bool | TRUE when match score is below 0.6 or the source note says LOW CONFIDENCE. | 23 rows TRUE |
| `answer_words` | integer | Word count of full_response_text (split on spaces). | 8 to 1690 |
| `answer_chars` | integer | Character count of full_response_text. | Integer |
| `words_outlier` | string | high or low or no, using Tukey fences (1.5 x IQR) inside each app. | 17 rows high, 0 low |
| `answer_suspect` | bool | TRUE when answer has fewer than 15 words (likely a heading, not an answer). | 1 row (T244) |
| `n_urls` | integer | Number of web links found in citation_urls. | Integer >= 0 |
| `n_domains` | integer | Number of different websites among those links. | Integer >= 0 |
| `citations_present` | bool | TRUE when n_urls > 0. | TRUE/FALSE |
| `sephora_named` | bool | TARGET CANDIDATE. TRUE when the word Sephora appears in the answer text (whole word, any case). | Matches team column on all 775 rows |
| `nykaa_named` | bool | TRUE when Nykaa appears in the answer text. | Matches team column on all 775 rows |
| `tira_named` | bool | TRUE when Tira appears in the answer text. | TRUE/FALSE |
| `purplle_named` | bool | TRUE when Purplle appears in the answer text. | TRUE/FALSE |
| `n_retailers_named` | integer | Count of Sephora, Nykaa, Tira named in the answer (0 to 3). | 0 to 3 |
| `sephora_first_pos` | float | Where Sephora first appears: 0 = start, 1 = end of the answer. Empty if not named. | 0 to 1 |
| `same_text_as_earlier_row` | bool | TRUE when the answer text (spaces and case ignored) is identical to an earlier row. | 71 rows TRUE |
| `same_text_group` | integer | Group number of identical answers. 0 = answer is unique. | 33 groups |
| `dup_run_key` | bool | TRUE when collector + engine + prompt_id + run_no repeats. | 18 rows (9 pairs) |
| `use_in_model` | string | yes when the row is a panel question and the question does not name a retailer. | 706 yes, 69 no |
| `use_strict` | bool | use_in_model = yes AND not a repeated text AND not a suspect answer. Used for sensitivity checks. | 640 TRUE |
| `exclusion_reason` | string | off_panel_question or question_names_brand. Empty when the row is kept. | Text |

## Other data files
| File | What it holds |
|---|---|
| `prompt_panel_v1.0.csv` (inside data-v1.0) | The 40 panel questions plus 30 off-panel questions |
| `docs/data_plan/prompt_panel_v2.csv` | The planned question panel (design file) |
| `docs/data_plan/run_schedule.csv` | The planned runs (app, repeat number, collector) |
| `docs/data_plan/Beyond_Search_Bar_Data_Plan.xlsx` | The data plan workbook |
