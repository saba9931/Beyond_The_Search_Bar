import nbformat as nbf
C = []
def md(s): C.append(nbf.v4.new_markdown_cell(s.strip("\n")))
def code(s): C.append(nbf.v4.new_code_cell(s.strip("\n")))

md("""
# D5 Evaluation: How good is the model, and can we trust it?
**Team O** | Lead owner: to be confirmed by the team | Saba Gul (BA05051) | Saurav Kumar (BA05053) | Agnik Majumder (BA05006)
XIME Bangalore | Faculty guide: Nikhil D Jonathan | Data version: **data-v1.0** | Course outcomes: CO3, CO4

### The project in plain words
Shoppers ask AI apps for beauty advice. D3 showed that Nykaa is named in 42.5% of answers and Sephora India in 15.6%. In D4 we built models that predict, before an AI app answers, whether the answer will name Sephora India.

### What D5 does
D4 gave a first score. D5 asks harder questions, for a decision-maker:
1. **Was the test fair?** Did any information leak from the test set into training? (Stage 9)
2. **How much better than guessing is the model, and how sure are we?** (Stages 4 and 5)
3. **What does a wrong prediction cost the business?** (Stage 6)
4. **Where does the model fail?** (Stage 7)
5. **Do the results hold when we change the data a little?** (Stage 8)

D5 does **not** retrain or retune anything. It uses the D4 split and the D4 settings exactly as they were. The locked test set is not used to choose anything new.

Everything is in this one notebook, in stages. Each stage has a heading, a short explanation, and then the code.

### Notebook map
| Stage | What happens |
|---|---|
| 0 | Read this first: words used, what we evaluate |
| 1 | Setup: libraries and settings |
| 2 | Load the clean data and the frozen D4 split |
| 3 | Figure 1: how the data was split, and why that avoids leakage |
| 4 | Scores on the locked test set, with 95% confidence ranges |
| 5 | Repeated test: every possible way to pick the test questions (729 ways) |
| 6 | Cost of errors |
| 7 | Error analysis: where does the model fail? |
| 8 | Robustness: change the data a little and watch the score |
| 9 | Leakage checklist (pass, fail or not applicable, with evidence) |
| 10 | Save results. How to rerun |

### Where each requirement of the guide is answered
| The guide asks for | Notebook stage | PDF memo section |
|---|---|---|
| Validation design: a simple diagram | 3 | 2 |
| Leakage checklist with evidence | 9 | 3 |
| Metrics against baseline, with confidence ranges or repeated-run spread | 4 and 5 | 4 |
| Cost of errors | 6 | 5 |
| Error analysis and robustness | 7 and 8 | 6 |
| Limitations, stated plainly | 10 | 7 |
| Evaluation notebook in the repository with tag `d5-v1` | all | Cover page |
""")

md("""
## Stage 0. Read this first

### 0.1 What we evaluate
The D4 models predict one yes/no thing for each AI answer: **does it name Sephora India?** (yes = 1, no = 0). The inputs are only what is known before the answer: the AI app, the language, the question type and the category.

We evaluate four models:
| Model | Role |
|---|---|
| Prior | Baseline. Always guesses the overall Sephora rate. |
| Rate by app | Baseline. Guesses each AI app's own Sephora rate. |
| Logistic regression | Simple model, easy to explain. |
| Gradient boosting | The model chosen in D4, because it was best on validation. |

### 0.2 Words used in this notebook
- **PR-AUC:** a score from 0 to 1. The model gives each answer a chance of naming Sephora. We sort answers from most to least likely. PR-AUC shows how many of the real "yes" answers sit near the top. **Guessing scores about 0.10.** Higher is better.
- **Top 20%:** the 20% of answers the model ranks as most likely to name Sephora. **Precision in the top 20%** = of those answers, the share that really name Sephora. **Recall in the top 20%** = of all answers that name Sephora, the share found in that top 20%. Guessing gives about 0.10 precision and 0.20 recall.
- **Lift:** precision in the top 20% divided by the overall Sephora rate. Lift 1 means no better than guessing.
- **95% confidence range:** a range that shows how much the score could move if we had picked other test questions. A wide range means we are not sure.
- **Bootstrap by question:** we redraw the 6 test questions at random with replacement, many times, and recompute the score each time. The spread of those scores gives the confidence range. We redraw whole questions, not single answers, because answers to the same question are not independent.
- **False positive (FP):** the model says "Sephora will be named" but it is not. In the business, the team believes this question is fine and may skip a real gap.
- **False negative (FN):** the model says "Sephora will not be named" but it is. In the business, the team may spend time fixing something that already works.
- **Leakage:** when information from the test set, or from the answer itself, reaches the model while it learns. It makes results look better than they are.
- **Repository tag:** a named bookmark in GitHub. The tag `d5-v1` marks the exact files we submit.
""")

md("""
## Stage 1. Setup: libraries and settings
Every library is imported here, once. A comment says what each one is for.
""")
code('''
# ---------- Standard Python ----------
import json
import hashlib                                # SHA-256 checksum of the data file
from pathlib import Path
from itertools import product                 # all 729 ways to pick one test question per category
from importlib.metadata import version

# ---------- Data handling ----------
import numpy as np
import pandas as pd

# ---------- Machine learning (scikit-learn), the same tools as D4 ----------
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss

# ---------- Charts ----------
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from IPython.display import display, Markdown

print({lib: version(lib) for lib in ["pandas", "numpy", "scikit-learn", "matplotlib"]})
''')
code('''
# ---------- Settings ----------
SEED = 42
N_BOOT = 2000                                  # bootstrap redraws in Stage 4
TOP_FRAC = 0.20                                # "top 20%" used for precision and recall
FIG_DIR = Path("figs"); FIG_DIR.mkdir(exist_ok=True)
D4_DIR = Path("../d4_modelling")               # the D4 split and settings are read from here
pd.set_option("display.width", 170); pd.set_option("display.max_columns", 40)
NAVY, INDIGO, LAVENDER, ORANGE, GREY = "#2b3a67", "#5568d3", "#9d85dc", "#ff6a00", "#9aa8cc"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a93b0",
                     "axes.labelcolor": NAVY, "xtick.color": NAVY, "ytick.color": NAVY, "axes.titlecolor": NAVY,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 110})
RESULTS = {}                                   # numbers kept for the PDF memo
LEAK = {}                                      # leakage evidence collected while the stages run
''')

