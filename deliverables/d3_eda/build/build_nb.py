import nbformat as nbf
C = []
def md(s): C.append(nbf.v4.new_markdown_cell(s.strip("\n")))
def code(s): C.append(nbf.v4.new_code_cell(s.strip("\n")))

md("""
# D3 Exploratory Data Analysis: Does Sephora India appear in AI answers?
**Team O**: Saba Gul (BA05051), Saurav Kumar (BA05053), Agnik Majumder (BA05006) | XIME Bangalore | Data version **data-v1.0** | Course outcomes CO2, CO4

### In one minute
We asked AI shopping apps beauty and skincare questions and saved their answers. This notebook looks at those answers and asks: **how often does the app name Sephora India, compared with Nykaa and Tira, and what changes that?** It does not predict anything yet (that is D4). It describes the data, checks it for bias, and tests six hypotheses that were written down before the analysis.

Everything is in this one file, in stages. Each stage has a heading, a short explanation in plain words, and then the code.

### Notebook map
| Stage | What happens |
|---|---|
| 0 | Reader guide, glossary, business question, hypotheses, data guide |
| 1 | Setup: libraries, settings |
| 2 | Load the clean data and verify it |
| 3 | Prepare the data: extra columns and analysis sets |
| 4 | Toolbox: the statistical functions and chart helpers we use |
| 5 | Who is in the sample? (representativeness and bias checks) |
| 6 | Distributions |
| 7 | Hypothesis tests H1 to H6, plus exploratory E1 and E2 |
| 8 | All tests together (with Holm correction) |
| 9 | Robustness check on stricter subsets |
| 10 | Insight log |
| 11 | Save the results |
| 12 | Clean data spreadsheet (Excel) |
| 13 | What it means for modelling (D4), and limits |
""")
md("""
## Stage 0. Reader guide

### 0.1 Which "model" did we use?
**No machine learning model is used in D3.** D3 only describes the data and runs classic statistical tests. Machine learning starts in D4 (predicting whether Sephora is named). The tests used here are:

| Test | Plain meaning | Used for |
|---|---|---|
| Confidence interval (Wilson) | A range that shows how sure we are about a percentage | Every rate in this notebook |
| McNemar test | Compares two yes/no outcomes measured on the *same* answers | H1 (Nykaa vs Sephora), H5 (links) |
| Fisher exact test | Compares a yes/no rate between two groups, fine for small groups | H2, H4 (fragrance vs haircare), E1, E2 |
| Chi-square test | Asks whether a rate differs across three or more groups | H3 (apps), H4 (categories) |
| Permutation test | Re-checks chi-square by shuffling labels; safe when some groups are small | H3, H4 |
| Cluster bootstrap | Repeats the calculation many times, resampling whole questions, because answers to the same question are not independent | Size of the H1 gap |
| Jaccard overlap | How much two lists of websites overlap (1 = identical, 0 = nothing shared) | H6 |
| Holm correction | Makes p-values stricter because six tests are run at once | All six pre-stated tests |

### 0.2 Glossary (plain words)
- **Named / mention:** the retailer's name appears in the answer text. We do not judge whether the advice is good or bad.
- **Mention rate:** the percentage of answers that name a retailer. Example: 15 of 100 answers name Sephora, so the rate is 15%.
- **95% confidence interval (CI):** the range in which the true rate probably lies. Wide range = less certain. Small groups give wide ranges.
- **p-value:** how surprising the result would be if there were *no real difference*. Small p (below 0.05) means the difference is probably real. It does **not** say the difference is large or important.
- **Gap / effect size:** how big the difference is, in percentage points.
- **Segment:** a slice of the data, such as one AI app or one category.
- **Batched chat:** many questions pasted one after another into one long chat. Earlier answers can influence later ones, so this is a weakness (see D2).
- **Leakage:** using something as an input that is only known *after* the answer. It makes a model look better than it is.
- **Pre-stated hypothesis:** a prediction written down before looking at the results.

### 0.3 Business decision, question and hypotheses
**Business decision.** Sephora India's marketing and digital team must choose which content and product-feed fixes to make first, so that AI shopping assistants name Sephora India when shoppers ask for beauty products.

**Analytics question.** In our panel of AI answers, how often are Sephora India, Nykaa and Tira named and linked, and does this change by AI app, question type, product category, language or collection method?

**Hypotheses stated before the analysis.** H1 to H6 were written on **30 October 2026** (`docs/HYPOTHESES.md`, tag `hypotheses-v1`), before the larger data-v1.0 file existed. They are used **word for word**.

| # | Hypothesis (expected direction) | Business question it answers | Test |
|---|---|---|---|
| H1 | In unbranded prompts, Nykaa is named in a larger share of answers than Sephora India | Are we behind the main competitor in AI answers? | McNemar |
| H2 | Sephora India is named more often when the shopper asks where to buy (retailer question) than when they ask for a product (need, budget or shortlist question) | Is our visibility a retailer problem or a product problem? | Fisher |
| H3 | Sephora India mention rate differs by AI app | Which app should we fix first? | Chi-square |
| H4 | Sephora India mention rate differs by category, and is higher for fragrance than for haircare | Where is our strongest and weakest category? | Chi-square, Fisher |
| H5 | When an answer links to a retailer, it links to Nykaa more often than to Sephora India | Do AI apps send traffic to us or to competitors? | McNemar |
| H6 | The same question on the same app gives different cited websites across repeat runs (overlap below 1) | How many runs per question do we need? | Jaccard |

**Two exploratory questions added after the D2 audit** (not pre-stated, so labelled *exploratory*):

| # | Question | Why it matters | Test |
|---|---|---|---|
| E1 | Does the Sephora mention rate differ between English and Hinglish questions? | Hinglish is under-represented (about 28% against a 40% plan) | Fisher |
| E2 | Does it differ between fresh chats / API runs and long batched chats? | 87.5% of rows come from batched chats | Fisher |

**Honesty note.** The team had already seen early partial data before 30 October, and the D2 audit summary of data-v1.0 before this notebook. The hypotheses are therefore *stated before this analysis*, not formally pre-registered. Their wording was not changed after seeing data-v1.0. Six pre-stated tests are run, so p-values are also shown after Holm correction.

### 0.4 The data
One row = **one answer from one AI app to one question**. The file has 775 rows and 48 columns (19 carried from the raw workbook, 29 added in the D2 cleaning). Nothing was deleted in D2: weak rows are *flagged*, so we can choose which rows to use.

| Role | Variables | Why they matter |
|---|---|---|
| **Outcome** (what we measure) | `sephora_named`, `nykaa_named`, `tira_named`, `purplle_named` (yes/no per answer); `n_urls` and the link flags (which websites the links point to) | The thing the business cares about |
| **Segments** (how we slice) | `engine` (AI app), `question_type` (need, budget, shortlist, where to buy), `category` (foundation, fragrance, ...), `language` (English or Hinglish) | Where the outcome differs |
| **Collection set-up** (possible bias) | `collector`, `collection_method` (single chat, API, batched chat), `plan_group`, `logged_in`, run date | Can create differences that are not real |
| **Quality flags** | `answer_suspect`, `same_text_as_earlier_row`, `dup_run_key`, `prompt_match_low`, `words_outlier` | Decide which rows are trusted |
| **Grouping keys** | `prompt_id`, `base_id` (English and Hinglish twins share one) | Keep repeats of one question together |
| **Analysis-set flags** | `use_in_model`, `use_strict` | Say which rows are used |

**Rule for later (D4):** only information known *before* the answer can be a model input. App, language, question type and category qualify. `nykaa_named`, `tira_named` and `sephora_first_pos` come from the answer text and would leak the result.
""")
md("""
## Stage 1. Setup: libraries and settings
Every library is imported here, once, with a note on what it is used for. The settings (seed, labels, colours) are also kept here so they are easy to find and change.
""")
code('''
# ---------- Standard Python ----------
import json                                   # save the results as a .json file
import re                                     # find web links inside answer text
import csv                                    # read the data dictionary file
import hashlib                                # SHA-256 checksum, to prove the data file is the D2 file
from pathlib import Path                      # file and folder paths
from urllib.parse import urlparse             # turn a link into its website name
from importlib.metadata import version        # print library versions

# ---------- Data handling ----------
import numpy as np                            # numbers, arrays, random sampling
import pandas as pd                           # tables (DataFrames)

# ---------- Statistics ----------
from scipy import stats                                          # Fisher exact test, chi-square test
from statsmodels.stats.proportion import proportion_confint      # Wilson confidence interval
from statsmodels.stats.contingency_tables import mcnemar         # McNemar test
from statsmodels.stats.multitest import multipletests            # Holm correction

# ---------- Charts ----------
import matplotlib.pyplot as plt               # all charts

# ---------- Showing things in the notebook ----------
from IPython.display import display, Markdown, Image

# ---------- Excel output (Stage 12) ----------
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

print({lib: version(lib) for lib in ["pandas", "numpy", "scipy", "statsmodels", "matplotlib", "openpyxl"]})
''')
code('''
# ---------- Settings ----------
SEED = 42                                     # fixed seed: the random parts (bootstrap, permutation) give the same numbers every run
rng = np.random.default_rng(SEED)
FIG_DIR = Path("figs"); FIG_DIR.mkdir(exist_ok=True)       # charts are saved here
R = {}                                        # results dictionary: every number used in the summary PDF is stored here

ENGINE_ORDER = ["chatgpt", "claude", "gemini", "google_ai_mode", "perplexity"]
ENGINE_LABEL = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini", "google_ai_mode": "Google AI Mode", "perplexity": "Perplexity"}
BRANDS = ["sephora", "nykaa", "tira", "purplle"]
LINK_SITES = {"sephora": "sephora.", "nykaa": "nykaa.", "tira": "tirabeauty.", "purplle": "purplle.", "amazon": "amazon.", "myntra": "myntra."}

# Chart colours (documents stay black and white; charts may be coloured)
NAVY, INDIGO, LAVENDER, ORANGE, GREY, PEACH = "#2b3a67", "#5568d3", "#9d85dc", "#ff6a00", "#9aa8cc", "#f4b79f"
BRAND_COLOR = {"sephora": ORANGE, "nykaa": INDIGO, "tira": LAVENDER, "purplle": GREY}

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a93b0",
                     "axes.labelcolor": NAVY, "xtick.color": NAVY, "ytick.color": NAVY, "axes.titlecolor": NAVY,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 110})
pd.set_option("display.width", 160); pd.set_option("display.max_columns", 30)
ERR = dict(lw=.8, capsize=2, ecolor=NAVY)     # style of the confidence-interval lines on bars
''')
md("""
## Stage 2. Load the clean data and verify it
The input is the cleaned dataset from D2 (`data-v1.0`). Before using it, the notebook checks that the file is exactly the one recorded in the D2 checksum file. If anyone had changed even one character, the checksum would not match and the notebook would stop.
""")
code('''
# Where might the data folder be? (depends on where the notebook is run from)
CANDIDATES = [Path("../d2_data_audit/data/processed/data-v1.0"), Path("data/processed/data-v1.0"), Path("../data/processed/data-v1.0")]
DATA_DIR = next((p for p in CANDIDATES if (p / "responses_clean_v1.0.csv").exists()), None)
assert DATA_DIR is not None, "Cannot find data-v1.0. Run this notebook from deliverables/d3_eda/ inside the repository."

# Checksum check: the SHA-256 of the file must appear in D2's CHECKSUMS.sha256
CLEAN_FILE = DATA_DIR / "responses_clean_v1.0.csv"
checksum = hashlib.sha256(CLEAN_FILE.read_bytes()).hexdigest()
assert checksum in (DATA_DIR.parent.parent / "CHECKSUMS.sha256").read_text(), "Checksum mismatch: this is not the D2 file."

# Read everything as text first, then set the right type for each column
raw = pd.read_csv(CLEAN_FILE, dtype=str, keep_default_na=False)
assert len(raw) == 775 and raw["run_id"].is_unique
BOOL_COLUMNS = ["is_hinglish", "is_panel_question", "prompt_match_low", "answer_suspect", "citations_present", "sephora_named", "nykaa_named",
                "tira_named", "purplle_named", "same_text_as_earlier_row", "dup_run_key", "use_strict"]
INT_COLUMNS = ["answer_words", "answer_chars", "n_urls", "n_domains", "n_retailers_named", "run_no"]
for col in BOOL_COLUMNS: raw[col] = raw[col].eq("TRUE")
for col in INT_COLUMNS: raw[col] = raw[col].astype(int)
raw["sephora_first_pos"] = pd.to_numeric(raw["sephora_first_pos"], errors="coerce")

print("Checksum matches D2:", checksum[:16], "...  | rows:", len(raw), "| columns:", raw.shape[1])
raw[["run_id", "engine", "language", "question_type", "category", "sephora_named", "nykaa_named", "use_in_model"]].head()
''')
md("""
## Stage 3. Prepare the data: extra columns and analysis sets

**Extra columns.** The D2 file keeps the copied citation links as raw text. For H5 and H6 we need the *website name* in each link (for example `nykaa.com`), so we extract it here. We also add two simple groupings.

**Analysis sets.** Not every row should be used for every test:
- **Analysis set (706 rows):** panel questions that do not name a retailer in the question text (rule fixed in D2: `use_in_model = yes`). 30 rows answer off-panel questions and 39 rows answer questions that name a retailer (that would give away the answer).
- **Strict set (640 rows):** the analysis set without repeated text and non-answers.
- **Fresh/API set (89 rows):** only rows not from long batched chats. It is small, so its numbers are rough.
""")
code('''
URL_PATTERN = re.compile(r"https?://[^\\s,;<>\\"'\\)\\]]+")        # what a web link looks like

def website_names(citation_text):
    # Return the list of website names found in the copied citation links of one answer
    return sorted({urlparse(u.rstrip(".,")).netloc.lower().replace("www.", "") for u in URL_PATTERN.findall(citation_text)})

df = raw.copy()
df["websites"] = df["citation_urls"].map(website_names)
for key, text in LINK_SITES.items():                       # one True/False column per retailer: does any link point to it?
    df["link_" + key] = df["websites"].map(lambda sites, t=text: any(t in s for s in sites))

# "retailer question" = where to buy; "product question" = need, budget or shortlist
df["question_group"] = df["question_type"].map(lambda q: "retailer question" if q == "where_to_buy" else ("product question" if q in ("need", "budget", "shortlist") else q))
df["fresh_or_batched"] = df["response_status"].map(lambda s: "batched chat" if s == "contaminated" else "fresh chat or API")

# The analysis sets
m = df[df["use_in_model"] == "yes"].copy()                # main analysis set
strict = m[m["use_strict"]]                               # stricter set
fresh = m[m["response_status"] != "contaminated"]         # fresh chat or API only
panel = df[df["is_panel_question"]]

populations = pd.DataFrame([("All rows in data-v1.0", len(df), "Everything D2 produced; nothing was deleted"),
                            ("Panel-question rows", len(panel), "Drops 30 rows that answer off-panel questions"),
                            ("Analysis set (use_in_model = yes)", len(m), "Also drops 39 rows whose question names a retailer"),
                            ("Strict set (use_strict = TRUE)", len(strict), "Also drops repeated text and non-answers"),
                            ("Fresh chat or API rows only", len(fresh), "Only rows not from long batched chats")],
                           columns=["Population", "Rows", "What is left out"])
R.update(sha256=checksum, n_all=len(df), n_model=len(m), n_strict=len(strict), n_fresh=len(fresh))
populations
''')
md("""
## Stage 4. Toolbox: the statistical functions and chart helpers
These small functions are defined once here and used in the later stages. Each has a comment saying what it does.
""")
code('''
# ---------- Statistics helpers ----------
def wilson_ci(successes, n):
    # Share in % with a 95% Wilson confidence interval. Returns (share, low, high)
    low, high = proportion_confint(successes, n, method="wilson")
    return 100 * successes / n, 100 * low, 100 * high

def fmt_p(p):
    # Readable p-value text
    if p is None or np.isnan(p): return "n/a"
    return "< 0.001" if p < 0.001 else f"{p:.3f}"

def pct_text(k, n):
    p, lo, hi = wilson_ci(k, n)
    return f"{p:.1f}% (95% CI {lo:.1f} to {hi:.1f}; {k}/{n})"

def mcnemar_paired(a, b):
    # Is b True more often than a on the SAME rows? a and b are True/False arrays.
    # Returns (p-value, only_a, only_b, 2x2 table). Only the rows where a and b disagree matter.
    only_a, only_b = int((a & ~b).sum()), int((~a & b).sum())
    table = [[int((a & b).sum()), only_a], [only_b, int((~a & ~b).sum())]]
    return float(mcnemar(np.array(table), exact=True).pvalue), only_a, only_b, table

def fisher_2x2(k1, n1, k2, n2, alternative="two-sided"):
    # Fisher exact test comparing two groups: k yes-answers out of n. Returns (odds ratio, p-value)
    odds, p = stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]], alternative=alternative)
    return float(odds), float(p)

def _chi2_statistic(group_index, outcome, n_groups):
    n = np.bincount(group_index, minlength=n_groups)                       # answers per group
    s = np.bincount(group_index, weights=outcome, minlength=n_groups)      # yes-answers per group
    p = outcome.mean()
    return float((((s - n * p) ** 2) / (n * p) + (((n - s) - n * (1 - p)) ** 2) / (n * (1 - p))).sum())

def chi2_with_permutation(groups, outcome, n_perm=10000):
    # Chi-square test of "the rate differs by group", plus a permutation p-value (shuffle the labels n_perm times),
    # which stays reliable when some groups are small.
    labels, g = np.unique(groups, return_inverse=True)
    y = np.asarray(outcome, dtype=float); k = len(labels)
    observed = _chi2_statistic(g, y, k)
    table = np.array([[np.sum((g == i) & (y == 1)), np.sum((g == i) & (y == 0))] for i in range(k)])
    chi2, p, dof, expected = stats.chi2_contingency(table, correction=False)
    hits = sum(_chi2_statistic(g, rng.permutation(y), k) >= observed - 1e-9 for _ in range(n_perm))
    return dict(chi2=float(chi2), p=float(p), p_perm=(hits + 1) / (n_perm + 1), dof=int(dof), min_expected=float(expected.min()))

def cluster_bootstrap_gap(a, b, cluster_ids, n_boot=5000):
    # Gap (b minus a, in percentage points) with a 95% interval. We resample whole QUESTIONS (clusters), because the
    # same question is asked many times and its rows are not independent.
    ids = np.asarray(cluster_ids); unique = np.unique(ids)
    rows = {u: np.where(ids == u)[0] for u in unique}
    gaps = []
    for _ in range(n_boot):
        idx = np.concatenate([rows[u] for u in rng.choice(unique, len(unique))])
        gaps.append(100 * (b[idx].mean() - a[idx].mean()))
    low, high = np.percentile(gaps, [2.5, 97.5])
    return float(100 * (b.mean() - a.mean())), float(low), float(high)

def jaccard(first, second):
    # Overlap of two lists of websites: shared / total. 1 = identical, 0 = nothing shared
    union = set(first) | set(second)
    return len(set(first) & set(second)) / len(union) if union else np.nan

def rate_table(data, group_col, order=None, outcome="sephora_named"):
    # Table of yes/no counts and % per group
    t = pd.crosstab(data[group_col], data[outcome]).reindex(columns=[True, False], fill_value=0)
    t.columns = ["Sephora named", "not named"]
    if order is not None: t = t.reindex(order)
    t["rows"] = t.sum(axis=1)
    t["% named"] = (100 * t["Sephora named"] / t["rows"]).round(1)
    return t

# ---------- Chart helpers ----------
def save_and_show(fig, name):
    # Save the chart as a PNG in figs/ and show it here
    fig.savefig(FIG_DIR / name, dpi=200, bbox_inches="tight")
    plt.show()

def figure_title(fig, text):
    fig.suptitle(text, x=0.01, ha="left", fontsize=10, fontweight="bold", color=NAVY, y=1.04)

def bars_with_ci(ax, labels, successes, totals, colors, ymax, show_n=True):
    # One bar per group with a 95% confidence interval and a label on top
    for i, (k, n) in enumerate(zip(successes, totals)):
        p, lo, hi = wilson_ci(int(k), int(n))
        ax.bar(i, p, color=colors[i], width=.6, yerr=[[p - lo], [hi - p]], error_kw=ERR)
        ax.text(i, hi + ymax * .03, f"{p:.0f}%" + (f"\\nn={int(n)}" if show_n else ""), ha="center", fontsize=7.5)
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, fontsize=8); ax.set_ylim(0, ymax)
    ax.set_ylabel("% of answers naming Sephora")

def stacked_bars(ax, table, columns, colors, labels, show_names=True):
    # Horizontal stacked bars, one bar per row of the table
    left = np.zeros(len(table))
    for col, color, lab in zip(columns, colors, labels):
        values = table[col].values if col in table else np.zeros(len(table))
        ax.barh(list(table.index), values, left=left, color=color, height=.6, label=lab); left += values
    ax.invert_yaxis(); ax.legend(frameon=False, fontsize=7.5, loc="lower right")
    if not show_names: ax.set_yticklabels([])
    return left
''')
md("""
## Stage 5. Who is in the sample? (representativeness and bias checks, repeated on the cleaned data)

**What we are asking.** Before testing anything: does the sample cover apps, languages and collectors fairly? Any gap limits what the later tests can say. A difference between apps, for example, could really be a difference between collectors or collection methods.

**How to read Figure 1.** Each bar is one AI app. The first panel splits rows by language, the second by how they were collected, the third by who collected them. A fair sample would have similar colour mixes in every bar. Different mixes mean the groups are not comparable like for like.
""")
code('''
# Tables: rows per AI app, split by another column
def engine_by(data, column):
    t = pd.crosstab(data["engine"], data[column]).reindex(ENGINE_ORDER)
    t["total"] = t.sum(axis=1)
    return t.rename(index=ENGINE_LABEL)

by_language = engine_by(m, "language")
by_method = engine_by(m, "collection_method")
by_collector = pd.crosstab(m["collector"], m["engine"])[ENGINE_ORDER]
by_collector["total"] = by_collector.sum(axis=1)
by_collector["% of rows"] = (100 * by_collector["total"] / by_collector["total"].sum()).round(1)
by_collector = by_collector.rename(columns=ENGINE_LABEL)

# Figure 1
fig, ax = plt.subplots(1, 3, figsize=(10.5, 3.1))
totals = stacked_bars(ax[0], by_language, ["en", "hinglish"], [INDIGO, ORANGE], ["English", "Hinglish"])
for i, v in enumerate(totals): ax[0].text(v + 3, i, int(v), va="center", fontsize=8)
ax[0].set_title("Rows by AI app and language")
stacked_bars(ax[1], by_method, ["single_chat", "api", "batched_chat"], [INDIGO, LAVENDER, ORANGE], ["Single chat", "API", "Batched chat"], show_names=False)
ax[1].set_title("Rows by AI app and collection method")
collector_by_app = by_collector.drop(columns=["total", "% of rows"]).T.reindex(list(by_language.index))
stacked_bars(ax[2], collector_by_app, list(collector_by_app.columns), [INDIGO, LAVENDER, PEACH], list(collector_by_app.columns), show_names=False)
ax[2].set_title("Rows by AI app and collector")
figure_title(fig, "Figure 1. Who is in the sample: apps, language, collection method and collectors")
plt.tight_layout(); save_and_show(fig, "fig01_representativeness.png")
''')
code('''
display(Markdown("**Table 5.1 Rows by AI app and language**")); display(by_language)
display(Markdown("**Table 5.2 Rows by AI app and collection method**")); display(by_method)
display(Markdown("**Table 5.3 Rows by collector and AI app**")); display(by_collector)

missing = pd.DataFrame({"rows": pd.Series({"run date missing": (df.run_date_precision == "none").sum(),
                                           "model version not recorded": (df.model_status == "not_recorded").sum(),
                                           "plan unknown": (df.plan_group == "unknown").sum(),
                                           "login unknown": (df.logged_in == "unknown").sum(),
                                           "no citation link copied": (df.n_urls == 0).sum()})})
missing["% of all rows"] = (100 * missing["rows"] / len(df)).round(1)
display(Markdown("**Table 5.4 Missing set-up information (all 775 rows)**")); display(missing)

# Headline numbers, kept for the text and the summary PDF
top_collector = df["collector"].value_counts()
R["rep"] = dict(hinglish_pct=round(100 * m["is_hinglish"].mean(), 1), hinglish_planned_pct=40,
                batched_pct=round(100 * (df.collection_method == "batched_chat").mean(), 1),
                perplexity_questions=int(panel[panel.engine == "perplexity"]["prompt_id"].nunique()),
                top_collector=top_collector.index[0], top_collector_pct=round(100 * top_collector.iloc[0] / len(df), 1),
                rows_by_engine={ENGINE_LABEL[e]: int((m.engine == e).sum()) for e in ENGINE_ORDER})
rep = R["rep"]
display(Markdown(
    f"**What we found.** Hinglish is **{rep['hinglish_pct']}%** of the analysis set (plan: {rep['hinglish_planned_pct']}%). "
    f"Perplexity covers only **{rep['perplexity_questions']} of 40** questions and has **{rep['rows_by_engine']['Perplexity']}** rows. "
    f"**{rep['batched_pct']}%** of all rows come from batched chats. One collector ({rep['top_collector']}) supplied **{rep['top_collector_pct']}%** of rows. "
    "So app, collector, plan type and collection method are mixed together. **So what:** treat app differences as *indicative*, and keep app, collector and method as controls in D4."))
''')
md("""
## Stage 6. Distributions: what do the answers look like?

**What we are asking.** Before any test: how often is each retailer named, how long are the answers, and where in the answer does Sephora appear?

**How to read Figure 2.** *Left:* each bar is the share of answers naming that retailer; the thin line is the 95% confidence interval. *Middle:* each box shows the middle half of answer lengths for one app (the line inside is the median); the scale is logarithmic because lengths vary a lot. *Right:* for answers that name Sephora, how far into the answer the first mention is (0 = start, 1 = end).
""")
code('''
# Share of answers naming each retailer, with a 95% interval
rates = {}
for b in BRANDS:
    k = int(m[b + "_named"].sum()); p, lo, hi = wilson_ci(k, len(m))
    rates[b] = dict(k=k, n=len(m), pct=round(p, 1), low=round(lo, 1), high=round(hi, 1))
R["rates"] = rates

# Figure 2
fig, ax = plt.subplots(1, 3, figsize=(10.5, 3.2), gridspec_kw={"width_ratios": [1, 1.25, 1.1]})
for i, b in enumerate(BRANDS):                                    # left: mention rate per retailer
    r = rates[b]
    ax[0].bar(i, r["pct"], color=BRAND_COLOR[b], width=.6, yerr=[[r["pct"] - r["low"]], [r["high"] - r["pct"]]], error_kw=ERR)
    ax[0].text(i, r["high"] + 1.5, f"{r['pct']}%", ha="center", fontsize=8)
ax[0].set_xticks(range(4)); ax[0].set_xticklabels([b.title() for b in BRANDS]); ax[0].set_ylim(0, 56)
ax[0].set_ylabel("% of answers naming the retailer"); ax[0].set_title("Nykaa is named ~3x more")

lengths = [np.log10(m[m.engine == e].answer_words.clip(lower=1)) for e in ENGINE_ORDER]      # middle: answer length by app
boxes = ax[1].boxplot(lengths, patch_artist=True, widths=.55, showfliers=False, medianprops=dict(color=NAVY))
for box in boxes["boxes"]: box.set_facecolor("#dfe5fb"); box.set_edgecolor(INDIGO)
ax[1].set_xticklabels([ENGINE_LABEL[e].replace(" ", "\\n") for e in ENGINE_ORDER], fontsize=7.5)
ax[1].set_yticks(np.log10([30, 100, 300, 1000])); ax[1].set_yticklabels([30, 100, 300, 1000])
ax[1].set_ylabel("Answer length (words, log scale)"); ax[1].set_title("Answer length by app")

position = m.loc[m.sephora_named, "sephora_first_pos"].dropna()                               # right: where Sephora first appears
ax[2].hist(position, bins=np.linspace(0, 1, 11), color=ORANGE, edgecolor="white")
ax[2].set_xlabel("Where Sephora first appears (0 = start, 1 = end)"); ax[2].set_ylabel("Answers"); ax[2].set_title("Sephora appears anywhere in the answer")
figure_title(fig, "Figure 2. Distributions: retailer mentions, answer length and position of the first Sephora mention")
plt.tight_layout(); save_and_show(fig, "fig02_distributions.png")

display(pd.DataFrame(rates).T[["k", "pct", "low", "high"]].rename(columns={"k": "answers naming it", "pct": "share %", "low": "CI low", "high": "CI high"}))
none_named = int((m.n_retailers_named == 0).sum())
medians = {ENGINE_LABEL[e]: m[m.engine == e].answer_words.median() for e in ENGINE_ORDER}
display(Markdown(
    f"**What we found.** Of {len(m)} answers, Nykaa is named in **{rates['nykaa']['pct']}%**, Sephora in **{rates['sephora']['pct']}%**, Tira in {rates['tira']['pct']}% and Purplle in {rates['purplle']['pct']}%. "
    f"{none_named} answers ({100*none_named/len(m):.0f}%) name none of Sephora, Nykaa or Tira. When Sephora is named, its first mention is spread over the whole answer (median position {position.median():.2f}). "
    "Median answer length by app (words): " + ", ".join(f"{k} {v:.0f}" for k, v in medians.items()) + ". "
    "**So what:** answer length belongs to the app, so it is not used as a predictor."))
''')
md("""
## Stage 7. Hypothesis tests: relationships and segments

Each test follows the same pattern: **the question in plain words, the test, the table, the chart, how to read it, the result, and what it means.** Verdict words: *supported* (expected direction and p < 0.05), *not supported*, or *partly supported*. The tests are run in the order H1 to H6 so that the random numbers (bootstrap, permutation) are repeatable.

### H1. Is Nykaa named more often than Sephora?
**In plain words.** For every answer we know whether it named Sephora and whether it named Nykaa. The McNemar test looks only at answers where the two *disagree* (named one but not the other) and asks whether one side wins more often than chance. The bootstrap gives a range for the size of the gap, resampling whole questions because the same question is asked many times.
""")
code('''
sephora, nykaa = m["sephora_named"].values, m["nykaa_named"].values
p1, only_sephora, only_nykaa, table1 = mcnemar_paired(sephora, nykaa)
gap, gap_low, gap_high = cluster_bootstrap_gap(sephora, nykaa, m["base_id"].values)
ahead = int(sum(m[m.engine == e].nykaa_named.mean() > m[m.engine == e].sephora_named.mean() for e in ENGINE_ORDER))
verdict1 = "supported" if gap > 0 and p1 < .05 else "not supported"

display(pd.DataFrame(table1, index=["Sephora named", "Sephora not named"], columns=["Nykaa named", "Nykaa not named"]))
display(Markdown(f"**Result.** Nykaa is named in {pct_text(int(nykaa.sum()), len(m))}; Sephora in {pct_text(int(sephora.sum()), len(m))}. "
                 f"Answers naming only Nykaa: **{only_nykaa}**; only Sephora: **{only_sephora}**. McNemar p {fmt_p(p1)}. "
                 f"Gap = **{gap:.1f} percentage points** (bootstrap over questions: {gap_low:.1f} to {gap_high:.1f}). Nykaa is ahead on **{ahead} of 5** apps. **Verdict: {verdict1}.**"))
R["H1"] = dict(gap=round(gap, 1), gap_ci=[round(gap_low, 1), round(gap_high, 1)], only_s=only_sephora, only_n=only_nykaa, p=p1, ahead=ahead)
tests = [dict(id="H1", test="Paired McNemar", statistic=f"{only_nykaa} Nykaa-only vs {only_sephora} Sephora-only", effect=f"gap {gap:.1f} points", p=p1, verdict=verdict1)]
''')
md("""
**So what.** Sephora is far behind its main competitor in unbranded answers. The first goal is to be named at all in product answers, not to win a head-to-head comparison. Figure 2 (left) shows the same gap, and Stage 9 repeats it on stricter subsets.

### H2. Is Sephora named more when shoppers ask *where to buy*?
**In plain words.** Two kinds of question: *retailer questions* ("where can I buy ...?") and *product questions* (need, budget or shortlist: "which foundation ...?"). The Fisher test compares Sephora's rate between the two kinds.

**How to read Figure 3.** Each bar is a question type; the orange bar is "where to buy". The thin line is the 95% interval, and n is the number of answers.
""")
code('''
two_kinds = m[m.question_group.isin(["retailer question", "product question"])]
table2 = rate_table(two_kinds, "question_group")
ret, prod = table2.loc["retailer question"], table2.loc["product question"]
odds2, p2 = fisher_2x2(int(ret["Sephora named"]), int(ret["rows"]), int(prod["Sephora named"]), int(prod["rows"]))
by_type = m.groupby("question_type")["sephora_named"].agg(["sum", "count"]).reindex(["need", "budget", "shortlist", "where_to_buy"])
verdict2 = "supported" if p2 < .05 and ret["% named"] > prod["% named"] else "not supported"

fig, ax = plt.subplots(figsize=(5.6, 3.0))
bars_with_ci(ax, ["need", "budget", "shortlist", "where to buy"], by_type["sum"], by_type["count"], [INDIGO, INDIGO, INDIGO, ORANGE], 118)
ax.set_title("Figure 3. Sephora is named when shoppers ask WHERE to buy, rarely WHAT to buy", fontsize=8.5)
save_and_show(fig, "fig03_question_type.png")

display(table2)
display(Markdown(f"**Result.** Retailer questions: **{ret['% named']:.1f}%** ({int(ret['Sephora named'])}/{int(ret['rows'])}); product questions: **{prod['% named']:.1f}%** ({int(prod['Sephora named'])}/{int(prod['rows'])}). "
                 f"Fisher p {fmt_p(p2)}. The gap is very large, but only {int(ret['rows'])} answers are retailer questions. **Verdict: {verdict2}.**"))
R["H2"] = dict(retailer=[int(ret["Sephora named"]), int(ret["rows"])], product=[int(prod["Sephora named"]), int(prod["rows"])], p=p2,
               by_type={k: [int(v["sum"]), int(v["count"])] for k, v in by_type.iterrows()})
tests.append(dict(id="H2", test="Fisher exact", statistic=f"odds ratio {odds2:.0f} (retailer vs product)", effect=f"{ret['% named']:.0f}% vs {prod['% named']:.0f}%", p=p2, verdict=verdict2))
''')
md("""
**So what.** Shoppers who already ask for a store get Sephora. Shoppers who ask *what to buy* mostly do not. Visibility is a **product-answer problem**: fix product pages, product feeds and reviews first, not brand pages.

### H3. Does the Sephora rate differ by AI app?
**In plain words.** The chi-square test asks whether the five apps have the same underlying rate. The permutation test repeats the check by shuffling the app labels 10,000 times, which stays reliable when a group (Perplexity) is small.

**How to read Figure 4.** One bar per app, with its 95% interval. Overlapping lines mean two apps may not truly differ.
""")
code('''
table3 = rate_table(m, "engine", ENGINE_ORDER)
res3 = chi2_with_permutation(m["engine"].values, m["sephora_named"].values)
verdict3 = "supported" if res3["p"] < .05 else "not supported"

fig, ax = plt.subplots(figsize=(5.6, 3.0))
bars_with_ci(ax, [ENGINE_LABEL[e].replace(" ", "\\n") for e in ENGINE_ORDER], table3["Sephora named"], table3["rows"], [INDIGO] * 5, 40)
ax.set_title("Figure 4. Sephora mention rate by AI app (with 95% intervals)", fontsize=9)
save_and_show(fig, "fig04_engine.png")

display(table3.rename(index=ENGINE_LABEL))
display(Markdown(f"**Result.** Rates run from **{table3['% named'].min():.1f}%** to **{table3['% named'].max():.1f}%**. Chi-square = {res3['chi2']:.1f}, p {fmt_p(res3['p'])} "
                 f"(permutation p {fmt_p(res3['p_perm'])}); smallest expected count {res3['min_expected']:.1f}. **Verdict: {verdict3}.** "
                 f"Caution: apps differ in collector, plan and collection method, and Perplexity has only {int(table3.loc['perplexity', 'rows'])} rows."))
R["H3"] = dict(chi2=round(res3["chi2"], 1), p=res3["p"], p_perm=res3["p_perm"], min_expected=round(res3["min_expected"], 1),
               rates={ENGINE_LABEL[e]: float(table3.loc[e, "% named"]) for e in ENGINE_ORDER})
tests.append(dict(id="H3", test="Chi-square (4 df)", statistic=f"chi2 = {res3['chi2']:.1f}", effect=f"{table3['% named'].min():.0f}% to {table3['% named'].max():.0f}%", p=res3["p"], verdict=verdict3))
''')
md("""
**So what.** Apps behave differently, so prioritise by how much shoppers use each app. Keep the app as a model input in D4. Do not rank Perplexity: it has too few rows. Remember Stage 5: app is mixed with collector, plan and method.

### H4. Does the rate differ by category, and is fragrance higher than haircare?
**In plain words.** Same idea as H3, but across product categories (retailer-type questions are excluded because they are a different kind of question). A separate one-sided Fisher test checks the specific fragrance-versus-haircare claim.

**How to read Figure 5.** One bar per category; the orange bars are the two categories named in H4.
""")
code('''
products = m[m.category != "retailer"]
table4 = rate_table(products, "category").sort_values("% named", ascending=False)
res4 = chi2_with_permutation(products["category"].values, products["sephora_named"].values)
frag_k, frag_n = int(table4.loc["fragrance", "Sephora named"]), int(table4.loc["fragrance", "rows"])
hair_k, hair_n = int(table4.loc["haircare", "Sephora named"]), int(table4.loc["haircare", "rows"])
_, p4_frag = fisher_2x2(frag_k, frag_n, hair_k, hair_n, alternative="greater")
verdict4 = "supported" if (res4["p"] < .05 and p4_frag < .05) else ("partly supported" if (res4["p"] < .05 or p4_frag < .05) else "not supported")

fig, ax = plt.subplots(figsize=(5.6, 3.0))
colors = [ORANGE if c in ("fragrance", "haircare") else INDIGO for c in table4.index]
bars_with_ci(ax, [c.replace("_", "\\n") for c in table4.index], table4["Sephora named"], table4["rows"], colors, 40, show_n=False)
ax.set_title("Figure 5. Sephora mention rate by product category (orange = the two in H4)", fontsize=9)
save_and_show(fig, "fig05_category.png")

display(table4)
display(Markdown(f"**Result.** Across the 6 product categories chi-square = {res4['chi2']:.1f}, p {fmt_p(res4['p'])} (permutation p {fmt_p(res4['p_perm'])}). "
                 f"Fragrance {100*frag_k/frag_n:.1f}% ({frag_k}/{frag_n}) against haircare {100*hair_k/hair_n:.1f}% ({hair_k}/{hair_n}); one-sided Fisher p {fmt_p(p4_frag)}. **Verdict: {verdict4}.**"))
R["H4"] = dict(chi2=round(res4["chi2"], 1), p=res4["p"], p_perm=res4["p_perm"], fragrance=[frag_k, frag_n], haircare=[hair_k, hair_n], p_frag=p4_frag,
               rates={k: float(v) for k, v in table4["% named"].items()})
tests.append(dict(id="H4", test="Chi-square (5 df) + Fisher", statistic=f"chi2 = {res4['chi2']:.1f}; Fisher p {fmt_p(p4_frag)}",
                  effect=f"{table4['% named'].min():.0f}% to {table4['% named'].max():.0f}%", p=res4["p"], verdict=verdict4))
''')
md("""
**So what.** Category matters a lot. Some categories are almost invisible for Sephora (sunscreen, acne skincare) while foundation is the strongest. This tells the team where content fixes can start, and it makes category a key model input.

### H5. Do the links in answers go to Nykaa more than to Sephora?
**In plain words.** Only answers that copied at least one link can be used. For those, the McNemar test compares how often a Nykaa link and a Sephora link appear.

**How to read Figure 6.** Each bar is the share of link-carrying answers that include a link to that retailer.
""")
code('''
with_links = m[m.n_urls > 0]
link_sephora, link_nykaa = with_links["link_sephora"].values, with_links["link_nykaa"].values
p5, only_s5, only_n5, table5 = mcnemar_paired(link_sephora, link_nykaa)
link_counts = {k: int(with_links["link_" + k].sum()) for k in ["sephora", "nykaa", "tira", "purplle", "amazon", "myntra"]}
share_with_links = m.groupby("engine").apply(lambda g: round(100 * (g.n_urls > 0).mean(), 1)).reindex(ENGINE_ORDER)
verdict5 = "supported" if (link_nykaa.mean() > link_sephora.mean() and p5 < .05) else "not supported"

fig, ax = plt.subplots(figsize=(5.6, 3.0))
order = ["nykaa", "sephora", "amazon", "myntra", "tira", "purplle"]
values = [100 * link_counts[k] / len(with_links) for k in order]
ax.barh([k.title() for k in order], values, color=[INDIGO if k == "nykaa" else (ORANGE if k == "sephora" else GREY) for k in order], height=.6); ax.invert_yaxis()
for i, v in enumerate(values): ax.text(v + 1, i, f"{v:.0f}%", va="center", fontsize=8)
ax.set_xlim(0, 100); ax.set_xlabel(f"% of the {len(with_links)} answers that copied at least one link")
ax.set_title("Figure 6. Which retailers the copied links point to", fontsize=9)
save_and_show(fig, "fig06_links.png")

display(pd.DataFrame(table5, index=["Sephora link", "no Sephora link"], columns=["Nykaa link", "no Nykaa link"]))
display(Markdown(f"**Result.** Only **{len(with_links)} of {len(m)} answers ({100*len(with_links)/len(m):.0f}%)** copied a link (share with links by app: "
                 + ", ".join(f"{ENGINE_LABEL[e]} {v:.0f}%" for e, v in share_with_links.items()) + "). "
                 f"Among them Nykaa is linked in {100*link_nykaa.mean():.0f}% and Sephora in {100*link_sephora.mean():.0f}% (McNemar p {fmt_p(p5)}). **Verdict: {verdict5}.** "
                 "Caution: the link column is empty for most rows, and D2 could not tell 'no link shown' from 'link not copied'."))
R["H5"] = dict(n_with_links=len(with_links), share_with_links=round(100 * len(with_links) / len(m), 1), links=link_counts, p=p5, only_s=only_s5, only_n=only_n5,
               by_engine={ENGINE_LABEL[e]: float(v) for e, v in share_with_links.items()})
tests.append(dict(id="H5", test="Paired McNemar on links", statistic=f"{only_n5} Nykaa-only vs {only_s5} Sephora-only",
                  effect=f"{100*link_nykaa.mean():.0f}% vs {100*link_sephora.mean():.0f}%", p=p5, verdict=verdict5))
''')
md("""
**So what.** When AI apps send shoppers somewhere, it is mostly to a competitor. But link data is thin (most rows have no copied link), so it is useful as a signal and too weak to model.

### H6. Do repeat runs cite different websites?
**In plain words.** For the same question on the same app, we compare the websites cited in two different runs using the Jaccard overlap (1 = identical lists, 0 = nothing in common). We use the strict set so that copy-pasted duplicate answers do not create fake overlap of 1.

**How to read Figure 7.** Each bar counts pairs of runs with that overlap. The orange line is the average. Bars far left of 1 mean repeat runs disagree.
""")
code('''
linked = strict[strict.n_urls > 0]
overlaps, group_of = [], []
for (question, app), group in linked.groupby(["prompt_id", "engine"]):          # runs of the same question on the same app
    sites = list(group["websites"])
    for i in range(len(sites)):
        for j in range(i + 1, len(sites)):                                       # every pair of runs
            overlaps.append(jaccard(sites[i], sites[j])); group_of.append(f"{question}|{app}")
J = np.array(overlaps); groups = pd.Series(group_of); group_ids = groups.unique()
members = {g: np.where(groups.values == g)[0] for g in group_ids}
boot_means = [np.concatenate([J[members[g]] for g in rng.choice(group_ids, len(group_ids))]).mean() for _ in range(5000)]
j_low, j_high = np.percentile(boot_means, [2.5, 97.5])
verdict6 = "supported" if j_high < 0.8 else "not supported"

fig, ax = plt.subplots(figsize=(5.6, 3.0))
ax.hist(J, bins=np.linspace(0, 1, 11), color=INDIGO, edgecolor="white"); ax.axvline(J.mean(), color=ORANGE, lw=1.5)
ax.set_xlabel("Overlap of cited websites between two runs (1 = identical)"); ax.set_ylabel("Pairs of runs")
ax.set_title("Figure 7. Repeat runs of the same question cite different websites", fontsize=9)
save_and_show(fig, "fig07_repeat.png")

display(Markdown(f"**Result.** {len(J)} pairs of repeat runs ({len(group_ids)} question-by-app groups with links). Mean overlap **{J.mean():.2f}** (95% CI {j_low:.2f} to {j_high:.2f}); "
                 f"**{100*(J<1).mean():.0f}%** of pairs are not identical. **Verdict: {verdict6}.**"))
R["H6"] = dict(pairs=int(len(J)), groups=int(len(group_ids)), mean=round(float(J.mean()), 2), ci=[round(float(j_low), 2), round(float(j_high), 2)], share_lt1=round(float(100 * (J < 1).mean()), 1))
tests.append(dict(id="H6", test="Jaccard overlap + bootstrap CI", statistic=f"mean {J.mean():.2f}", effect=f"{100*(J<1).mean():.0f}% of pairs differ", p=float("nan"), verdict=verdict6))
''')
md("""
**So what.** One answer is not the truth. Any monitoring needs several runs per question, and in D4 all runs of one question (and its English and Hinglish twin) must stay in the same fold, otherwise the model sees the answer to its own test question.

### E1 and E2. Exploratory: language and collection method
**In plain words.** E1 asks whether Hinglish questions give different Sephora rates from English ones. E2 asks whether long batched chats give different rates from fresh chats or API runs. Both were added after the D2 audit, so they are *exploratory*.

**How to read Figure 8.** Two panels, two bars each, with 95% intervals.
""")
code('''
def two_group_test(column, a_label, b_label):
    # Fisher test comparing the Sephora rate of two groups defined by one column
    t = rate_table(m, column)
    ka, na = int(t.loc[a_label, "Sephora named"]), int(t.loc[a_label, "rows"])
    kb, nb = int(t.loc[b_label, "Sephora named"]), int(t.loc[b_label, "rows"])
    odds, p = fisher_2x2(ka, na, kb, nb)
    return t, [ka, na], [kb, nb], odds, p

t_lang, a1, b1, odds_e1, p_e1 = two_group_test("language", "en", "hinglish")
t_meth, a2, b2, odds_e2, p_e2 = two_group_test("fresh_or_batched", "fresh chat or API", "batched chat")
verdict_e1 = "no difference found" if p_e1 >= .05 else "difference found"
verdict_e2 = "no clear difference" if p_e2 >= .05 else "difference found"

fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
bars_with_ci(ax[0], ["English", "Hinglish"], [a1[0], b1[0]], [a1[1], b1[1]], [INDIGO, ORANGE], 32); ax[0].set_title("English vs Hinglish", fontsize=9)
bars_with_ci(ax[1], ["Fresh chat\\nor API", "Batched\\nchat"], [a2[0], b2[0]], [a2[1], b2[1]], [INDIGO, ORANGE], 32); ax[1].set_title("Fresh chat or API vs batched chat", fontsize=9)
ax[1].set_ylabel("")
figure_title(fig, "Figure 8. Exploratory checks: language and collection method")
plt.tight_layout(); save_and_show(fig, "fig08_language_method.png")

display(Markdown("**E1: English vs Hinglish**")); display(t_lang)
display(Markdown(f"English {100*a1[0]/a1[1]:.1f}% ({a1[0]}/{a1[1]}) vs Hinglish {100*b1[0]/b1[1]:.1f}% ({b1[0]}/{b1[1]}); Fisher p {fmt_p(p_e1)}. **Verdict: {verdict_e1}.** Exploratory: added after the D2 audit."))
display(Markdown("**E2: fresh chat or API vs batched chat**")); display(t_meth)
display(Markdown(f"Fresh chat or API {100*a2[0]/a2[1]:.1f}% ({a2[0]}/{a2[1]}) vs batched chat {100*b2[0]/b2[1]:.1f}% ({b2[0]}/{b2[1]}); Fisher p {fmt_p(p_e2)}. **Verdict: {verdict_e2}.** Exploratory: added after the D2 audit."))
R["E1"] = dict(a=a1, b=b1, p=p_e1); R["E2"] = dict(a=a2, b=b2, p=p_e2)
tests.append(dict(id="E1", test="Fisher exact", statistic=f"odds ratio {odds_e1:.2f}", effect=f"{100*a1[0]/a1[1]:.1f}% vs {100*b1[0]/b1[1]:.1f}%", p=p_e1, verdict=verdict_e1))
tests.append(dict(id="E2", test="Fisher exact", statistic=f"odds ratio {odds_e2:.2f}", effect=f"{100*a2[0]/a2[1]:.1f}% vs {100*b2[0]/b2[1]:.1f}%", p=p_e2, verdict=verdict_e2))
''')
md("""
**So what.** No language effect is found, but Hinglish is under-represented, so a small effect cannot be ruled out. Sephora's rate looks lower in fresh chats and API runs, but there are few such rows and the difference is not clear. Collection method must be a control in D4, and models should be run with and without batched rows.

## Stage 8. All tests together
Six tests were pre-stated, so their p-values are made stricter with the **Holm correction**. A verdict stays "supported" only if the corrected p-value is also below 0.05. The exploratory tests (E1, E2) and H6 (reported with an interval, not a p-value) are not corrected.
""")
code('''
results = pd.DataFrame(tests)
pre_stated = results[results["id"].str.startswith("H") & results["p"].notna()]
results["p_holm"] = results["id"].map(dict(zip(pre_stated["id"], multipletests(pre_stated["p"].values, method="holm")[1])))
results["p_text"] = results["p"].map(fmt_p)
results["p_holm_text"] = results["p_holm"].map(fmt_p)
results = results[["id", "test", "statistic", "effect", "p_text", "p_holm_text", "verdict"]]
R["tests"] = results.to_dict("records")
results.rename(columns={"p_text": "p", "p_holm_text": "p (Holm)"})
''')
md("""
## Stage 9. Robustness: does the main result survive stricter subsets?
**What we are asking.** The headline result is that Nykaa is named more than Sephora. Could that come from the known weaknesses of the data (repeated text, batched chats, one language)? We repeat the comparison on five subsets.

**How to read Figure 9.** Each group of bars is one subset; orange is Sephora, blue is Nykaa, purple is Tira. If the blue bar is clearly taller than the orange bar in every group, the result is robust.
""")
code('''
subsets = {"Analysis set": m, "Strict set": strict, "Fresh chat or API only": fresh,
           "English only": m[m.language == "en"], "Hinglish only": m[m.language == "hinglish"]}
rows = []
for name, part in subsets.items():
    row = {"subset": name, "rows": len(part)}
    for b in ["sephora", "nykaa", "tira"]: row[b.title() + " %"] = round(100 * part[b + "_named"].mean(), 1)
    row["Nykaa minus Sephora (points)"] = round(row["Nykaa %"] - row["Sephora %"], 1)
    rows.append(row)
robust = pd.DataFrame(rows); R["robust"] = robust.to_dict("records")

fig, ax = plt.subplots(figsize=(7.2, 3.0)); x, w = np.arange(len(robust)), .26
for j, (b, c) in enumerate([("Sephora", ORANGE), ("Nykaa", INDIGO), ("Tira", LAVENDER)]):
    ax.bar(x + (j - 1) * w, robust[b + " %"], w, color=c, label=b)
    for i, v in enumerate(robust[b + " %"]): ax.text(i + (j - 1) * w, v + .8, f"{v:.0f}", ha="center", fontsize=7)
ax.set_xticks(x); ax.set_xticklabels([f"{n}\\n(n={r})" for n, r in zip(robust["subset"], robust["rows"])], fontsize=7.5)
ax.set_ylabel("% of answers naming the retailer"); ax.set_ylim(0, 52); ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper right")
ax.set_title("Figure 9. Nykaa stays ahead of Sephora in every subset", fontsize=9.5)
save_and_show(fig, "fig09_robustness.png")

display(robust)
all_ahead = bool((robust["Nykaa minus Sephora (points)"] > 0).all())
display(Markdown(f"**What we found.** Nykaa is ahead of Sephora in **{'every' if all_ahead else 'not every'}** subset "
                 f"(gap {robust['Nykaa minus Sephora (points)'].min():.1f} to {robust['Nykaa minus Sephora (points)'].max():.1f} points). "
                 f"The fresh-chat or API subset has only {int(robust.loc[2, 'rows'])} rows, so its numbers are rough. Sephora's rate there ({robust.loc[2, 'Sephora %']}%) is lower than in the full set "
                 f"({robust.loc[0, 'Sephora %']}%), which is why batched chats must be tested in D4."))
''')
md("""
## Stage 10. Insight log
**Confidence levels.** *High* = large effect that holds in more than one subset. *Medium* = clear direction but small groups or mixed collection. *Low* = weak or exploratory. All numbers in the table are filled in by the code from the results above.
""")
code('''
H1, H2, H3, H5, H6, E1, E2 = R["H1"], R["H2"], R["H3"], R["H5"], R["H6"], R["E1"], R["E2"]
share = lambda k, n: 100 * k / n
insight_log = pd.DataFrame([
    (1, "Nykaa is named about 3 times as often as Sephora in unbranded answers",
     f"Nykaa {rates['nykaa']['pct']}% vs Sephora {rates['sephora']['pct']}% (n = {R['n_model']}); gap {H1['gap']} points, cluster CI {H1['gap_ci'][0]} to {H1['gap_ci'][1]}; Nykaa ahead on {H1['ahead']} of 5 apps; Figures 2, 9",
     "The first goal is to be named at all in product answers, not to win a head-to-head comparison.", "High"),
    (2, "Sephora is named when shoppers ask where to buy, and rarely when they ask what to buy",
     f"Retailer questions {share(*H2['retailer']):.0f}% ({H2['retailer'][0]}/{H2['retailer'][1]}) vs product questions {share(*H2['product']):.0f}% ({H2['product'][0]}/{H2['product'][1]}); Figure 3",
     "Visibility is a product-answer problem. Fix product pages, feeds and reviews first, not brand pages.", f"Medium (only {H2['retailer'][1]} retailer-question answers)"),
    (3, "The Sephora mention rate differs a lot by AI app",
     f"{min(H3['rates'].values()):.0f}% to {max(H3['rates'].values()):.0f}% across apps; chi-square {H3['chi2']}, p = {H3['p']:.3f}; Figure 4",
     f"Prioritise apps by usage. Keep app as a model input. Do not rank Perplexity (n = {rep['rows_by_engine']['Perplexity']}).", "Medium (app is mixed with collector, plan and method)"),
    (4, "Only about three answers in ten copy a link, and those links go to Nykaa far more than to Sephora",
     f"{H5['n_with_links']} of {R['n_model']} answers ({H5['share_with_links']}%) have a link; Nykaa linked in {share(H5['links']['nykaa'], H5['n_with_links']):.0f}% vs Sephora {share(H5['links']['sephora'], H5['n_with_links']):.0f}%; Figure 6",
     "Traffic from AI answers goes mainly to a competitor. Link data is too thin to model.", "Medium (link cell empty for most rows)"),
    (5, "One answer is not the truth: cited websites change between repeat runs",
     f"Mean overlap {H6['mean']} (95% CI {H6['ci'][0]} to {H6['ci'][1]}) over {H6['pairs']} pairs; Figure 7",
     "Any monitor needs several runs per question. Keep all runs of a question in the same fold in D4.", "Medium"),
    (6, "Sephora's rate looks lower in fresh chats and API runs than in batched chats",
     f"Fresh or API {share(*E2['a']):.1f}% (n = {E2['a'][1]}) vs batched {share(*E2['b']):.1f}% (n = {E2['b'][1]}); Fisher p = {E2['p']:.3f}; Figure 8",
     "Collection method is a possible bias. Keep it as a control and run models with and without batched rows.", "Low (exploratory, few fresh rows)"),
    (7, "Hinglish and English questions give similar Sephora rates, but Hinglish is under-represented",
     f"English {share(*E1['a']):.1f}% vs Hinglish {share(*E1['b']):.1f}%; Fisher p = {E1['p']:.2f}; Hinglish is {rep['hinglish_pct']}% of rows (plan 40%)",
     "No language effect found yet, but the data cannot rule out a small one. Add Hinglish runs.", "Low (exploratory)"),
], columns=["#", "Insight", "Evidence", "So what", "Confidence"])
insight_log.style.hide(axis="index").set_properties(**{"text-align": "left", "white-space": "pre-wrap"})
''')
md("""
## Stage 11. Save the results
The numbers are saved so the 2-page summary PDF is built from exactly what this notebook computed, and the insight log is saved as a table.
""")
code('''
with open("results_d3.json", "w") as f: json.dump(R, f, indent=1, sort_keys=True, default=str)
insight_log.to_csv("insight_log_d3_v1.csv", index=False)
print("Saved: results_d3.json, insight_log_d3_v1.csv and", len(list(FIG_DIR.glob("*.png"))), "charts in figs/")
''')
md("""
## Stage 12. Clean data spreadsheet (Excel)
This stage writes `ANCP_TO_clean_data_v1.0.xlsx`, a spreadsheet view of the clean data. The CSV in the repository stays the master copy; the spreadsheet is for reading, filtering and checking by hand.

| Sheet | Content |
|---|---|
| Read_Me | What the workbook is, how to filter the analysis set, colour legend |
| Clean_Data | The 775 rows; header colour = the job of the column |
| Data_Dictionary | Every column, its meaning and whether it is raw or added |
| Prompt_Panel | The 70 question versions |
| Analysis_Sets | How 775 rows become 706, 640 and 89 |
| Summary_Tables | Main EDA tables (retailer, app, category, question type, language, method) |
""")
code('''
# Which job each column does, in the order columns appear in the sheet (long texts last)
GROUPS = [
    ("Identity", "D9D9D9", ["run_id", "prompt_id", "base_id", "run_no"]),
    ("Set-up (how it was collected)", "DDEBF7", ["collector", "engine", "collection_method", "fresh_chat", "response_status", "source", "run_date_raw", "run_date_iso",
                                                  "run_date_precision", "model_version_used", "model_label", "model_status", "plan_tier", "plan_group", "logged_in"]),
    ("Question features", "E2EFDA", ["language", "is_hinglish", "question_type", "category", "is_panel_question", "question_names_brand"]),
    ("Outcome (what we measure)", "FCE4D6", ["sephora_named", "nykaa_named", "tira_named", "purplle_named", "n_retailers_named", "sephora_first_pos", "n_urls", "n_domains", "citations_present"]),
    ("Answer size and quality flags", "FFF2CC", ["answer_words", "answer_chars", "words_outlier", "answer_suspect", "prompt_match_score", "prompt_match_low",
                                                  "same_text_as_earlier_row", "same_text_group", "dup_run_key"]),
    ("Analysis sets", "E4DFEC", ["use_in_model", "use_strict", "exclusion_reason"]),
    ("Raw text", "EDEDED", ["citation_urls", "full_response_text"]),
]
NUMERIC = {"run_no", "n_retailers_named", "sephora_first_pos", "n_urls", "n_domains", "answer_words", "answer_chars", "prompt_match_score"}
BOOLEAN = set(BOOL_COLUMNS) | {"fresh_chat", "words_outlier", "question_names_brand"}
column_order = [c for _, _, cols in GROUPS for c in cols]
group_of_column = {c: (g, colour) for g, colour, cols in GROUPS for c in cols}
assert not set(raw.columns) - set(column_order), "A column is not placed in a group"

def cell_value(col, text):
    # Convert text from the CSV into a proper Excel value (number, TRUE/FALSE or text)
    if text == "": return None
    if col in BOOLEAN: return {"TRUE": True, "FALSE": False}.get(text, text)
    if col in NUMERIC:
        try: return float(text) if "." in text else int(text)
        except ValueError: return text
    return text[:32000] if isinstance(text, str) else text

def header_row(ws, row, names, fill="D9D9D9"):
    for j, name in enumerate(names, 1):
        c = ws.cell(row=row, column=j, value=name); c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor=fill)
        c.alignment = Alignment(wrap_text=True, vertical="center")

raw_text = pd.read_csv(CLEAN_FILE, dtype=str, keep_default_na=False)             # the CSV exactly as stored
prompts = pd.read_csv(DATA_DIR / "prompt_panel_v1.0.csv", dtype=str, keep_default_na=False)
# The D2 dictionary CSV has one row (run_id) with unquoted commas: join the pieces of its meaning back together
dictionary = {r[0]: [r[0], r[1], ", ".join(r[2:-2]), r[-2], r[-1]] for r in list(csv.reader(open(DATA_DIR / "data_dictionary_v1.0.csv", encoding="utf-8")))[1:]}

wb = Workbook()

# --- Sheet 1: Read_Me
ws = wb.active; ws.title = "Read_Me"
lines = ["Beyond the Search Bar: clean data spreadsheet",
         "Team O | Saba Gul (BA05051), Saurav Kumar (BA05053), Agnik Majumder (BA05006) | XIME Bangalore | ANCP capstone",
         "Version: data-v1.0 (made in D2). This is a spreadsheet view of responses_clean_v1.0.csv. The CSV in the repository is the master copy.",
         f"SHA-256 of the CSV this sheet was made from: {checksum}", "",
         "What one row is: one answer from one AI app to one question (775 rows, 48 columns). Nothing was deleted; weak rows are flagged, not removed.",
         "Which rows to use: filter use_in_model = yes for the main analysis set (706 rows). Use use_strict = TRUE for the stricter set (640 rows).", "",
         "Sheets: Clean_Data | Data_Dictionary | Prompt_Panel | Analysis_Sets | Summary_Tables", "",
         "Column colour legend (Clean_Data header)"]
for i, text in enumerate(lines, 1):
    ws.cell(row=i, column=1, value=text).alignment = Alignment(wrap_text=True, vertical="top")
ws["A1"].font = Font(bold=True, size=14); ws["A11"].font = Font(bold=True)
for i, (g, colour, cols) in enumerate(GROUPS, 12):
    ws.cell(row=i, column=1, value=f"{g}: {len(cols)} columns").fill = PatternFill("solid", fgColor=colour)
ws.column_dimensions["A"].width = 130

# --- Sheet 2: Clean_Data
ws = wb.create_sheet("Clean_Data")
for j, col in enumerate(column_order, 1):
    c = ws.cell(row=1, column=j, value=col); c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor=group_of_column[col][1])
    c.alignment = Alignment(wrap_text=True, vertical="center")
for i, record in enumerate(raw_text[column_order].itertuples(index=False), 2):
    for j, (col, text) in enumerate(zip(column_order, record), 1):
        ws.cell(row=i, column=j, value=cell_value(col, text))
ws.freeze_panes = "B2"; ws.auto_filter.ref = f"A1:{get_column_letter(len(column_order))}{len(raw_text) + 1}"; ws.row_dimensions[1].height = 32
for j, col in enumerate(column_order, 1):
    ws.column_dimensions[get_column_letter(j)].width = 60 if col == "full_response_text" else (40 if col == "citation_urls" else max(11, min(24, len(col) + 3)))

# --- Sheet 3: Data_Dictionary
ws = wb.create_sheet("Data_Dictionary")
header_row(ws, 1, ["column", "job (group)", "type", "meaning", "origin (raw / added)", "values or note"])
for i, col in enumerate(column_order, 2):
    d = dictionary[col]
    for j, text in enumerate([col, group_of_column[col][0], d[1], " ".join(d[2].split()), d[3], " ".join(d[4].split())], 1):
        ws.cell(row=i, column=j, value=text).alignment = Alignment(wrap_text=True, vertical="top")
for j, width in enumerate([24, 28, 12, 70, 14, 55], 1): ws.column_dimensions[get_column_letter(j)].width = width
ws.freeze_panes = "A2"

# --- Sheet 4: Prompt_Panel
ws = wb.create_sheet("Prompt_Panel")
header_row(ws, 1, list(prompts.columns))
for i, record in enumerate(prompts.itertuples(index=False), 2):
    for j, text in enumerate(record, 1): ws.cell(row=i, column=j, value=text).alignment = Alignment(wrap_text=True, vertical="top")
for j, col in enumerate(prompts.columns, 1): ws.column_dimensions[get_column_letter(j)].width = 70 if col == "question_text" else 18
ws.freeze_panes = "A2"; ws.auto_filter.ref = f"A1:{get_column_letter(len(prompts.columns))}{len(prompts) + 1}"

# --- Sheet 5: Analysis_Sets (the table from Stage 3)
ws = wb.create_sheet("Analysis_Sets")
header_row(ws, 1, list(populations.columns))
for i, record in enumerate(populations.itertuples(index=False), 2):
    for j, text in enumerate(record, 1): ws.cell(row=i, column=j, value=text)
for j, width in enumerate([40, 10, 70], 1): ws.column_dimensions[get_column_letter(j)].width = width

# --- Sheet 6: Summary_Tables
ws = wb.create_sheet("Summary_Tables"); next_row = 1
def write_block(title, table):
    global next_row
    ws.cell(row=next_row, column=1, value=title).font = Font(bold=True, size=11); next_row += 1
    t = table.reset_index(); header_row(ws, next_row, [str(c) for c in t.columns]); next_row += 1
    for record in t.itertuples(index=False):
        for j, v in enumerate(record, 1): ws.cell(row=next_row, column=j, value=(v.item() if hasattr(v, "item") else v))
        next_row += 1
    next_row += 1
def rate_by(col, order=None, labels=None):
    g = m.groupby(col)["sephora_named"].agg(["sum", "count"]); g.columns = ["answers naming Sephora", "answers"]
    g["Sephora %"] = (100 * g["answers naming Sephora"] / g["answers"]).round(1)
    g["Nykaa %"] = (100 * m.groupby(col)["nykaa_named"].mean()).round(1)
    if order: g = g.reindex(order)
    return g.rename(index=labels) if labels else g
brand_table = pd.DataFrame({"answers naming it": [int(m[b + "_named"].sum()) for b in BRANDS], "% of answers": [round(100 * m[b + "_named"].mean(), 1) for b in BRANDS]},
                           index=[b.title() for b in BRANDS]); brand_table.index.name = "retailer"
write_block(f"1. Share of the {len(m)} analysis-set answers naming each retailer", brand_table)
write_block("2. By AI app", rate_by("engine", ENGINE_ORDER, ENGINE_LABEL))
write_block("3. By product category ('retailer' = questions about where to buy)", rate_by("category"))
write_block("4. By question type", rate_by("question_type"))
write_block("5. By language", rate_by("language"))
write_block("6. By collection method", rate_by("fresh_or_batched"))
ws.column_dimensions["A"].width = 34
for j in range(2, 6): ws.column_dimensions[get_column_letter(j)].width = 24

wb.save("ANCP_TO_clean_data_v1.0.xlsx")
print("Saved ANCP_TO_clean_data_v1.0.xlsx with sheets:", wb.sheetnames)
''')
md("""
## Stage 13. What it means for modelling (D4), and limits

### The insights that matter most and how they shape modelling
1. **Sephora is rarely named in product answers (about 1 in 6), and Nykaa about 3 times as often.** *Modelling:* the target is `sephora_named` (yes/no), about 16% positive. Use grouped folds and report precision and recall against a baseline, not accuracy.
2. **Question type explains most of the difference** (retailer questions almost always name Sephora). *Modelling:* keep question type as a key input and build the product-question model first, because retailer questions are only 35 answers.
3. **The AI app and the category both matter, but app is mixed with collector, plan and collection method.** *Modelling:* include app, category and collection method as inputs, and test with and without batched chats.
4. **Repeat runs are not independent and are not the same.** *Modelling:* keep every run of a question (and its English and Hinglish twin) in the same fold, grouped by `base_id`.
5. **Leakage rule.** Inputs must be known before the answer exists. `nykaa_named`, `tira_named`, `n_retailers_named` and `sephora_first_pos` come from the answer text and must not be inputs.

### Limits (stated plainly)
- This is a hand-collected panel of 40 questions on 5 apps, collected in one period by three team members. It does not show what all Indian shoppers see, and there is no sales or traffic data.
- The rule counts the word "Sephora", not the quality of the recommendation. It cannot tell "try Sephora" from "avoid Sephora".
- Answers to the same question are not independent, so p-values are indicative. Small groups (Perplexity, retailer questions, fresh chats) give wide intervals.
- 87.5% of rows are from batched chats and about 28% of the analysis set is Hinglish. Both are flagged in D2 and tested above.

### How to rerun
From `deliverables/d3_eda/`: install the packages in `requirements.txt`, then *Kernel > Restart and Run All*. The notebook reads the D2 data in `../d2_data_audit/data/processed/data-v1.0/`, checks its checksum, and rewrites the charts in `figs/`, `results_d3.json`, `insight_log_d3_v1.csv` and the Excel spreadsheet.
""")
nb = nbf.v4.new_notebook(); nb["cells"] = C
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}
nbf.write(nb, "ANCP_TO_D3_eda.ipynb"); print("cells", len(C))
