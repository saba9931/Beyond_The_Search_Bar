"""Beyond the Search Bar: prototype (Team O).
One file. Three tabs: 1 Visibility dashboard, 2 Score a question, 3 What to fix first.
Data: data-v1.0 (D2). Model: logistic regression, the model chosen in D4/D5.
Run:  streamlit run app.py   (from this folder)
"""
# ---------- Libraries (what each is for) ----------
import hashlib                       # check the data file is the D2 file
from pathlib import Path             # find the data folder
import numpy as np                   # numbers
import pandas as pd                  # tables
import streamlit as st               # the web page
from sklearn.compose import ColumnTransformer       # one-hot encoding of the inputs
from sklearn.linear_model import LogisticRegression  # the model (D4 settings: C = 1)
from sklearn.preprocessing import OneHotEncoder     # turn categories into 0/1 columns
from sklearn.pipeline import Pipeline               # encoding + model together

st.set_page_config(page_title="Beyond the Search Bar", page_icon="🔍", layout="wide")

APP_NAMES = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini",
             "google_ai_mode": "Google AI Mode", "perplexity": "Perplexity"}
LANG_NAMES = {"en": "English", "hinglish": "Hinglish"}
QTYPE_NAMES = {"need": "Need (what suits me?)", "budget": "Budget (best under a price)", "shortlist": "Shortlist (top picks)"}
CAT_NAMES = {"acne_skincare": "Acne skincare", "foundation": "Foundation", "fragrance": "Fragrance",
             "haircare": "Haircare", "lipstick": "Lipstick", "sunscreen": "Sunscreen"}
INPUTS = ["engine", "language", "question_type", "category"]   # D4 feature set FS1: known before the answer


# ---------- Load data (checked against the D2 checksum) ----------
@st.cache_data
def load_data():
    here = Path(__file__).resolve().parent
    data_dir = next((p for p in [here.parent / "d2_data_audit" / "data" / "processed" / "data-v1.0",
                                 here / "data" / "processed" / "data-v1.0"] if (p / "responses_clean_v1.0.csv").exists()), None)
    if data_dir is None:
        st.error("data-v1.0 not found. Keep this folder inside deliverables/ next to d2_data_audit/.")
        st.stop()
    f = data_dir / "responses_clean_v1.0.csv"
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    ok = sha in (data_dir.parent.parent / "CHECKSUMS.sha256").read_text()
    raw = pd.read_csv(f, dtype=str, keep_default_na=False)
    for c in ["sephora_named", "nykaa_named", "tira_named"]:
        raw[c] = raw[c].eq("TRUE")
    return raw, sha, ok


@st.cache_resource
def train_model(df):
    """Logistic regression (C = 1), trained on all product-question answers (the D4 modelling set)."""
    prod = df[(df.use_in_model == "yes") & (df.question_type != "where_to_buy")]
    enc = ColumnTransformer([("onehot", OneHotEncoder(handle_unknown="ignore"), INPUTS)])
    model = Pipeline([("encode", enc), ("model", LogisticRegression(C=1.0, max_iter=2000, random_state=42))])
    model.fit(prod[INPUTS], prod["sephora_named"].astype(int))
    return model, float(prod["sephora_named"].mean()), len(prod)


raw, sha, sha_ok = load_data()
analysis = raw[raw.use_in_model == "yes"].copy()          # D3 analysis set (706 answers)
model, base_rate, n_train = train_model(raw)


def rate_table(df, by):
    g = df.groupby(by).agg(answers=("sephora_named", "size"), sephora=("sephora_named", "mean"), nykaa=("nykaa_named", "mean"), tira=("tira_named", "mean"))
    g["gap_pts"] = (g.nykaa - g.sephora) * 100
    return g


# ---------- Header ----------
st.title("🔍 Beyond the Search Bar")
st.caption("How often do AI shopping answers name Sephora India, Nykaa and Tira? Pilot: beauty and skincare, India. Team O, XIME Bangalore.")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Answers analysed", f"{len(analysis)}")
c2.metric("Sephora named", f"{analysis.sephora_named.mean()*100:.1f}%")
c3.metric("Nykaa named", f"{analysis.nykaa_named.mean()*100:.1f}%")
c4.metric("Tira named", f"{analysis.tira_named.mean()*100:.1f}%")

tab1, tab2, tab3 = st.tabs(["1. Visibility dashboard", "2. Score a question", "3. What to fix first"])