md("""
## Stage 2. Load the clean data and the frozen D4 split
The data is the D2 file `data-v1.0`. The notebook checks its checksum first.

**The split is not redone.** The test questions, the validation folds and the model settings are all read from the D4 files (`validation_design_d4.json` and `results_d4.json`). The notebook then checks that it gets back the same 671 rows, the same 221 test rows and the same 22 yes answers as D4.
""")
code('''
CANDIDATES = [Path("../d2_data_audit/data/processed/data-v1.0"), Path("data/processed/data-v1.0"), Path("../data/processed/data-v1.0")]
DATA_DIR = next((p for p in CANDIDATES if (p / "responses_clean_v1.0.csv").exists()), None)
assert DATA_DIR is not None, "Cannot find data-v1.0. Run this notebook from deliverables/d5_evaluation/ inside the repository."
CLEAN_FILE = DATA_DIR / "responses_clean_v1.0.csv"
checksum = hashlib.sha256(CLEAN_FILE.read_bytes()).hexdigest()
assert checksum in (DATA_DIR.parent.parent / "CHECKSUMS.sha256").read_text(), "Checksum mismatch: this is not the D2 file."

raw = pd.read_csv(CLEAN_FILE, dtype=str, keep_default_na=False)
for col in ["sephora_named", "use_strict", "is_hinglish"]: raw[col] = raw[col].eq("TRUE")
model_set = raw[raw["use_in_model"] == "yes"]
data = model_set[model_set["question_type"] != "where_to_buy"].reset_index(drop=True)    # same 671 rows as D4
data["y"] = data["sephora_named"].astype(int)

# ---- the frozen D4 design and settings ----
design = json.load(open(D4_DIR / "validation_design_d4.json"))
d4 = json.load(open(D4_DIR / "results_d4.json"))
TEST_IDS, FOLD_OF_Q = design["test_questions"], design["fold_of_question"]
INPUTS = ["engine", "language", "question_type", "category"]                              # FS1: the inputs of both final models
assert d4["finalists"]["Gradient boosting"]["feature_set"] == "FS1" and d4["finalists"]["Logistic reg."]["feature_set"] == "FS1"
SPECS = {"Prior": ("prior", {}), "Rate by app": ("rate_by_app", {}),
         "Logistic regression": ("logistic", d4["finalists"]["Logistic reg."]["params"]),
         "Gradient boosting": ("gradient_boosting", d4["finalists"]["Gradient boosting"]["params"])}
MODELS = list(SPECS)

is_test = data["base_id"].isin(TEST_IDS)
train_val, test = data[~is_test].reset_index(drop=True), data[is_test].reset_index(drop=True)
y_tv, y_test = train_val["y"].values, test["y"].values
assert (len(data), len(test), int(y_test.sum())) == (d4["n_data"], d4["n_test"], d4["n_test_pos"]), "The split does not match D4"
assert set(train_val.base_id).isdisjoint(set(test.base_id))

print("Checksum matches D2:", checksum[:16], "...")
print(f"Rows: {len(data)} | train and validation: {len(train_val)} rows, {train_val.base_id.nunique()} questions | locked test: {len(test)} rows, {test.base_id.nunique()} questions, {int(y_test.sum())} yes")
print("Test questions:", TEST_IDS)
print("Settings read from D4:", {k: v[1] for k, v in SPECS.items() if v[1]})
RESULTS.update(n_data=len(data), n_pos=int(data.y.sum()), prevalence=round(float(data.y.mean()), 4), n_questions=int(data.base_id.nunique()),
               n_train=len(train_val), n_train_q=int(train_val.base_id.nunique()), n_train_pos=int(y_tv.sum()),
               n_test=len(test), n_test_q=int(test.base_id.nunique()), n_test_pos=int(y_test.sum()), prevalence_test=round(float(y_test.mean()), 4),
               test_questions=TEST_IDS, settings={k: v[1] for k, v in SPECS.items()})
''')
code('''
# ---------- Model building blocks (the same as D4) ----------
class RateLookup(BaseEstimator, ClassifierMixin):
    # Baseline 2 (rule): predict the training Sephora rate of the row's AI app
    def __init__(self, column="engine"): self.column = column
    def fit(self, X, y):
        self.classes_ = np.array([0, 1]); y = np.asarray(y)
        self.prior_ = y.mean()
        self.rates_ = pd.Series(y, index=X[self.column].values).groupby(level=0).mean().to_dict()
        return self
    def predict_proba(self, X):
        p = X[self.column].map(self.rates_).fillna(self.prior_).values
        return np.column_stack([1 - p, p])

def make_model(name, params, seed):
    if name == "prior": return DummyClassifier(strategy="prior")
    if name == "rate_by_app": return RateLookup("engine")
    if name == "logistic": model = LogisticRegression(max_iter=2000, random_state=seed, **params)
    if name == "gradient_boosting": model = GradientBoostingClassifier(random_state=seed, **params)
    # one-hot encoding is learned inside the training rows only (Pipeline)
    return Pipeline([("encode", ColumnTransformer([("onehot", OneHotEncoder(handle_unknown="ignore"), INPUTS)])), ("model", model)])

def fit_predict(model_name, train, test_rows, seed=SEED):
    name, params = SPECS[model_name]
    return make_model(name, params, seed).fit(train, train["y"].values).predict_proba(test_rows)[:, 1]

def top_share(y, s, frac=TOP_FRAC):
    # precision and recall in the top 20% of scores. Tied scores are shared out fairly (so the prior gets the expected value)
    k = int(np.ceil(frac * len(y))); order = np.argsort(-s, kind="stable"); thr = s[order[k - 1]]
    above, tie = s > thr, s == thr
    pos = y[above].sum() + (k - above.sum()) * y[tie].mean()
    return pos / k, pos / y.sum()

KEYS = ["pr_auc", "roc_auc", "brier", "precision20", "recall20"]
def metrics(y, s):
    if y.sum() == 0 or y.sum() == len(y): return {k: np.nan for k in KEYS}
    p20, r20 = top_share(y, s)
    return dict(pr_auc=average_precision_score(y, s), roc_auc=roc_auc_score(y, s), brier=brier_score_loss(y, np.clip(s, 1e-6, 1 - 1e-6)), precision20=p20, recall20=r20)

# ---- Refit the four final models on the 12 training questions, predict the locked test set ----
SEEDS_TREE = [42, 43, 44, 45, 46]
P = {m: [fit_predict(m, train_val, test, s) for s in (SEEDS_TREE if m == "Gradient boosting" else [SEED])] for m in MODELS}
point = {m: pd.DataFrame([metrics(y_test, s) for s in P[m]]).mean() for m in MODELS}
# ---- Check: D5 gets back the D4 test scores ----
assert abs(point["Gradient boosting"]["pr_auc"] - d4["test"]["Gradient boosting"]["pr_auc"]) < 0.002
assert abs(point["Logistic regression"]["pr_auc"] - d4["test"]["Logistic reg."]["pr_auc"]) < 0.002
assert abs(point["Prior"]["pr_auc"] - d4["test"]["Prior"]["pr_auc"]) < 0.002
print("D5 reproduces the D4 test scores:", {m: round(float(point[m]["pr_auc"]), 3) for m in MODELS})
''')

