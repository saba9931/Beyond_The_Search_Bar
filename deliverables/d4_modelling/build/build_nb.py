import nbformat as nbf
C = []
def md(s): C.append(nbf.v4.new_markdown_cell(s.strip("\n")))
def code(s): C.append(nbf.v4.new_code_cell(s.strip("\n")))

md("""
# D4 Modelling: Can we predict if an AI answer names Sephora India?
**Team O** | Lead owner: **Saba Gul (BA05051)** | Saurav Kumar (BA05053) | Agnik Majumder (BA05006)
XIME Bangalore | Faculty guide: Nikhil D Jonathan | Data version: **data-v1.0** | Course outcome: CO3

### The project in plain words
Shoppers now ask AI apps for beauty and skincare advice. We asked five AI apps many such questions, in English and in Hinglish. Then we checked which stores each answer names.

What we found in D3: **Nykaa is named in 42.5% of answers. Sephora India is named in 15.6%.**

The Sephora India team cannot fix everything at once. They need to know where to start.

### What D4 does
D4 asks one question: **Before an AI app answers, can we predict whether the answer will name Sephora India?**

We use only what is known *before* the answer: the AI app, the language, the type of question and the product category. We build three simple models first (the baselines). Then we build two stronger models and compare all five. Every run is written to an experiment log.

Everything is in this one notebook. It runs in stages. Each stage has a heading, a short explanation, and then the code.

### Notebook map
| Stage | What happens |
|---|---|
| 0 | Read this first: the decision, the problem type, why these models, a glossary |
| 1 | Setup: libraries, settings, the experiment log |
| 2 | Load the clean data. Explain why 671 rows are modelled |
| 3 | **Declare the split** (train, validation, test). It is fixed before any model runs |
| 4 | Inputs: what the models may and may not use |
| 5 | Baselines first |
| 6 | Candidate models and tuning |
| 7 | Pick the finalists on validation. Score the test set once |
| 8 | Results and charts |
| 9 | Leakage check |
| 10 | Save the experiment log. How to rerun |

### Where each requirement of the guide is answered
| The guide asks for | Notebook stage | PDF section |
|---|---|---|
| Problem type and model choice, with reasons | 0 | 1 and 3 |
| Baselines first, with scores | 5 | 5 |
| At least two candidate models, with the tuning approach | 6 | 6 |
| Train / validation / test split, fixed before tuning | 3 | 4 |
| Experiment log: every run with date, data version, features, parameters, seed, metric | 1 and 10 | 8 and Appendix A |
| Reproducibility: environment file and run instructions | 10 | 8 |
| Check: did test or future information reach training? | 9 | 8 |
| Files in the repository with tag `d4-v1` | 10 | Cover page and 8 |
""")
md("""
## Stage 0. Read this first

### 0.1 The decision
Sephora India wants AI apps to name it when shoppers ask for beauty advice. Today the apps name Nykaa far more often.

The Sephora team has limited time. They must choose where to start: which AI app, which product category, which kind of question.

These models show which kinds of question are likely to leave Sephora out. The team can start there.

### 0.2 The problem type
This is a **yes/no prediction problem**. Data scientists call it *binary classification*.
- One row is one AI answer.
- The answer is **yes (1)** if it names Sephora India. It is **no (0)** if it does not.
- We predict yes or no from what is known *before* the answer: the AI app, the language, the question type and the category.
- Yes answers are rare. About **1 in 9** answers names Sephora. This matters for how we score the models (see PR-AUC below).

### 0.3 Which rows we model
We model **671 rows**, not all 775 collected. Stage 2 shows each step with its reason. In short:
- 30 rows come from questions that are not on our final question list. We remove them.
- 39 rows come from questions that already name a store. We remove them, because the answer would just repeat that name.
- That leaves **706 rows**. This is the D3 analysis set. This is the "more than 700".
- 35 rows are "where can I buy" questions. They all come from **one** question, and Sephora is named in 33 of 35. They would make the score look better than it is. We remove them and report them separately.

### 0.4 Why these models
| Model | Role | In plain words |
|---|---|---|
| Prior | Baseline 1 (naive) | Always guess the overall Sephora rate. Any useful model must beat this. |
| Rate by app | Baseline 2 (rule) | Guess each AI app's own Sephora rate. Shows what the app alone tells us. |
| Logistic regression | Baseline 3 (linear) | Adds up a score from each input. Simple and easy to explain. |
| Random forest | Candidate 1 | Many small decision trees. Each one votes. Finds patterns such as "this app, this category" without being told. |
| Gradient boosting | Candidate 2 | Small trees built one after another. Each new tree fixes the mistakes of the last. Often the strongest on small tables. |

We do **not** use deep learning. We have 671 rows from only 18 questions. That is too little data for deep learning, and its answers are hard to explain.

### 0.5 Words used in this notebook
- **Baseline:** a very simple method. A complex model is worth keeping only if it beats it.
- **PR-AUC:** a score from 0 to 1. The model gives every answer a chance of naming Sephora. We sort answers from most to least likely. PR-AUC shows how many of the real "yes" answers sit near the top. **Guessing scores about 0.10 here** (the share of yes answers). Higher is better. **This is our main score**, because plain accuracy is misleading when only 1 answer in 9 is a yes.
- **ROC-AUC:** another ranking score. 0.5 means guessing. We show it as a second check.
- **Log loss and Brier score:** how good the predicted chances are. Lower is better.
- **Validation and test:** *validation* is the practice exam. We use it to compare and tune models. *Test* is the final exam. We lock it away and use it once at the end.
- **Tuning:** trying different settings of a model (for example tree depth) and keeping the best.
- **Random seed:** a number that makes random choices repeatable.
- **Leakage:** when information from the test set, or from the answer itself, reaches the model while it learns. It makes results look better than they are.
- **Repository tag:** a named bookmark in GitHub. The tag `d4-v1` marks the exact files we submit.
""")
md("""
## Stage 1. Setup: libraries, settings and the experiment log
Every library is imported here, once. A comment says what each one is for.
""")
code('''
# ---------- Standard Python ----------
import json                                   # save the design and results
import re
import hashlib                                # SHA-256 checksum of the data file
from pathlib import Path
from datetime import datetime                 # timestamp for every logged run
from itertools import product                 # build the tuning grids
from importlib.metadata import version

# ---------- Data handling ----------
import numpy as np
import pandas as pd

# ---------- Machine learning (scikit-learn) ----------
from sklearn.base import BaseEstimator, ClassifierMixin                  # to write our small rule-based baseline
from sklearn.compose import ColumnTransformer                           # apply one-hot encoding to chosen columns
from sklearn.preprocessing import OneHotEncoder                         # turn categories into 0/1 columns
from sklearn.pipeline import Pipeline                                   # encoding + model as one object (no leakage across folds)
from sklearn.dummy import DummyClassifier                               # Baseline 1: the prior
from sklearn.linear_model import LogisticRegression                     # Baseline 3: linear model
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier   # Candidates
from sklearn.model_selection import StratifiedGroupKFold                # validation folds that keep questions together
from sklearn.metrics import average_precision_score, roc_auc_score, log_loss, brier_score_loss

# ---------- Charts ----------
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from IPython.display import display, Markdown

print({lib: version(lib) for lib in ["pandas", "numpy", "scikit-learn", "matplotlib"]})
''')
code('''
# ---------- Settings ----------
SEED = 42                                     # one seed for splits and for the first run of every model
DATA_VERSION = "data-v1.0"
FIG_DIR = Path("figs"); FIG_DIR.mkdir(exist_ok=True)
pd.set_option("display.width", 160); pd.set_option("display.max_columns", 40)
NAVY, INDIGO, LAVENDER, ORANGE, GREY, PEACH = "#2b3a67", "#5568d3", "#9d85dc", "#ff6a00", "#9aa8cc", "#f4b79f"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a93b0",
                     "axes.labelcolor": NAVY, "xtick.color": NAVY, "ytick.color": NAVY, "axes.titlecolor": NAVY,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 110})
RESULTS = {}                                  # numbers kept for the PDF

# ---------- The experiment log ----------
# Every run (baseline, every tuning configuration, every final test score) is one row here.
EXPERIMENT_LOG = []
def log_run(stage, model, feature_set, params, seed, split, eval_on, metrics, n_train, notes=""):
    EXPERIMENT_LOG.append(dict(
        run_id=f"R{len(EXPERIMENT_LOG) + 1:03d}", date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), data_version=DATA_VERSION,
        stage=stage, model=model, feature_set=feature_set, features=";".join(FEATURES[feature_set]),
        params=json.dumps(params, sort_keys=True), random_seed=seed, split=split, n_train=n_train, eval_on=eval_on,
        n_eval=metrics["n_eval"], n_pos_eval=metrics["n_pos_eval"], pr_auc=round(metrics["pr_auc"], 4),
        pr_auc_fold_mean=metrics.get("pr_auc_fold_mean"), pr_auc_fold_sd=metrics.get("pr_auc_fold_sd"),
        roc_auc=round(metrics["roc_auc"], 4), log_loss=round(metrics["log_loss"], 4), brier=round(metrics["brier"], 4), notes=notes))
''')
md("""
## Stage 2. Load the clean data and decide which rows to model
The data is the D2 file `data-v1.0`. The notebook first checks its checksum, so we know it is the right file.

**Target (what we predict):** `sephora_named`. It is yes when the word "Sephora" appears in the answer. D2 already created it.

**Which rows:** answers to **product questions** (need, budget, shortlist) in the D3 analysis set. The table below shows how 775 rows become 671.
""")
code('''
CANDIDATES = [Path("../d2_data_audit/data/processed/data-v1.0"), Path("data/processed/data-v1.0"), Path("../data/processed/data-v1.0")]
DATA_DIR = next((p for p in CANDIDATES if (p / "responses_clean_v1.0.csv").exists()), None)
assert DATA_DIR is not None, "Cannot find data-v1.0. Run this notebook from deliverables/d4_modelling/ inside the repository."
CLEAN_FILE = DATA_DIR / "responses_clean_v1.0.csv"
checksum = hashlib.sha256(CLEAN_FILE.read_bytes()).hexdigest()
assert checksum in (DATA_DIR.parent.parent / "CHECKSUMS.sha256").read_text(), "Checksum mismatch: this is not the D2 file."

raw = pd.read_csv(CLEAN_FILE, dtype=str, keep_default_na=False)
for col in ["sephora_named", "use_strict", "is_hinglish"]: raw[col] = raw[col].eq("TRUE")

model_set = raw[raw["use_in_model"] == "yes"]                         # D3 analysis set (706 rows)
data = model_set[model_set["question_type"] != "where_to_buy"].copy() # product questions only (671 rows)
data = data.reset_index(drop=True)
data["y"] = data["sephora_named"].astype(int)                         # target: 1 = Sephora named

print("Checksum matches D2:", checksum[:16], "...")
print(f"Analysis set: {len(model_set)} rows | product questions (modelled): {len(data)} rows | retailer questions (not modelled): {len(model_set) - len(data)}")
print(f"Positive rate: {data.y.mean():.3f}  ({data.y.sum()} of {len(data)} answers name Sephora) | distinct base questions: {data.base_id.nunique()}")
RESULTS.update(sha256=checksum, n_model_set=len(model_set), n_data=len(data), n_pos=int(data.y.sum()), prevalence=round(float(data.y.mean()), 4), n_groups=int(data.base_id.nunique()))
''')
md("""
### 2.1 Why 671 rows and not "more than 700"
Table 2.1 follows the rows from 775 down to 671. Nothing is deleted from the data file. We only choose which rows to model.
""")
code('''
# ---- Table 2.1: from 775 collected rows to the 671 rows we model ----
n_all = len(raw)
n_off = int((raw["is_panel_question"] != "TRUE").sum())                                   # questions not on the final question list
n_brand = int(((raw["is_panel_question"] == "TRUE") & (raw["question_names_brand"] == "yes")).sum())   # question already names a store
retail = model_set[model_set["question_type"] == "where_to_buy"]                          # "where can I buy" questions
funnel = pd.DataFrame([
    ["All collected answers", n_all, "Starting point (the D2 clean file)"],
    ["Remove: question not on the final list", -n_off, "Off-panel questions. Kept in the file, not analysed"],
    ["Remove: the question already names a store", -n_brand, "The answer would only repeat that name, so it is not a fair test"],
    ["= D3 analysis set", len(model_set), "The more than 700 answers"],
    ["Remove: where-can-I-buy questions", -len(retail), f"All from question {retail.base_id.iloc[0]}. Sephora is named in {int(retail.sephora_named.sum())} of {len(retail)}, so they would inflate the score"],
    ["= Modelled in D4", len(data), "Product questions only (need, budget, shortlist)"]], columns=["Step", "Rows", "Why"])
assert n_all - n_off - n_brand == len(model_set) and len(model_set) - len(retail) == len(data)
display(funnel)
RESULTS["funnel"] = dict(all=n_all, off_panel=n_off, names_brand=n_brand, analysis_set=len(model_set), retailer_rows=len(retail),
                         retailer_named=int(retail.sephora_named.sum()), retailer_question=str(retail.base_id.iloc[0]), modelled=len(data))
''')
md("""
### 2.2 One fact that shapes everything
The 671 rows come from only **18 different questions**. Each question was asked in English and Hinglish, on several apps, several times. So rows from the same question are not independent. Also, most "yes" answers come from a few questions. The table below shows this.
""")
code('''
by_question = data.groupby(["category", "base_id"]).agg(rows=("y", "size"), named_sephora=("y", "sum")).reset_index()
by_question["% named"] = (100 * by_question["named_sephora"] / by_question["rows"]).round(1)
top4 = by_question.nlargest(4, "named_sephora")["named_sephora"].sum()
display(by_question)
display(Markdown(f"**Reading.** The 4 questions with the most yes answers hold **{top4} of {data.y.sum()}** of all yes answers ({100*top4/data.y.sum():.0f}%). "
                 "The models only see the app, language, question type and category. They cannot tell these 4 questions from other questions in the same category. So predicting a *new* question is hard. "
                 "This is why each question must sit on one side of the split."))
RESULTS["top4_positive_share"] = round(100 * top4 / data.y.sum(), 0)
''')
md("""
## Stage 3. Declare the split (fixed before any model runs)

This stage is written and run **before** any model is trained. We do not change it afterwards.

### 3.1 The rules
1. **We split by question, not by answer.** English and Hinglish versions of a question, and every repeat, share one `base_id`. A question is either fully in training or fully in test. *Why:* if the same question were in both, the model could memorise it and look better than it is (leakage; Kaufman et al., 2012; Kapoor & Narayanan, 2023).
2. **Test set (locked):** one question from each of the 6 categories, chosen by a random draw with seed 42. We fixed one rule in advance: the test set must hold **at least 10 yes answers**. If a draw has fewer, we use the next seed (43, 44, ...). We report how many tries it took.
3. **Train and validation:** the other 12 questions. We compare and tune models with **4-fold cross-validation by question** (`StratifiedGroupKFold`, seed 42). In each fold, 3 questions are held out for validation and 9 are used for training.
4. **Main score:** PR-AUC, computed on the pooled held-out predictions of the 4 folds. We also report ROC-AUC, log loss, Brier score and how much PR-AUC varies between folds.
5. **The test set is scored once per final model**, after tuning is done. It never helps us choose anything.
6. **Not time-aware, and why:** the run date is missing for about a quarter of the rows, and the answers were collected in overlapping waves. So there is no reliable time order. Splitting by question protects against the main leakage risk here (repeat questions). We do **not** test drift over time. That belongs to D5 and D6.
""")
code('''
# ---- Choose the locked test set (rule fixed above) ----
categories = sorted(data["category"].unique())
questions = data.groupby("base_id").agg(category=("category", "first"), rows=("y", "size"), positives=("y", "sum"))
tries = 0
while True:
    draw = np.random.default_rng(SEED + tries)
    test_ids = [draw.choice(sorted(questions[questions.category == c].index)) for c in categories]    # one question per category
    n_test_pos = int(questions.loc[test_ids, "positives"].sum())
    if n_test_pos >= 10: break                                                                           # rule: at least 10 positives
    tries += 1

is_test = data["base_id"].isin(test_ids)
train_val, test = data[~is_test].reset_index(drop=True), data[is_test].reset_index(drop=True)

# ---- Validation folds inside the train+validation part ----
cv = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=SEED)
folds = list(cv.split(train_val, train_val["y"], train_val["base_id"]))
fold_of_question = {}
for k, (_, va_idx) in enumerate(folds, 1):
    for q in train_val.iloc[va_idx]["base_id"].unique(): fold_of_question[q] = k

design = dict(group_column="base_id", test_questions=sorted(test_ids), seed=SEED, tries_for_min_10_positives=tries + 1,
              validation="StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=42) on the other 12 questions",
              fold_of_question=fold_of_question, main_metric="pooled out-of-fold PR-AUC (average precision)",
              test_rule="scored once per final model, after tuning", time_aware=False)
with open("validation_design_d4.json", "w") as f: json.dump(design, f, indent=1)

# ---- Safety checks: no question on both sides ----
assert set(train_val.base_id).isdisjoint(set(test.base_id))
for tr, va in folds: assert set(train_val.iloc[tr].base_id).isdisjoint(set(train_val.iloc[va].base_id))

split_table = pd.DataFrame({"part": ["Train + validation", "Test (locked)"],
                            "questions": [train_val.base_id.nunique(), test.base_id.nunique()],
                            "rows": [len(train_val), len(test)], "positives": [int(train_val.y.sum()), int(test.y.sum())]})
split_table["positive rate %"] = (100 * split_table["positives"] / split_table["rows"]).round(1)
display(split_table)
print("Test questions:", sorted(test_ids), "| tries needed:", tries + 1)
RESULTS["split"] = split_table.to_dict("records"); RESULTS["test_questions"] = sorted(test_ids); RESULTS["tries"] = tries + 1
''')
md("""
**How to read Figure 1.** Each box is one question (`base_id`), grouped by category. An orange box marked **T** is in the locked test set. The other boxes show their validation fold (1 to 4). When a fold is the validation fold, its questions are held out and the models learn from the rest. The small text in each box is how many answers to that question name Sephora.
""")
code('''
fig, ax = plt.subplots(figsize=(9, 3.4))
fold_colors = {1: INDIGO, 2: LAVENDER, 3: GREY, 4: PEACH}
for r, cat in enumerate(categories):
    ids = sorted(questions[questions.category == cat].index)
    ax.text(-0.15, r, cat.replace("_", " "), ha="right", va="center", fontsize=8.5, color=NAVY)
    for c, q in enumerate(ids):
        tag = "T" if q in test_ids else str(fold_of_question[q])
        color = ORANGE if q in test_ids else fold_colors[fold_of_question[q]]
        ax.add_patch(Rectangle((c * 1.25, r - 0.38), 1.1, 0.76, color=color, alpha=.9))
        ax.text(c * 1.25 + .55, r + .06, f"{q}  ({tag})", ha="center", va="center", fontsize=8, color="white", fontweight="bold")
        ax.text(c * 1.25 + .55, r + .27, f"{int(questions.loc[q, 'positives'])} named", ha="center", va="center", fontsize=6.5, color="white")
ax.set_xlim(-2.1, 3.9); ax.set_ylim(len(categories) - .4, -.6); ax.axis("off")
handles = [Rectangle((0, 0), 1, 1, color=ORANGE)] + [Rectangle((0, 0), 1, 1, color=fold_colors[k]) for k in (1, 2, 3, 4)]
ax.legend(handles, ["Test (locked)", "Validation fold 1", "Validation fold 2", "Validation fold 3", "Validation fold 4"], frameon=False, fontsize=7.5, ncol=5, loc="lower center", bbox_to_anchor=(.45, -.12))
ax.set_title("Validation design: every question sits on one side only", loc="left")
fig.savefig(FIG_DIR / "fig01_validation_design.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 1. Validation design: each box is one question; T = locked test set, 1 to 4 = validation fold.*"))
''')
md("""
## Stage 4. Inputs: what the models may and may not use

**Rule:** an input is allowed only if we know it **before** the AI answers. The answer does not exist yet when we predict.

| Allowed (known before the answer) | Not allowed (comes from the answer) |
|---|---|
| `engine` (AI app), `language`, `question_type`, `category` | `nykaa_named`, `tira_named`, `purplle_named`, `n_retailers_named`, `sephora_first_pos`, `n_urls`, `answer_words`, any link flag |
| `collection_method`, `plan_group`, `logged_in`, `collector` (how the answer was collected) | the answer text itself |

The older team plan listed "early position in the answer" as an input. That comes from the answer text. We **removed** it, because it would leak the outcome.

We compare two sets of inputs:
- **FS1, "question and app":** engine, language, question_type, category.
- **FS2, "question, app and set-up":** FS1 plus collection_method, plan_group, logged_in, collector. D3 showed the set-up inputs overlap with the app. We test whether they help or only add noise.
""")
code('''
FEATURES = {"FS1": ["engine", "language", "question_type", "category"],
            "FS2": ["engine", "language", "question_type", "category", "collection_method", "plan_group", "logged_in", "collector"]}
FORBIDDEN = {"nykaa_named", "tira_named", "purplle_named", "n_retailers_named", "sephora_first_pos", "n_urls", "n_domains", "answer_words",
             "answer_chars", "citation_urls", "full_response_text", "sephora_named", "y", "citations_present"}
for name, cols in FEATURES.items(): assert not (set(cols) & FORBIDDEN), f"{name} contains an answer-derived column"

X_tv, y_tv, g_tv = train_val, train_val["y"].values, train_val["base_id"].values
X_test, y_test = test, test["y"].values
display(pd.DataFrame({"feature set": list(FEATURES), "features": [", ".join(v) for v in FEATURES.values()]}))
''')
md("""
## Stage 5. Baselines first

Three simple models, scored on the validation folds. Every later model must beat them.

- **Baseline 1, prior (naive):** guess the training-set Sephora rate for every answer.
- **Baseline 2, rate by app (rule):** guess the training-set Sephora rate of the answer's AI app.
- **Baseline 3, logistic regression (linear):** one-hot encoded inputs (each category becomes a 0/1 column), standard settings (C = 1).
""")
code('''
# ---------- Model building blocks ----------
class RateLookup(BaseEstimator, ClassifierMixin):
    # Baseline 2 (rule): predict the training positive rate of the row's value in one column (here: engine)
    def __init__(self, column="engine"): self.column = column
    def fit(self, X, y):
        self.classes_ = np.array([0, 1]); y = np.asarray(y)
        self.prior_ = y.mean()
        self.rates_ = pd.Series(y, index=X[self.column].values).groupby(level=0).mean().to_dict()
        return self
    def predict_proba(self, X):
        p = X[self.column].map(self.rates_).fillna(self.prior_).values
        return np.column_stack([1 - p, p])

def encoder(feature_set):
    # One-hot encode every input column. Fitted INSIDE each training fold (so nothing leaks from validation or test)
    return ColumnTransformer([("onehot", OneHotEncoder(handle_unknown="ignore"), FEATURES[feature_set])])

def make_model(name, params, seed, feature_set):
    if name == "prior":    return DummyClassifier(strategy="prior")
    if name == "rate_by_app": return RateLookup("engine")
    if name == "logistic": model = LogisticRegression(max_iter=2000, random_state=seed, **params)
    if name == "random_forest": model = RandomForestClassifier(random_state=seed, n_jobs=1, **params)
    if name == "gradient_boosting": model = GradientBoostingClassifier(random_state=seed, **params)
    return Pipeline([("encode", encoder(feature_set)), ("model", model)])

def score(y_true, p):
    # All metrics for one set of predictions
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return dict(n_eval=len(y_true), n_pos_eval=int(y_true.sum()), pr_auc=average_precision_score(y_true, p),
                roc_auc=roc_auc_score(y_true, p), log_loss=log_loss(y_true, p), brier=brier_score_loss(y_true, p))

def validate(name, params, feature_set, seed):
    # 4-fold grouped validation. Returns pooled out-of-fold metrics (+ spread of PR-AUC across folds)
    oof, fold_ap = np.zeros(len(y_tv)), []
    for tr, va in folds:
        model = make_model(name, params, seed, feature_set).fit(X_tv.iloc[tr], y_tv[tr])
        oof[va] = model.predict_proba(X_tv.iloc[va])[:, 1]
        if y_tv[va].sum() > 0: fold_ap.append(average_precision_score(y_tv[va], oof[va]))
    m = score(y_tv, oof)
    m["pr_auc_fold_mean"], m["pr_auc_fold_sd"] = round(float(np.mean(fold_ap)), 4), round(float(np.std(fold_ap, ddof=1)), 4)
    return m

SPLIT = "grouped by base_id; 12 train/val questions in 4 folds; 6 locked test questions"
N_TRAIN_FOLD = int(np.mean([len(tr) for tr, _ in folds]))
VAL_TABLE = []                                                       # collects validation scores for the charts
def run_validation(stage, name, params, feature_set, seed=SEED, notes=""):
    m = validate(name, params, feature_set, seed)
    log_run(stage, name, feature_set, params, seed, SPLIT, "validation_oof", m, N_TRAIN_FOLD, notes)
    VAL_TABLE.append(dict(stage=stage, model=name, feature_set=feature_set, params=json.dumps(params, sort_keys=True), seed=seed, **m))
    return m
''')
code('''
for fs in FEATURES:                                                  # baselines on both feature sets (the prior and the app rule do not use features)
    if fs == "FS1":
        run_validation("baseline", "prior", {}, fs, notes="Baseline 1: predict the base rate")
        run_validation("baseline", "rate_by_app", {}, fs, notes="Baseline 2: rate by AI app")
    run_validation("baseline", "logistic", {"C": 1.0}, fs, notes="Baseline 3: logistic regression, default C")
base = pd.DataFrame(VAL_TABLE)[["model", "feature_set", "pr_auc", "pr_auc_fold_mean", "pr_auc_fold_sd", "roc_auc", "log_loss", "brier"]]
display(Markdown("**Table 5.1 Baselines on the validation folds** (PR-AUC is the main score)"))
display(base.round(3))
prevalence_val = float(y_tv.mean())
display(Markdown(f"**Reading.** {prevalence_val:.3f} of the answers in the training and validation part name Sephora. A model that only guesses scores about that. "
                 "The prior scores close to that value but not exactly on it, because each fold uses its own training rate. "
                 "The two other baselines show how much the AI app alone, or a simple linear model, can tell us."))
RESULTS["prevalence_val"] = round(prevalence_val, 3)
''')
md("""
## Stage 6. Candidate models and tuning

**Candidates:** random forest and gradient boosting.

**Tuning approach (decided before running):**
- Each model gets a small fixed grid of settings (listed below).
- Every combination runs on both input sets (FS1 and FS2).
- Each one is scored on the same 4 validation folds.
- We keep the combination with the highest validation PR-AUC.

The grids are small on purpose. With only 12 training questions, a big search would mostly find noise. Every combination is one row in the experiment log.
""")
code('''
GRIDS = {
    "random_forest": dict(n_estimators=[300], max_depth=[3, 5, None], min_samples_leaf=[1, 5, 10]),
    "gradient_boosting": dict(n_estimators=[50, 150], learning_rate=[0.05, 0.1], max_depth=[2, 3]),
}
for name, grid in GRIDS.items():
    keys = list(grid)
    for fs in FEATURES:
        for values in product(*grid.values()):
            run_validation("tuning", name, dict(zip(keys, values)), fs)
tuned = pd.DataFrame(VAL_TABLE)
tuned = tuned[tuned.stage == "tuning"]
display(Markdown(f"**Table 6.1 Tuning runs: {len(tuned)} configurations. Top 8 by validation PR-AUC**"))
display(tuned.sort_values("pr_auc", ascending=False).head(8)[["model", "feature_set", "params", "pr_auc", "pr_auc_fold_mean", "pr_auc_fold_sd", "log_loss"]].round(3))
''')
md("""
## Stage 7. Pick the finalists on validation, then score the test set once

**Rule (decided before running):** for each model, the finalist is the setting (and input set) with the highest validation PR-AUC. We then refit each finalist on all 12 training questions and score it **once** on the locked test set.

Random forest and gradient boosting have some randomness. So we refit them with 5 seeds (42 to 46) and report the spread. The test result never changes any choice.
""")
code('''
val_all = pd.DataFrame(VAL_TABLE)
finalists = {}
finalists["prior"] = ("prior", {}, "FS1")
finalists["rate_by_app"] = ("rate_by_app", {}, "FS1")
for family in ["logistic", "random_forest", "gradient_boosting"]:
    best = val_all[val_all.model == family].sort_values("pr_auc", ascending=False).iloc[0]
    finalists[family] = (family, json.loads(best["params"]), best["feature_set"])
display(pd.DataFrame([dict(family=k, feature_set=v[2], params=json.dumps(v[1], sort_keys=True)) for k, v in finalists.items()]))
''')
code('''
# ---- Final scoring on the locked test set: once per finalist (5 seeds for the two tree models) ----
TEST_ROWS = []
for family, (name, params, fs) in finalists.items():
    seeds = [42, 43, 44, 45, 46] if family in ("random_forest", "gradient_boosting") else [SEED]
    for seed in seeds:
        model = make_model(name, params, seed, fs).fit(X_tv, y_tv)                     # fit on ALL train+validation questions
        p = model.predict_proba(X_test)[:, 1]
        m = score(y_test, p)
        log_run("final_test", name, fs, params, seed, SPLIT, "test", m, len(X_tv), "Scored once on the locked test set")
        TEST_ROWS.append(dict(family=family, feature_set=fs, seed=seed, **m))
test_runs = pd.DataFrame(TEST_ROWS)
test_summary = test_runs.groupby("family").agg(feature_set=("feature_set", "first"), pr_auc=("pr_auc", "mean"), pr_auc_seed_sd=("pr_auc", "std"),
                                               roc_auc=("roc_auc", "mean"), log_loss=("log_loss", "mean"), brier=("brier", "mean")).reindex(list(finalists)).fillna({"pr_auc_seed_sd": 0})
prevalence_test = float(y_test.mean())
display(Markdown(f"**Table 7.1 Test-set results** ({len(y_test)} answers, {int(y_test.sum())} positives; guessing = {prevalence_test:.3f})"))
display(test_summary.round(3))
''')
md("""
## Stage 8. Results and charts

**How to read Figure 2.** Each dot is one tuning run (one setting, one input set). The bar is the best run for that model. The dashed line is the share of yes answers. A model that only guesses sits on that line. Bars to the right of the line are better than guessing.

**How to read Figure 3.** The bars are the final **test** scores. The thin line on the two tree models is the spread over 5 seeds. The dashed line is guessing.
""")
code('''
labels = {"prior": "Prior", "rate_by_app": "Rate by app", "logistic": "Logistic reg.", "random_forest": "Random forest", "gradient_boosting": "Gradient boosting"}
val_all = pd.DataFrame(VAL_TABLE)
fig, ax = plt.subplots(figsize=(7.2, 3.1))
for i, fam in enumerate(labels):
    rows = val_all[val_all.model == fam]
    ax.scatter(rows.pr_auc, np.full(len(rows), i) + np.random.default_rng(1).uniform(-.18, .18, len(rows)), s=14, color=GREY, zorder=2)
    ax.barh(i, rows.pr_auc.max(), height=.5, color=INDIGO if i >= 2 else LAVENDER, alpha=.85, zorder=1)
    ax.text(rows.pr_auc.max() + .005, i, f"best {rows.pr_auc.max():.3f}", va="center", fontsize=8)
ax.axvline(prevalence_val, color=ORANGE, ls="--", lw=1.3); ax.text(prevalence_val + .003, 4.62, "guessing", color=ORANGE, fontsize=7.5)
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels.values()); ax.invert_yaxis(); ax.set_xlim(0, max(.4, val_all.pr_auc.max() + .08))
ax.set_xlabel("Validation score, PR-AUC (higher is better)")
ax.set_title("Validation: every tuning run (dots) and the best run per model (bars)")
fig.savefig(FIG_DIR / "fig02_validation.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 2. Validation PR-AUC: every tuning run (dots) and the best per model (bars).*"))

fig, ax = plt.subplots(figsize=(7.2, 2.9))
for i, fam in enumerate(labels):
    r = test_summary.loc[fam]
    ax.barh(i, r.pr_auc, height=.5, color=INDIGO if i >= 2 else LAVENDER, alpha=.85, xerr=r.pr_auc_seed_sd if r.pr_auc_seed_sd > 0 else None, error_kw=dict(ecolor=NAVY, lw=1, capsize=2))
    ax.text(r.pr_auc + max(r.pr_auc_seed_sd, 0) + .006, i, f"{r.pr_auc:.3f}", va="center", fontsize=8)
ax.axvline(prevalence_test, color=ORANGE, ls="--", lw=1.3); ax.text(prevalence_test + .003, 4.62, "guessing", color=ORANGE, fontsize=7.5)
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels.values()); ax.invert_yaxis(); ax.set_xlim(0, max(.4, test_summary.pr_auc.max() + .1))
ax.set_xlabel("Test score, PR-AUC (higher is better)")
ax.set_title("Locked test set: final scores of the five models")
fig.savefig(FIG_DIR / "fig03_test.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 3. Locked test set: final scores of the five models (thin line = spread over 5 seeds).*"))
''')
code('''
best_val = {fam: float(val_all[val_all.model == fam].pr_auc.max()) for fam in labels}
RESULTS["val_best"] = {labels[k]: round(v, 3) for k, v in best_val.items()}
RESULTS["test"] = {labels[k]: dict(pr_auc=round(float(r.pr_auc), 3), sd=round(float(r.pr_auc_seed_sd), 3), roc_auc=round(float(r.roc_auc), 3),
                                   log_loss=round(float(r.log_loss), 3), brier=round(float(r.brier), 3), feature_set=r.feature_set) for k, r in test_summary.iterrows()}
RESULTS["prevalence_test"] = round(prevalence_test, 3); RESULTS["n_test"] = int(len(y_test)); RESULTS["n_test_pos"] = int(y_test.sum())
RESULTS["finalists"] = {labels[k]: dict(feature_set=v[2], params=v[1]) for k, v in finalists.items()}
RESULTS["n_runs"] = len(EXPERIMENT_LOG); RESULTS["n_tuning_runs"] = int((val_all.stage == "tuning").sum())
RESULTS["val_table"] = val_all[val_all.stage == "baseline"][["model", "feature_set", "pr_auc", "pr_auc_fold_mean", "pr_auc_fold_sd", "roc_auc", "log_loss", "brier"]].round(3).to_dict("records")
RESULTS["grids"] = {k: {kk: [str(x) for x in vv] for kk, vv in v.items()} for k, v in GRIDS.items()}

leader = max(["logistic", "random_forest", "gradient_boosting"], key=lambda k: test_summary.loc[k, "pr_auc"])        # best on the locked test set (for reporting only)
val_winner = max(["logistic", "random_forest", "gradient_boosting"], key=lambda k: best_val[k])                      # best on validation (the declared selection rule)
RESULTS["val_winner"] = labels[val_winner]
beats_prior = {labels[k]: bool(test_summary.loc[k, "pr_auc"] > prevalence_test + 0.02) for k in ["rate_by_app", "logistic", "random_forest", "gradient_boosting"]}
RESULTS["leader"] = labels[leader]; RESULTS["beats_guessing_test"] = beats_prior
display(Markdown(
    f"**What we found.** On validation, the best score of each model is: " + ", ".join(f"{labels[k]} {v:.3f}" for k, v in best_val.items()) + f". Guessing scores {prevalence_val:.3f}. "
    f"On the locked test set the scores are: " + ", ".join(f"{labels[k]} {test_summary.loc[k, 'pr_auc']:.3f}" for k in labels) + f". Guessing scores {prevalence_test:.3f}. "
    f"By our rule, the **validation winner is {labels[val_winner]}**. The **highest test score is {labels[leader]}**. "
    + ("These are the same model. " if leader == val_winner else "These are different models. The rule says the test set cannot change our choice. The test set has only 6 questions, so this gap is within the noise. We carry both models into D5 for a proper check. ")
    + "Scores move a lot between validation and test because we have few questions (12 in validation, 6 in test). "
    "**So what:** treat these results as a checkpoint, not a final answer. The comparison is fair. But the small number of different questions limits how well any model can do on a new question."))
''')
md("""
### 8.1 Which inputs did the models rely on?
This is only to help us understand the models. It does not choose anything. The choice was made on validation alone.
""")
code('''
def importances(name, params, fs):
    model = make_model(name, params, SEED, fs).fit(X_tv, y_tv)
    names = model.named_steps["encode"].get_feature_names_out()
    est = model.named_steps["model"]
    values = est.feature_importances_ if hasattr(est, "feature_importances_") else est.coef_[0]
    return pd.Series(values, index=[n.replace("onehot__", "") for n in names])
for fam in ["logistic", "random_forest", "gradient_boosting"]:
    name, params, fs = finalists[fam]
    imp = importances(name, params, fs)
    top = imp.reindex(imp.abs().sort_values(ascending=False).index).head(6)
    display(Markdown(f"**{labels[fam]}** ({fs}): top inputs (" + ("coefficient; positive = more likely to name Sephora" if fam == "logistic" else "importance share") + ")"))
    display(top.round(3).to_frame("value").T)
''')
md("""
## Stage 9. Leakage check
**Question from the guide:** *Did any information from the test set, or from the future, reach the training?*

The code checks each point. If one fails, the notebook stops.
""")
code('''
checks = []
checks.append(("No question is in both the training part and the test part", set(train_val.base_id).isdisjoint(set(test.base_id))))
checks.append(("No question is in both the training side and the validation side of any fold", all(set(train_val.iloc[tr].base_id).isdisjoint(set(train_val.iloc[va].base_id)) for tr, va in folds)))
checks.append(("No column that comes from the answer is used as an input", all(not (set(c) & FORBIDDEN) for c in FEATURES.values())))
checks.append(("Encoding is learned from the training rows of each fold only", all(isinstance(make_model(n, p, SEED, fs), Pipeline) for n, p, fs in [finalists["logistic"], finalists["random_forest"], finalists["gradient_boosting"]])))
checks.append(("The split design file was saved before any model ran", int(Path("validation_design_d4.json").stat().st_mtime) <= datetime.fromisoformat(EXPERIMENT_LOG[0]["date"]).timestamp()))
checks.append(("The test set was scored only at the end, once per final model", all(r["eval_on"] == "test" for r in EXPERIMENT_LOG if r["stage"] == "final_test") and all(r["eval_on"] == "validation_oof" for r in EXPERIMENT_LOG if r["stage"] != "final_test")))
def best_validation_row(family):
    rows = val_all[val_all.model == family].sort_values("pr_auc", ascending=False).iloc[0]
    return json.loads(rows["params"]), rows["feature_set"]
checks.append(("Each final model is the best on validation, so the test set did not choose it",
               all(best_validation_row(f) == (finalists[f][1], finalists[f][2]) for f in ["logistic", "random_forest", "gradient_boosting"])))
result = pd.DataFrame(checks, columns=["Check", "Pass"]); display(result)
assert result["Pass"].all(), "A leakage check failed"
RESULTS["leakage_checks"] = [dict(check=c, passed=bool(p)) for c, p in checks]
''')
md("""
## Stage 10. Save the experiment log and the results
The experiment log has one row per run: date, data version, inputs, settings, random seed and the scores. The results file feeds the PDF, so the PDF shows exactly what this notebook computed.
""")
code('''
log = pd.DataFrame(EXPERIMENT_LOG)
log.to_csv("experiment_log_d4_v1.csv", index=False)
with open("results_d4.json", "w") as f: json.dump(RESULTS, f, indent=1, default=str)
print(f"Experiment log: {len(log)} runs | baselines {int((log.stage=='baseline').sum())}, tuning {int((log.stage=='tuning').sum())}, final test {int((log.stage=='final_test').sum())}")
log.head(6)
''')
md("""
### How to rerun
1. Use Python 3.13 (recent versions should also work). Install the libraries: `pip install -r requirements.txt`.
2. Keep the D2 data at `../d2_data_audit/data/processed/data-v1.0/`. The repository layout already does this. The notebook checks the checksum.
3. Open `ANCP_TO_D4_modelling.ipynb` and choose *Kernel > Restart and Run All*. It takes about a minute.
4. It rewrites `experiment_log_d4_v1.csv`, `validation_design_d4.json`, `results_d4.json` and the charts in `figs/`. The dates in the log change on every rerun. The scores do not, because every random choice uses a fixed seed.

### What the tag `d4-v1` is
A tag is a named bookmark in GitHub. When we submit, we put the tag `d4-v1` on the exact version of the code and log that we hand in. Anyone can open that tag and see exactly what we submitted, even if we change the files later.
""")
nb = nbf.v4.new_notebook(); nb["cells"] = C
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}
nbf.write(nb, "ANCP_TO_D4_modelling.ipynb"); print("cells", len(C))