# ---------- Tab 1: dashboard ----------
with tab1:
    st.subheader("Who gets named, by AI app")
    by_app = rate_table(analysis, "engine").rename(index=APP_NAMES)
    st.bar_chart((by_app[["sephora", "nykaa", "tira"]] * 100).rename(columns={"sephora": "Sephora", "nykaa": "Nykaa", "tira": "Tira"}),
                 y_label="% of answers", x_label="AI app", stack=False)
    st.subheader("Who gets named, by product category")
    prod_cat = analysis[analysis.category != "retailer"]
    by_cat = rate_table(prod_cat, "category").rename(index=CAT_NAMES)
    st.bar_chart((by_cat[["sephora", "nykaa", "tira"]] * 100).rename(columns={"sephora": "Sephora", "nykaa": "Nykaa", "tira": "Tira"}),
                 y_label="% of answers", x_label="Category", stack=False)
    st.subheader("Sephora vs Nykaa by question type")
    by_q = rate_table(analysis, "question_type")
    by_q.index = [QTYPE_NAMES.get(i, "Where to buy (retailer question)") if i != "where_to_buy" else "Where to buy (retailer question)" for i in by_q.index]
    st.dataframe((by_q[["answers", "sephora", "nykaa"]].assign(sephora=lambda d: (d.sephora*100).round(1), nykaa=lambda d: (d.nykaa*100).round(1))
                  .rename(columns={"sephora": "Sephora %", "nykaa": "Nykaa %"})), width="stretch")
    st.caption("Source: data-v1.0, D3 analysis set. Small groups give wide uncertainty: see the D3 notebook for confidence intervals.")

# ---------- Tab 2: scoring ----------
with tab2:
    st.subheader("How likely is Sephora to be named?")
    st.write("Pick a question set-up. The model (logistic regression from D4) returns the chance that the AI answer names Sephora India. It only uses things known before the answer: app, language, question type and category.")
    a, b, c, d = st.columns(4)
    app_sel = a.selectbox("AI app", list(APP_NAMES), format_func=APP_NAMES.get)
    lang_sel = b.selectbox("Language", list(LANG_NAMES), format_func=LANG_NAMES.get)
    q_sel = c.selectbox("Question type", list(QTYPE_NAMES), format_func=QTYPE_NAMES.get)
    cat_sel = d.selectbox("Category", list(CAT_NAMES), format_func=CAT_NAMES.get)
    row = pd.DataFrame([dict(engine=app_sel, language=lang_sel, question_type=q_sel, category=cat_sel)])
    p = float(model.predict_proba(row)[0, 1])
    m1, m2 = st.columns(2)
    m1.metric("Chance Sephora is named", f"{p*100:.1f}%", delta=f"{(p-base_rate)*100:+.1f} points vs average ({base_rate*100:.1f}%)")
    m2.metric("Rating", "High" if p >= 0.25 else ("Medium" if p >= 0.12 else "Low"))
    st.caption("Rating: High = 25% or more, Medium = 12% to 25%, Low = below 12%.")
    st.write("Same app, language and question type across every category:")
    grid = pd.DataFrame([dict(engine=app_sel, language=lang_sel, question_type=q_sel, category=k) for k in CAT_NAMES])
    st.bar_chart(pd.Series(model.predict_proba(grid)[:, 1] * 100, index=[CAT_NAMES[k] for k in CAT_NAMES], name="Chance Sephora is named (%)"),
                 y_label="Chance Sephora is named (%)")
    st.info("Treat this as a triage score, not a promise. On questions the model had never seen (D4 test), it scored PR-AUC 0.393 against 0.100 for guessing, so it ranks better than chance, but individual questions vary a lot (D5).")

# ---------- Tab 3: recommendations ----------
with tab3:
    st.subheader("Where Sephora loses most ground to Nykaa")
    st.write("Each row is an app and category. **Gap** = Nykaa named % minus Sephora named %. Rows are ranked by gap, among combinations with at least 10 answers.")
    cell = analysis[analysis.category != "retailer"].groupby(["category", "engine"]).agg(
        answers=("sephora_named", "size"), sephora=("sephora_named", "mean"), nykaa=("nykaa_named", "mean")).reset_index()
    cell = cell[cell.answers >= 10].copy()
    cell["gap"] = (cell.nykaa - cell.sephora) * 100
    cell = cell.sort_values("gap", ascending=False).head(10)
    show = pd.DataFrame({"Category": cell.category.map(CAT_NAMES), "AI app": cell.engine.map(APP_NAMES), "Answers": cell.answers,
                         "Sephora %": (cell.sephora * 100).round(1), "Nykaa %": (cell.nykaa * 100).round(1), "Gap (points)": cell.gap.round(1)})
    st.dataframe(show.reset_index(drop=True), width="stretch", hide_index=True)
    st.markdown("""
**Who should act:** Sephora India's digital marketing, product-content and e-commerce SEO team.

**What to do first**
1. Start with the top rows above: improve product pages, product feeds and reviews for those categories, and check how those apps describe Sephora.
2. Focus on product questions (need, budget, shortlist). Sephora is named in almost all "where to buy" answers but in only about one in ten product answers.
3. Re-run the same fixed question set after each change and compare, using several runs per question (cited websites change between repeats).
""")
    st.caption("Counts are small in some cells (10 to about 25 answers). Use this list to choose where to look first, not as proof.")

# ---------- Footer: traceability ----------
st.divider()
st.caption(f"Data version: data-v1.0 | file checksum {'matches' if sha_ok else 'DOES NOT MATCH'} D2 ({sha[:12]}...) | rows {len(raw)} | model trained on {n_train} product-question answers | seed 42")