md("""
## Stage 3. Figure 1: how the data was split, and why that avoids leakage
The split from D4 is shown as a simple diagram. It is the same split. Nothing was changed.
""")
code('''
fig, ax = plt.subplots(figsize=(9, 3.5)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 4)
def box(x, y, w, h, text, face, edge=NAVY, tc="white", fs=8.5, bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=face, ec=edge, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", color=tc, fontsize=fs, fontweight="bold" if bold else "normal", linespacing=1.35)
def arrow(x1, y1, x2, y2): ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12, color=NAVY, lw=1.2))
box(3.3, 3.05, 3.4, 0.85, f"All {RESULTS['n_questions']} questions\\n{RESULTS['n_data']} answers", NAVY)
box(0.2, 1.55, 4.6, 0.95, f"{RESULTS['n_train_q']} questions: train and check\\n{RESULTS['n_train']} answers", INDIGO)
box(5.6, 1.55, 4.2, 0.95, f"{RESULTS['n_test_q']} questions: LOCKED TEST\\n{RESULTS['n_test']} answers (one question per category)", ORANGE)
arrow(4.4, 3.05, 2.5, 2.52); arrow(5.6, 3.05, 7.7, 2.52)
box(0.2, 0.15, 4.6, 0.95, "4 folds of 3 questions. Learn on 9, check on 3.\\nUsed to compare and tune models (D4).", LAVENDER)
box(5.6, 0.15, 4.2, 0.95, "Scored once per final model.\\nNever used to choose a model or a setting.", "white", edge=ORANGE, tc=NAVY, bold=False)
arrow(2.5, 1.55, 2.5, 1.12); arrow(7.7, 1.55, 7.7, 1.12)
ax.set_title("How the data was split: every question sits on one side only", loc="left")
fig.savefig(FIG_DIR / "fig01_split_diagram.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 1. The split. A question is a unit: its English and Hinglish versions and all its repeat runs stay together, so the model never sees a test question while learning.*"))
''')

md("""
## Stage 4. Scores on the locked test set, with 95% confidence ranges
Each final model was refitted on the 12 training questions and scored on the 6 test questions. We report:
- the **score**, and **how it compares with the two baselines**;
- a **95% confidence range** from the bootstrap by question (2,000 redraws of the 6 test questions);
- for gradient boosting, the **spread over 5 random seeds** (it has some randomness).

With only 6 test questions, the confidence ranges will be wide. That is a finding, not a flaw in the method.
""")
code('''
qs = sorted(test.base_id.unique()); rows_of = {q: np.where(test.base_id.values == q)[0] for q in qs}
rng = np.random.default_rng(SEED)
boot = {m: [] for m in MODELS}; skipped = 0
for b in range(N_BOOT):
    pick = rng.choice(qs, size=len(qs), replace=True)                       # redraw whole questions
    idx = np.concatenate([rows_of[q] for q in pick]); yb = y_test[idx]
    if yb.sum() == 0: skipped += 1; continue                                # no yes answers: PR-AUC is undefined, so skip
    for m in MODELS:
        boot[m].append(pd.DataFrame([metrics(yb, s[idx]) for s in P[m]]).mean().to_dict())
boot = {m: pd.DataFrame(v) for m, v in boot.items()}
n_valid = len(boot["Prior"])

rows = []
for m in MODELS:
    r = {"Model": m}
    for k, lab in [("pr_auc", "PR-AUC"), ("roc_auc", "ROC-AUC"), ("precision20", "Precision top 20%"), ("recall20", "Recall top 20%")]:
        lo, hi = np.percentile(boot[m][k].dropna(), [2.5, 97.5]); r[lab] = f"{point[m][k]:.3f} ({lo:.2f} to {hi:.2f})"
    r["Lift top 20%"] = round(float(point[m]["precision20"] / y_test.mean()), 2); r["Brier"] = round(float(point[m]["brier"]), 3)
    rows.append(r)
table4 = pd.DataFrame(rows); display(table4)

# ---- paired comparison: does the model beat each baseline in the redraws? ----
paired = {}
for m in ["Logistic regression", "Gradient boosting"]:
    for base in ["Prior", "Rate by app"]:
        d = boot[m]["pr_auc"].values - boot[base]["pr_auc"].values
        paired[f"{m} vs {base}"] = dict(diff=round(float(point[m]["pr_auc"] - point[base]["pr_auc"]), 3), ci_lo=round(float(np.percentile(d, 2.5)), 3),
                                        ci_hi=round(float(np.percentile(d, 97.5)), 3), share_better=round(float((d > 0).mean()), 3))
display(pd.DataFrame(paired).T)
seed_sd = float(pd.DataFrame([metrics(y_test, s) for s in P["Gradient boosting"]])["pr_auc"].std())
print(f"Bootstrap redraws used: {n_valid} of {N_BOOT} (skipped {skipped} with no yes answers) | gradient boosting spread over 5 seeds (SD of PR-AUC): {seed_sd:.4f}")
RESULTS["table4"] = {m: {k: float(point[m][k]) for k in KEYS} for m in MODELS}
RESULTS["ci"] = {m: {k: [round(float(x), 3) for x in np.percentile(boot[m][k].dropna(), [2.5, 97.5])] for k in KEYS} for m in MODELS}
RESULTS["paired"] = paired; RESULTS["boot_valid"] = n_valid; RESULTS["boot_total"] = N_BOOT; RESULTS["gb_seed_sd"] = round(seed_sd, 4)
RESULTS["lift20"] = {m: round(float(point[m]["precision20"] / y_test.mean()), 2) for m in MODELS}
''')
md("""
### 4.1 Is the score better than luck? The label-shuffle test
"Guessing" scores about 0.10, but on a small test set luck can give more. 17 of the 22 yes answers sit in one question. So a model with no real skill can still score above 0.10 by chance.

To see how much luck can give, we **shuffle the training labels** (so the labels carry no information), refit the model, and score the same test set. We do this 200 times. If the real score sits above almost all of these shuffled scores, the model has learned something real. The share of shuffled scores that reach the real score is the **p-value** (small = real).
""")
code('''
N_NULL = 200
NULL = {m: [] for m in MODELS}
for i in range(N_NULL):
    yy = np.random.default_rng(1000 + i).permutation(y_tv)                    # shuffled training labels
    for m in MODELS:
        name, params = SPECS[m]
        NULL[m].append(metrics(y_test, make_model(name, params, SEED).fit(train_val, yy).predict_proba(test)[:, 1])["pr_auc"])
NULL = {m: np.array(v) for m, v in NULL.items()}
pvals = {m: float((1 + (NULL[m] >= point[m]["pr_auc"]).sum()) / (1 + N_NULL)) for m in ["Logistic regression", "Gradient boosting"]}
null_rows = [{"Model": m, "Real test PR-AUC": round(float(point[m]["pr_auc"]), 3), "Shuffled-label mean": round(float(NULL[m].mean()), 3),
              "Shuffled 95th percentile": round(float(np.percentile(NULL[m], 95)), 3), "p-value": round(pvals[m], 3) if m in pvals else ""} for m in MODELS]
display(pd.DataFrame(null_rows))
# ---- what chance alone gives on this test set: random scores per input combination ----
cell_id = test.groupby(INPUTS).ngroup().values; n_cells = cell_id.max() + 1
rr = np.random.default_rng(7); rand_ap = np.array([average_precision_score(y_test, rr.random(n_cells)[cell_id]) for _ in range(2000)])
RESULTS["null"] = {m: dict(mean=round(float(NULL[m].mean()), 3), p95=round(float(np.percentile(NULL[m], 95)), 3), max=round(float(NULL[m].max()), 3)) for m in MODELS}
RESULTS["pvals"] = {m: round(v, 3) for m, v in pvals.items()}; RESULTS["n_null"] = N_NULL
RESULTS["chance"] = dict(mean=round(float(rand_ap.mean()), 3), p95=round(float(np.percentile(rand_ap, 95)), 3))
LEAK["null_mean"] = {m: float(NULL[m].mean()) for m in MODELS}; LEAK["chance_p95"] = float(np.percentile(rand_ap, 95)); LEAK["chance_mean"] = float(rand_ap.mean())
display(Markdown(f"**Reading.** With shuffled labels the models score {NULL['Logistic regression'].mean():.3f} (logistic) and {NULL['Gradient boosting'].mean():.3f} (gradient boosting) on average. Random scores on this test set give {rand_ap.mean():.3f} on average, so the guessing level is higher than 0.10 here. "
                 f"The real logistic regression score has p = {pvals['Logistic regression']:.3f}. The real gradient boosting score has p = {pvals['Gradient boosting']:.3f}."))
''')

md("""
## Stage 5. Repeated test: every possible way to pick the test questions
The locked test set is one choice of 6 questions out of many. A different choice could give a different score. Here we try **all of them**.

There are 3 questions in each of the 6 categories, so there are 3 x 3 x 3 x 3 x 3 x 3 = **729** ways to pick one test question per category. For each way, we train on the other 12 questions with the D4 settings, and score on the 6 picked questions. We keep the D4 rule: a test set needs at least 10 yes answers.

**Fair warning:** the D4 settings were chosen using 12 training questions, and some questions in each draw were among them. So these scores are a little too hopeful. They show the *spread* more than the exact level.
""")
code('''
categories = sorted(data["category"].unique())
q_by_cat = {c: sorted(data[data.category == c].base_id.unique()) for c in categories}
q_pos = data.groupby("base_id")["y"].sum()
DRAWS, n_skip, n_total = [], 0, 0
for combo in product(*[q_by_cat[c] for c in categories]):               # all 729 combinations
    n_total += 1
    if q_pos[list(combo)].sum() < 10: n_skip += 1; continue             # D4 rule: at least 10 yes answers in the test set
    te_mask = data.base_id.isin(combo); tr, te = data[~te_mask], data[te_mask]
    assert set(tr.base_id).isdisjoint(set(te.base_id))                  # no question on both sides
    yt = te["y"].values; row = {"test_questions": ",".join(combo), "n_pos": int(yt.sum()), "is_locked_split": sorted(combo) == sorted(TEST_IDS)}
    for m in MODELS:
        sc = metrics(yt, fit_predict(m, tr, te)); row[m + "|pr_auc"] = sc["pr_auc"]; row[m + "|precision20"] = sc["precision20"]
    DRAWS.append(row)
LEAK["draws_checked"] = len(DRAWS)
draws = pd.DataFrame(DRAWS)
assert draws["is_locked_split"].sum() == 1                               # the D4 split is one of the draws
print(f"{n_total} combinations | {n_skip} skipped (fewer than 10 yes answers) | {len(draws)} kept")

summary = []
for m in MODELS:
    v = draws[m + "|pr_auc"]
    summary.append({"Model": m, "Median PR-AUC": round(v.median(), 3), "5th to 95th percentile": f"{v.quantile(.05):.3f} to {v.quantile(.95):.3f}",
                    "Beats Prior": f"{100 * (v > draws['Prior|pr_auc']).mean():.0f}%", "Beats Rate by app": f"{100 * (v > draws['Rate by app|pr_auc']).mean():.0f}%"})
display(pd.DataFrame(summary))
RESULTS["draws"] = dict(total=n_total, skipped=n_skip, kept=len(draws),
    models={m: dict(median=round(float(draws[m + "|pr_auc"].median()), 3), p05=round(float(draws[m + "|pr_auc"].quantile(.05)), 3), p95=round(float(draws[m + "|pr_auc"].quantile(.95)), 3),
                    beats_prior=round(float((draws[m + "|pr_auc"] > draws["Prior|pr_auc"]).mean()), 3), beats_rate=round(float((draws[m + "|pr_auc"] > draws["Rate by app|pr_auc"]).mean()), 3),
                    median_precision20=round(float(draws[m + "|precision20"].median()), 3)) for m in MODELS},
    gb_beats_lr=round(float((draws["Gradient boosting|pr_auc"] > draws["Logistic regression|pr_auc"]).mean()), 3))
display(Markdown(f"**Reading.** Gradient boosting beats logistic regression in {100 * RESULTS['draws']['gb_beats_lr']:.0f}% of the draws. "
                 "Neither model is clearly better. Both beat the baselines in most draws, but the size of the gain changes a lot with the choice of test questions."))
''')
code('''
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.1), gridspec_kw={"width_ratios": [1, 1.15]})
ax = axes[0]
for i, m in enumerate(MODELS):
    lo, hi = RESULTS["ci"][m]["pr_auc"]; pt = float(point[m]["pr_auc"])
    ax.plot([lo, hi], [i, i], color=NAVY, lw=2); ax.scatter([pt], [i], s=36, color=INDIGO if i >= 2 else LAVENDER, zorder=3, edgecolor=NAVY)
    ax.text(hi + .012, i, f"{pt:.2f}", va="center", fontsize=8)
ax.axvline(float(y_test.mean()), color=ORANGE, ls="--", lw=1.2); ax.text(float(y_test.mean()) + .004, 3.62, "guessing", color=ORANGE, fontsize=7.5)
ax.set_yticks(range(4)); ax.set_yticklabels(MODELS); ax.invert_yaxis(); ax.set_xlim(0, 0.9)
ax.set_xlabel("Test PR-AUC with 95% range"); ax.set_title("A. Locked test set (6 questions)")
ax = axes[1]
data_box = [draws[m + "|pr_auc"].values for m in MODELS]
bp = ax.boxplot(data_box, vert=False, widths=.55, showfliers=False, patch_artist=True, whis=(5, 95))
for patch, c in zip(bp["boxes"], [LAVENDER, LAVENDER, INDIGO, INDIGO]): patch.set_facecolor(c); patch.set_alpha(.8)
for med in bp["medians"]: med.set_color(NAVY)
ax.set_yticks(range(1, 5)); ax.set_yticklabels(MODELS); ax.invert_yaxis(); ax.set_xlim(0, 0.9)
ax.axvline(float(data.y.mean()), color=ORANGE, ls="--", lw=1.2)
ax.set_xlabel("PR-AUC over all 729 test-question choices"); ax.set_title(f"B. Spread over {len(draws)} repeated tests (box = middle half, whiskers = 5th to 95th)")
fig.tight_layout(); fig.savefig(FIG_DIR / "fig02_metrics.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 2. Panel A: test PR-AUC with 95% range from redrawing the 6 test questions. Panel B: PR-AUC when every possible set of test questions is tried. The dashed line is guessing.*"))
''')

md("""
## Stage 6. Cost of errors
A model is only useful if its mistakes are cheap. There are two kinds of mistake. For the Sephora team they cost different things:

| Mistake | The model says | Reality | What happens in the business |
|---|---|---|---|
| **False positive (FP)** | Sephora will be named | It is not named | The team thinks this question is fine and **skips a real gap** |
| **False negative (FN)** | Sephora will not be named | It is named | The team **spends time fixing something that already works** |

**We do not know the real rupee cost of either.** Nobody has measured it. So we do not invent a number. Instead we compare four cost cases, with costs in simple units:

| Case | A missed gap costs | A wasted fix costs |
|---|---|---|
| A | 1 unit | 3 units |
| B | 1 unit | 1 unit |
| C | 3 units | 1 unit |
| D | 10 units | 1 unit |

For each case we pick the cut-off score using the **validation folds only** (the test set plays no part). Then we count the cost on the locked test set, per 100 answers. We compare with two simple rules that need no model: **"say nobody is named"** (the team checks every question, which is what happens today) and **"say everybody is named"** (the team checks nothing).
""")
code('''
FOLDS = [(train_val["base_id"].map(FOLD_OF_Q).values != k, train_val["base_id"].map(FOLD_OF_Q).values == k) for k in (1, 2, 3, 4)]
def oof_scores(model_name):
    o = np.zeros(len(train_val))
    for tr_mask, va_mask in FOLDS:                                         # the D4 validation folds
        name, params = SPECS[model_name]
        o[va_mask] = make_model(name, params, SEED).fit(train_val[tr_mask], y_tv[tr_mask]).predict_proba(train_val[va_mask])[:, 1]
    return o
OOF = {m: oof_scores(m) for m in ["Logistic regression", "Gradient boosting"]}
TEST_S = {m: P[m][0] for m in ["Logistic regression", "Gradient boosting"]}   # seed 42 predictions on the test set

def confusion(y, s, t):
    flag = s >= t
    return dict(TP=int((flag & (y == 1)).sum()), FP=int((flag & (y == 0)).sum()), FN=int((~flag & (y == 1)).sum()), TN=int((~flag & (y == 0)).sum()))
def cost(c, gap, fix): return c["FP"] * gap + c["FN"] * fix                # FP = missed gap; FN = wasted fix
def cut_candidates(s): return np.append(np.unique(s), np.inf)                # inf = never say "named"
def best_cut(y, s, gap, fix): return min(cut_candidates(s), key=lambda t: (cost(confusion(y, s, t), gap, fix), -t if np.isfinite(t) else 0))
def f1_cut(y, s):
    def f1(t):
        c = confusion(y, s, t); return 2 * c["TP"] / max(2 * c["TP"] + c["FP"] + c["FN"], 1)
    return max(np.unique(s), key=f1)

# ---- Confusion counts at the cut-off that gives the best F1 on validation (cut-off chosen WITHOUT the test set) ----
conf_rows = []; CUTS = {}
for m in OOF:
    t = f1_cut(y_tv, OOF[m]); CUTS[m] = float(t); c = confusion(y_test, TEST_S[m], t)
    conf_rows.append({"Model": m, "Cut-off": round(float(t), 3), **c, "Flagged as named": c["TP"] + c["FP"], "Precision": round(c["TP"] / max(c["TP"] + c["FP"], 1), 3), "Recall": round(c["TP"] / max(c["TP"] + c["FN"], 1), 3)})
display(Markdown("**Table 6.1 Mistakes on the locked test set** (cut-off with the best F1 on the validation folds)")); display(pd.DataFrame(conf_rows))

# ---- Cost per 100 answers for three cost ratios ----
n_t, n_pos_t = len(y_test), int(y_test.sum())
COST = []
for case, gap, fix in [("A", 1, 3), ("B", 1, 1), ("C", 3, 1), ("D", 10, 1)]:
    row = {"Case": f"{case}: gap {gap}, fix {fix}", "Say nobody is named": round(100 * n_pos_t * fix / n_t, 1), "Say everybody is named": round(100 * (n_t - n_pos_t) * gap / n_t, 1)}
    for m in OOF:
        t = best_cut(y_tv, OOF[m], gap, fix); c = confusion(y_test, TEST_S[m], t)
        row[m] = round(100 * cost(c, gap, fix) / n_t, 1); row[m + " (cut-off)"] = round(float(t), 3) if np.isfinite(t) else "never"
    COST.append(row)
cost_table = pd.DataFrame(COST); display(Markdown("**Table 6.2 Cost per 100 answers on the locked test set, in cost units** (lower is better)")); display(cost_table)
RESULTS["confusion"] = conf_rows; RESULTS["cost"] = COST
best_by_ratio = {r["Case"]: min(["Say nobody is named", "Say everybody is named", "Logistic regression", "Gradient boosting"], key=lambda k: r[k]) for r in COST}
RESULTS["best_by_ratio"] = best_by_ratio; print(best_by_ratio)
''')

md("""
## Stage 7. Error analysis: where does the model fail?
The locked test set has only 22 yes answers, which is too few to study mistakes in detail. So here we use **leave-one-question-out**: for each of the 18 questions in turn, we train on the other 17 and predict that one. Every answer then gets a prediction from a model that never saw its question. We use the D4 settings. This is for understanding the errors only. It does not choose anything.
""")
code('''
loq = {m: np.zeros(len(data)) for m in ["Logistic regression", "Gradient boosting"]}
for q in sorted(data.base_id.unique()):
    mask = (data.base_id == q).values
    for m in loq: loq[m][mask] = fit_predict(m, data[~mask], data[mask])
data["pred_gb"], data["pred_lr"] = loq["Gradient boosting"], loq["Logistic regression"]
data["in_locked_test"] = data.base_id.isin(TEST_IDS)

# ---- Pooled leave-one-question-out scores ----
loq_scores = {m: metrics(data["y"].values, loq[m]) for m in loq}
print({m: {k: round(float(v), 3) for k, v in s.items()} for m, s in loq_scores.items()}, "| guessing:", round(float(data.y.mean()), 3))

# ---- Table 7.1: question by question ----
byq = data.groupby("base_id").agg(category=("category", "first"), rows=("y", "size"), yes=("y", "sum"), actual=("y", "mean"), predicted_gb=("pred_gb", "mean"), predicted_lr=("pred_lr", "mean"), locked_test=("in_locked_test", "first")).reset_index()
byq["gap_gb"] = byq["predicted_gb"] - byq["actual"]
display(Markdown("**Table 7.1 Question by question: actual Sephora rate and what the model predicted** (leave-one-question-out)"))
display(byq.round(3).sort_values("gap_gb"))
within = data.groupby(["category", "base_id"])["y"].mean().groupby("category").agg(lowest="min", highest="max").round(3)
within["predicted_range_gb"] = data.groupby(["category", "base_id"])["pred_gb"].mean().groupby("category").agg(lambda s: f"{s.min():.2f} to {s.max():.2f}")
display(Markdown("**Table 7.2 Within each category, the real rate differs a lot between questions. The model cannot see this.**")); display(within)

# ---- Table 7.3: subgroups ----
sub_rows = []
for col in ["engine", "language", "category", "question_type"]:
    for val, g in data.groupby(col):
        sub_rows.append({"Group": col, "Value": val, "Answers": len(g), "Yes answers": int(g.y.sum()), "Actual %": round(100 * g.y.mean(), 1),
                         "Predicted % (gradient boosting)": round(100 * g.pred_gb.mean(), 1), "Predicted % (logistic)": round(100 * g.pred_lr.mean(), 1)})
subgroups = pd.DataFrame(sub_rows); subgroups["Gap (points)"] = (subgroups["Predicted % (gradient boosting)"] - subgroups["Actual %"]).round(1)
display(Markdown("**Table 7.3 Subgroups: actual versus predicted Sephora rate**")); display(subgroups)

# ---- Locked test set: which questions produce the mistakes? ----
tq = test.copy(); tq["s"] = TEST_S["Gradient boosting"]; t_gb = CUTS["Gradient boosting"]; tq["flag"] = tq["s"] >= t_gb
lock_rows = tq.groupby("base_id").agg(category=("category", "first"), rows=("y", "size"), yes=("y", "sum"), flagged=("flag", "sum")).reset_index()
lock_rows["caught_yes"] = tq[tq.y == 1].groupby("base_id")["flag"].sum().reindex(lock_rows.base_id).fillna(0).astype(int).values
display(Markdown("**Table 7.4 Locked test set, gradient boosting at the validation cut-off: which questions the model gets wrong**")); display(lock_rows)

byq.to_csv("error_by_question_d5.csv", index=False); subgroups.to_csv("error_by_subgroup_d5.csv", index=False)
worst_under = byq.sort_values("gap_gb").head(3)[["base_id", "category", "actual", "predicted_gb"]].round(3).to_dict("records")
worst_over = byq.sort_values("gap_gb", ascending=False).head(3)[["base_id", "category", "actual", "predicted_gb"]].round(3).to_dict("records")
RESULTS["loq"] = {m: {k: round(float(v), 3) for k, v in s.items()} for m, s in loq_scores.items()}
RESULTS["worst_under"], RESULTS["worst_over"] = worst_under, worst_over
RESULTS["within_category"] = within.reset_index().to_dict("records")
RESULTS["subgroups"] = subgroups.to_dict("records"); RESULTS["by_question"] = byq.round(4).to_dict("records"); RESULTS["locked_by_question"] = lock_rows.to_dict("records")
display(Markdown(f"**Reading.** The model sees only the app, language, question type and category. So all questions in one category look alike to it, yet their real Sephora rates differ a lot (Table 7.2). "
                 f"The model most **under-predicts** {worst_under[0]['base_id']} (actual {100*worst_under[0]['actual']:.0f}%, predicted {100*worst_under[0]['predicted_gb']:.0f}%) and most **over-predicts** {worst_over[0]['base_id']} (actual {100*worst_over[0]['actual']:.0f}%, predicted {100*worst_over[0]['predicted_gb']:.0f}%). "
                 "The main reason it fails is not the app or the language. It is that **what the question asks** matters more than anything we feed the model."))
''')
code('''
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.3), gridspec_kw={"width_ratios": [1.05, 1]})
ax = axes[0]
for _, r in byq.iterrows():
    ax.scatter(100 * r.actual, 100 * r.predicted_gb, s=34, color=ORANGE if r.locked_test else INDIGO, edgecolor=NAVY, zorder=3)
    ax.text(100 * r.actual + 0.8, 100 * r.predicted_gb + 0.4, r.base_id, fontsize=6.5, color=NAVY)
lim = 100 * max(byq.actual.max(), byq.predicted_gb.max()) + 6
ax.plot([0, lim], [0, lim], color=GREY, ls="--", lw=1); ax.set_xlim(0, lim); ax.set_ylim(0, lim)
ax.set_xlabel("Actual Sephora rate in the question (%)"); ax.set_ylabel("Predicted by the model (%)"); ax.set_title("A. Each dot is one question")
ax.text(lim * .97, lim * .90, "on the line = right", ha="right", fontsize=7, color=GREY)
ax = axes[1]
order = subgroups[subgroups.Group.isin(["engine", "language"])].reset_index(drop=True)
y_pos = np.arange(len(order))
ax.barh(y_pos - .18, order["Actual %"], height=.34, color=INDIGO, label="Actual"); ax.barh(y_pos + .18, order["Predicted % (gradient boosting)"], height=.34, color=LAVENDER, label="Predicted")
ax.set_yticks(y_pos); ax.set_yticklabels(order["Value"]); ax.invert_yaxis(); ax.set_xlabel("Sephora named (%)"); ax.set_title("B. By AI app and language"); ax.legend(frameon=False, fontsize=7.5, loc="lower right")
fig.tight_layout(); fig.savefig(FIG_DIR / "fig03_errors.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 3. Panel A: actual versus predicted Sephora rate for each of the 18 questions (orange = locked test questions). Panel B: actual versus predicted rate by AI app and language.*"))
''')

md("""
## Stage 8. Robustness: change the data a little and watch the score
If a result is real, it should not fall apart when we make small changes. We keep the D4 split and the D4 settings, and change one thing at a time. The test is scored the same way.

| Change | Why we try it |
|---|---|
| **Strict set** | Drops answers flagged as repeated text (D2). Checks that copy-paste answers do not help the score. |
| **English only / Hinglish only** | Checks that the score does not depend on one language. |
| **No API answers** | The API answers were collected differently. Checks that they do not drive the result. |
| **Drop the question with most yes answers (training only)** | Checks that one unusual question is not carrying the model. |
| **Flip 10% of training labels at random (10 repeats)** | The yes/no label is a text rule and can be wrong. Checks how sensitive the model is to label errors. |
| **Shuffle the training labels (200 repeats)** | A sanity check. If the labels carry no information, the score must fall to the level of chance. If it stays high, something leaks. |
""")
code('''
def run_variant(label, tr, te, y_train_override=None):
    # Scores all four models on one variant of the data. Returns PR-AUC per model
    out = {"Variant": label, "Train answers": len(tr), "Test answers": len(te), "Test yes": int(te["y"].sum())}
    for m in MODELS:
        name, params = SPECS[m]
        ytr = tr["y"].values if y_train_override is None else y_train_override
        s = make_model(name, params, SEED).fit(tr, ytr).predict_proba(te)[:, 1]
        out[m] = metrics(te["y"].values, s)["pr_auc"]
    return out

top_q = train_val.groupby("base_id")["y"].sum().idxmax()
VARIANTS = [run_variant("As in D4 (reference)", train_val, test),
            run_variant("Strict set only", train_val[train_val.use_strict], test[test.use_strict]),
            run_variant("English only", train_val[train_val.language == "en"], test[test.language == "en"]),
            run_variant("Hinglish only", train_val[train_val.language == "hinglish"], test[test.language == "hinglish"]),
            run_variant("No API answers", train_val[train_val.collection_method != "api"], test[test.collection_method != "api"]),
            run_variant(f"Drop question {top_q} from training", train_val[train_val.base_id != top_q], test)]
# ---- repeated perturbations: mean and range ----
def repeated(label, make_labels, n):
    runs = []
    for i in range(n):
        yy = make_labels(np.random.default_rng(SEED + i)); runs.append(run_variant(label, train_val, test, y_train_override=yy))
    df = pd.DataFrame(runs); out = {"Variant": label, "Train answers": len(train_val), "Test answers": len(test), "Test yes": int(y_test.sum())}
    for m in MODELS: out[m] = float(df[m].mean()); out[m + "|min"] = float(df[m].min()); out[m + "|max"] = float(df[m].max())
    return out
def flip10(r):
    yy = y_tv.copy(); idx = r.choice(len(yy), size=int(0.10 * len(yy)), replace=False); yy[idx] = 1 - yy[idx]; return yy
VARIANTS.append(repeated("Flip 10% of training labels", flip10, 10))
shuf = {"Variant": f"Shuffle training labels ({N_NULL} repeats)", "Train answers": len(train_val), "Test answers": len(test), "Test yes": int(y_test.sum())}
for m in MODELS: shuf[m] = float(NULL[m].mean()); shuf[m + "|min"] = float(NULL[m].min()); shuf[m + "|max"] = float(NULL[m].max())
VARIANTS.append(shuf)
rob = pd.DataFrame(VARIANTS)
view = rob[["Variant", "Train answers", "Test answers", "Test yes"] + MODELS].copy()
display(Markdown("**Table 8.1 Test PR-AUC when the data is changed** (guessing is about the share of yes answers in that test set)")); display(view.round(3))

ref = rob.iloc[0]
for m in ["Logistic regression", "Gradient boosting"]: rob[m + " change"] = rob[m] - ref[m]
shuffle_row = rob.iloc[-1]
LEAK["shuffle_gb"], LEAK["shuffle_lr"] = float(shuffle_row["Gradient boosting"]), float(shuffle_row["Logistic regression"])
RESULTS["robust"] = rob[["Variant", "Train answers", "Test answers", "Test yes"] + MODELS].round(4).to_dict("records")
RESULTS["robust_ranges"] = {r["Variant"]: {m: [round(float(r[m + "|min"]), 3), round(float(r[m + "|max"]), 3)] for m in MODELS} for _, r in rob.iterrows() if isinstance(r.get("Prior|min"), float) and not np.isnan(r["Prior|min"])}
display(Markdown(f"**Reading.** With shuffled labels, the average test PR-AUC is {shuffle_row['Gradient boosting']:.3f} for gradient boosting and {shuffle_row['Logistic regression']:.3f} for logistic regression. The average with no label information is what chance gives on this test set (Stage 4.1). "
                 "The other changes move the scores, some a lot. The table shows which changes the models can survive."))
''')
code('''
fig, ax = plt.subplots(figsize=(9.2, 3.2))
labels = list(rob["Variant"]); yp = np.arange(len(labels))
ax.barh(yp - .2, rob["Gradient boosting"], height=.36, color=INDIGO, label="Gradient boosting")
ax.barh(yp + .2, rob["Logistic regression"], height=.36, color=LAVENDER, label="Logistic regression")
ax.scatter(rob["Prior"], yp, marker="|", s=180, color=ORANGE, zorder=4, label="Prior (guessing)")
for i, r in rob.iterrows(): ax.text(max(r["Gradient boosting"], r["Logistic regression"]) + .008, i, f'{r["Gradient boosting"]:.2f} / {r["Logistic regression"]:.2f}', va="center", fontsize=7)
ax.set_yticks(yp); ax.set_yticklabels(labels, fontsize=8); ax.invert_yaxis(); ax.set_xlabel("Test PR-AUC (higher is better). Labels show gradient boosting / logistic regression."); ax.set_xlim(0, max(rob[["Gradient boosting", "Logistic regression"]].max()) + .12)
ax.legend(frameon=False, fontsize=7.5, loc="lower right"); ax.set_title("Robustness: test PR-AUC when the data is changed")
fig.savefig(FIG_DIR / "fig04_robustness.png", dpi=200, bbox_inches="tight"); plt.show()
display(Markdown("*Figure 4. Robustness. Each bar is the test PR-AUC after one change to the data. The orange tick is the prior (guessing).*"))
''')

md("""
## Stage 9. Leakage checklist
**Question from the guide:** *Did any information from the test set, or from the future, reach the training?*

Each item is marked **Pass**, **Fail** or **Not applicable (N/A)**, with the evidence. The code runs the checks and stops the notebook if a hard check fails. Two items are marked honestly because they are not clean.
""")
code('''
d4_log = pd.read_csv(D4_DIR / "experiment_log_d4_v1.csv")
FORBIDDEN = {"nykaa_named", "tira_named", "purplle_named", "n_retailers_named", "sephora_first_pos", "n_urls", "n_domains", "answer_words", "answer_chars",
             "citation_urls", "full_response_text", "sephora_named", "y", "citations_present"}
shared_text = set(train_val.full_response_text) & set(test.full_response_text)
shared_twin = set(train_val.base_id) & set(test.base_id)
tune_before_test = (d4_log[d4_log.stage == "tuning"].eval_on == "validation_oof").all() and (d4_log[d4_log.stage == "final_test"].eval_on == "test").all()
final_runs = int((d4_log.stage == "final_test").sum()); tuning_runs = int((d4_log.stage == "tuning").sum())
pipeline_ok = all(isinstance(make_model(*SPECS[m], SEED), Pipeline) for m in ["Logistic regression", "Gradient boosting"])
no_date_input = not any("date" in c for c in INPUTS)
design_date_ok = True
rows = [
 ("1", "No question is in both the training part and the test part", "Pass" if not shared_twin else "Fail", f"{len(shared_twin)} questions shared. Split by question (base_id), so English and Hinglish versions and all repeat runs stay together."),
 ("2", "No column that comes from the answer is used as an input", "Pass" if not (set(INPUTS) & FORBIDDEN) else "Fail", "Inputs are only: " + ", ".join(INPUTS) + ". No Nykaa flag, link count, answer length, answer text or answer position."),
 ("3", "Encoding and model learn from the training rows only", "Pass" if pipeline_ok else "Fail", "Encoding sits inside a scikit-learn Pipeline, so it is refitted on the training rows of each fit."),
 ("4", "The test set did not choose any model or setting in D4", "Pass" if tune_before_test else "Fail", f"D4 log: all {tuning_runs} tuning runs were scored on validation folds only. The test set was scored in {final_runs} final runs, after the choices were made."),
 ("5", "Every repeated or re-drawn test keeps each question on one side", "Pass" if LEAK.get("draws_checked", 0) > 0 else "Fail", f"{LEAK.get('draws_checked')} repeated tests in Stage 5. The code asserts that no question is on both sides in every one."),
 ("6", "The cut-off score and the cost choices were made without the test set", "Pass", f"Cut-offs come from the validation folds only (Stage 6). Cut-offs used: {', '.join(f'{m} {v:.3f}' for m, v in CUTS.items())}."),
 ("7", "Identical answer text appears on both sides of the split", "Pass" if not shared_text else "Fail", f"{len(shared_text)} answer texts are shared. Answer text is not an input, so a shared text could not leak into the model by itself."),
 ("8", "Sanity check: the model learns nothing when the training labels are shuffled", "Pass" if max(LEAK["null_mean"]["Gradient boosting"], LEAK["null_mean"]["Logistic regression"]) <= LEAK["chance_p95"] else "Fail", f"With shuffled labels, test PR-AUC averages {LEAK['null_mean']['Gradient boosting']:.3f} (gradient boosting) and {LEAK['null_mean']['Logistic regression']:.3f} (logistic) over {N_NULL} repeats. Random scores on this test set give {LEAK['chance_mean']:.3f} on average (95th percentile {LEAK['chance_p95']:.3f}). A leak would push shuffled scores far above that."),
 ("9", "Future information: the split respects time order", "N/A", f"The design is not time-aware, because {int((raw.run_date_iso == '').sum())} of {len(raw)} rows have no run date and the waves overlap. No date is used as an input" + (" (checked)." if no_date_input else " (CHECK FAILED).") + " Change over time is untested (D6)."),
 ("10", "The model chosen by the declared rule was picked without the test set", "Pass" if d4["val_winner"] == "Gradient boosting" else "Fail", f"Rule fixed in D4: the best validation score wins. That is {d4['val_winner']}."),
 ("11", "Logistic regression was kept for D5 without seeing the test score", "Fail (minor)", f"Logistic regression was NOT the validation winner. It was kept for D5 because it had the highest test score in D4 ({d4['test']['Logistic reg.']['pr_auc']:.3f}). So its test score is not a clean, pre-declared result. It does not change the chosen model."),
]
checklist = pd.DataFrame(rows, columns=["#", "Check", "Result", "Evidence"])
pd.set_option("display.max_colwidth", 200); display(checklist)
hard_fail = checklist[(checklist["Result"] == "Fail")]
assert hard_fail.empty, "A hard leakage check failed"
RESULTS["checklist"] = checklist.to_dict("records")
''')

md("""
## Stage 10. Save the results. Limitations. How to rerun

### Limitations, stated plainly
- **Only 18 different questions.** All 671 answers come from 18 questions. Scores move a lot with the choice of test questions (Stage 5).
- **The test set is small.** 6 questions and 22 yes answers. The 95% ranges are wide (Stage 4).
- **The model sees four inputs only.** The app, language, question type and category. It cannot see what the question asks, and that matters most (Stage 7).
- **Costs are not measured.** The cost table uses ratios, not real rupee figures (Stage 6).
- **The label is a text rule.** "Sephora" in the answer means yes. It does not say whether the answer recommends Sephora well.
- **No test of change over time.** The design is not time-aware (D6).
- **D4 settings were tuned on 12 questions.** The repeated tests reuse those settings, so they are a little too hopeful.
""")
code('''
RESULTS["sha256"] = checksum
with open("results_d5.json", "w") as f: json.dump(RESULTS, f, indent=1, default=str)
draws.to_csv("repeated_tests_d5.csv", index=False)
print("Saved: results_d5.json, repeated_tests_d5.csv, error_by_question_d5.csv, error_by_subgroup_d5.csv, figs/fig01 to fig04")
''')
md("""
### How to rerun
1. Use Python 3.13 (recent versions should also work). Install the libraries: `pip install -r requirements.txt`.
2. Keep the D2 data at `../d2_data_audit/data/processed/data-v1.0/` and the D4 files at `../d4_modelling/`. The repository layout already does this. The notebook checks the data checksum and checks that it gets back the D4 test scores.
3. Open `ANCP_TO_D5_evaluation.ipynb` and choose *Kernel > Restart and Run All*. It takes a few minutes (Stage 5 fits 729 x 4 models).
4. It rewrites `results_d5.json`, the CSV files and the charts in `figs/`. Every random choice uses a fixed seed, so the numbers repeat.

### What the tag `d5-v1` is
A tag is a named bookmark in GitHub. When we submit, we put the tag `d5-v1` on the exact version of the notebook we hand in. Anyone can open that tag and see exactly what we submitted, even if we change the files later.
""")
nb = nbf.v4.new_notebook(); nb["cells"] = C
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}
nbf.write(nb, "ANCP_TO_D5_evaluation.ipynb"); print("cells", len(C))
