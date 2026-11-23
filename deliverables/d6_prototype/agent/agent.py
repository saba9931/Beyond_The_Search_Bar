"""Beyond the Search Bar: the agent (Team O).

The loop from the charter, as one LangGraph graph:

    MEASURE -> DIAGNOSE -> RECOMMEND -> DRAFT -> [HUMAN APPROVAL] -> PLAN -> RE-TEST -> REPORT

Everything is in this one file, in numbered stages. The agent only stops for a person at the approval step.
It reads data-v1.0 (D2). It makes no paid calls. Every output row keeps the run id and the data checksum.

Run (from this folder):
    python agent.py                  asks you which recommendations to approve
    python agent.py --auto-approve   approves the top recommendations without asking (for a demo or a test)
    python agent.py --retest-file NEW.csv   re-test against a new batch of answers (same columns as data-v1.0)
"""
# ---------- Libraries (what each is for) ----------
import argparse                                    # command-line options
import hashlib                                     # SHA-256 check of the data file
import json                                        # save results
import sys
from datetime import datetime, timezone            # run id and timestamps
from importlib.metadata import version             # record library versions
from pathlib import Path                           # file paths
from typing import Any, TypedDict                  # the agent's shared state

import numpy as np                                 # numbers and the bootstrap
import pandas as pd                                # tables
from scipy.stats import norm                       # p-values for the re-test
from sklearn.compose import ColumnTransformer      # one-hot encoding
from sklearn.linear_model import LogisticRegression  # the D4 model, used to score each cell
from sklearn.pipeline import Pipeline              # encoding + model together
from sklearn.preprocessing import OneHotEncoder    # categories to 0/1 columns
from langgraph.checkpoint.memory import MemorySaver     # remembers the run while it waits for the human
from langgraph.graph import END, START, StateGraph      # the graph
from langgraph.types import Command, interrupt          # pause for approval, then resume

# ---------- Settings (one place) ----------
SEED = 42
FOCAL, RIVAL = "sephora_named", "nykaa_named"      # the brand we help, and the main competitor
INPUTS = ["engine", "language", "question_type", "category"]   # D4 inputs: known before the answer
APP = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini", "google_ai_mode": "Google AI Mode", "perplexity": "Perplexity"}
CAT = {"acne_skincare": "Acne skincare", "foundation": "Foundation", "fragrance": "Fragrance", "haircare": "Haircare", "lipstick": "Lipstick", "sunscreen": "Sunscreen"}
MIN_ANSWERS = 10         # smallest cell we will report
TOP_N = 5                # recommendations per run
HERE = Path(__file__).resolve().parent
DATA_DIRS = [HERE.parent.parent / "d2_data_audit" / "data" / "processed" / "data-v1.0", HERE / "data" / "processed" / "data-v1.0"]


class State(TypedDict, total=False):
    """Everything the agent knows. Each stage adds to it."""
    run_id: str; data_sha: str; data_ok: bool; n_rows: int; n_analysed: int
    model_coverage: dict; measure: dict; diagnosis: list; recs: list; drafts: list
    approved_ids: list; approval_note: str; plan: list; retest: dict; log: list


# ---------- Stage 0. Helpers ----------
def load_data(path_override=None):
    """Load data-v1.0 and check its checksum against D2."""
    d = next((p for p in DATA_DIRS if (p / "responses_clean_v1.0.csv").exists()), None)
    if d is None: sys.exit("data-v1.0 not found. Keep this folder at deliverables/d6_prototype/agent/ next to d2_data_audit.")
    f = Path(path_override) if path_override else d / "responses_clean_v1.0.csv"
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    ok = sha in (d.parent.parent / "CHECKSUMS.sha256").read_text()
    df = pd.read_csv(f, dtype=str, keep_default_na=False)
    for c in ["sephora_named", "nykaa_named", "tira_named"]: df[c] = df[c].eq("TRUE")
    return df, sha, ok, d


def wilson(k, n, z=1.96):
    """95% range for a rate (Wilson). Shows how sure we are about a percentage."""
    if n == 0: return (0.0, 0.0)
    p = k / n; den = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / den, (c + h) / den)


def cluster_gap(cell, B=2000, seed=SEED):
    """Gap = rival rate minus focal rate (in points). 95% range by resampling whole questions (answers to one question are not independent)."""
    rng = np.random.default_rng(seed)
    g = cell.groupby("base_id").apply(lambda x: pd.Series({"n": len(x), "d": (x[RIVAL].astype(int) - x[FOCAL].astype(int)).sum()}), include_groups=False)
    n, d = g["n"].to_numpy(), g["d"].to_numpy()
    point = float(d.sum() / n.sum() * 100)
    if len(g) < 2: return point, None, None
    idx = rng.integers(0, len(g), size=(B, len(g)))
    boots = d[idx].sum(1) / n[idx].sum(1) * 100
    return point, float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def two_prop_p(k1, n1, k2, n2):
    """Two-sided p-value: is the rate different between two batches of answers?"""
    if min(n1, n2) == 0: return None
    p = (k1 + k2) / (n1 + n2); se = np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return None if se == 0 else float(2 * (1 - norm.cdf(abs((k2 / n2 - k1 / n1) / se))))


def build_model(df):
    """D4 model: logistic regression (C = 1) on app, language, question type, category. Trained on product-question answers."""
    prod = df[(df.use_in_model == "yes") & (df.question_type != "where_to_buy")]
    pipe = Pipeline([("e", ColumnTransformer([("o", OneHotEncoder(handle_unknown="ignore"), INPUTS)])),
                     ("m", LogisticRegression(C=1.0, max_iter=2000, random_state=SEED))])
    return pipe.fit(prod[INPUTS], prod[FOCAL].astype(int))


def note(state, stage, msg):
    """Add a line to the run log (traceability)."""
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "run_id": state["run_id"], "stage": stage, "message": msg}
    print(f"[{stage}] {msg}"); return state.get("log", []) + [entry]


# ---------- Stage 1. MEASURE ----------
def measure(state: State) -> dict:
    """Is the brand named? How often, on which app, which category, which question type?"""
    df, sha, ok, _ = load_data(ARGS.data_file)
    an = df[df.use_in_model == "yes"]
    def rate(sub): return {"n": int(len(sub)), **{b: round(float(sub[c].mean()) * 100, 1) for b, c in [("sephora", FOCAL), ("nykaa", RIVAL), ("tira", "tira_named")]}}
    cov = df["model_status"].value_counts().to_dict()           # how well do we know which model answered?
    out = {"overall": rate(an),
           "by_app": {APP[k]: rate(v) for k, v in an.groupby("engine")},
           "by_category": {CAT.get(k, k): rate(v) for k, v in an.groupby("category") if k != "retailer"},
           "by_question_type": {k: rate(v) for k, v in an.groupby("question_type")}}
    lo, hi = wilson(int(an[FOCAL].sum()), len(an)); out["sephora_ci95"] = [round(float(lo) * 100, 1), round(float(hi) * 100, 1)]
    log = note(state, "MEASURE", f"{len(an)} answers analysed from {len(df)}. Sephora named {out['overall']['sephora']}% (95% range {out['sephora_ci95'][0]} to {out['sephora_ci95'][1]}), Nykaa {out['overall']['nykaa']}%.")
    if not ok: log = log + note({**state, "log": log}, "MEASURE", "WARNING: data checksum does not match D2.")
    return {"data_sha": sha, "data_ok": ok, "n_rows": len(df), "n_analysed": len(an), "model_coverage": cov, "measure": out, "log": log}


# ---------- Stage 2. DIAGNOSE ----------
def diagnose(state: State) -> dict:
    """Where does the rival appear and we do not? Gap = rival % minus focal %, by app and category, with an honest range."""
    df, *_ = load_data(ARGS.data_file); an = df[(df.use_in_model == "yes") & (df.category != "retailer")]
    model = build_model(df); rows = []
    for (cat, app), cell in an.groupby(["category", "engine"]):
        if len(cell) < MIN_ANSWERS: continue
        gap, lo, hi = cluster_gap(cell)
        grid = pd.DataFrame([dict(engine=app, language=l, question_type=q, category=cat) for l in ["en", "hinglish"] for q in ["need", "budget", "shortlist"]])
        rows.append({"cell_id": f"{cat}|{app}", "category": CAT[cat], "app": APP[app], "answers": int(len(cell)), "questions": int(cell.base_id.nunique()),
                     "sephora_pct": round(float(cell[FOCAL].mean()) * 100, 1), "nykaa_pct": round(float(cell[RIVAL].mean()) * 100, 1),
                     "gap_pts": round(float(gap), 1), "gap_lo": None if lo is None else round(lo, 1), "gap_hi": None if hi is None else round(hi, 1),
                     "reliable": bool(lo is not None and lo > 0), "model_expected_pct": round(float(model.predict_proba(grid)[:, 1].mean()) * 100, 1)})
    rows.sort(key=lambda r: -r["gap_pts"])
    return {"diagnosis": rows, "log": note(state, "DIAGNOSE", f"{len(rows)} app-and-category cells with at least {MIN_ANSWERS} answers. {sum(r['reliable'] for r in rows)} have a gap whose range stays above zero.")}


# ---------- Stage 3. RECOMMEND ----------
def recommend(state: State) -> dict:
    """Turn the biggest gaps into a ranked fix list. Rules are plain and visible."""
    recs = []
    for i, r in enumerate(state["diagnosis"][:TOP_N], 1):
        absent = r["sephora_pct"] < 5
        kind = "Not named at all" if r["sephora_pct"] == 0 else ("Almost absent" if absent else "Named, but far behind")
        actions = (["Publish an answer-ready buying guide for this category (plain questions and direct answers)",
                    "Check product pages and product feed for the best-selling items here: title, ingredients, price, availability, reviews",
                    f"Find which websites {r['app']} cites for these questions and work out how Sephora appears on them"] if absent else
                   ["Strengthen reviews and comparison content for the top products",
                    f"Compare Sephora's and Nykaa's pages for the same products as {r['app']} sees them"])
        recs.append({"rec_id": f"R{i}", "cell_id": r["cell_id"], "category": r["category"], "app": r["app"], "priority": i, "problem": kind,
                     "evidence": f"Sephora {r['sephora_pct']}% vs Nykaa {r['nykaa_pct']}% over {r['answers']} answers to {r['questions']} questions (gap {r['gap_pts']} points; 95% range {r['gap_lo']} to {r['gap_hi']})",
                     "confidence": "Reliable (range above zero)" if r["reliable"] else "Directional (range includes zero)",
                     "actions": actions, "owner": "Sephora India digital marketing, product-content and e-commerce SEO team",
                     "success_check": f"Re-run the same question set on {r['app']} and check that Sephora's named % in {r['category']} moves above {r['sephora_pct']}%"})
    return {"recs": recs, "log": note(state, "RECOMMEND", f"{len(recs)} recommendations ranked by gap. Reliable ones: {sum(x['confidence'].startswith('Reliable') for x in recs)}.")}


# ---------- Stage 4. DRAFT ----------
def draft(state: State) -> dict:
    """Write versioned content drafts for each recommendation, using the real panel questions of that category. Template-based: a person must edit before use."""
    d = next(p for p in DATA_DIRS if p.exists())
    panel = pd.read_csv(d / "prompt_panel_v1.0.csv"); panel = panel[(panel.in_panel == "yes") & (panel.language == "en") & (panel.names_brand_in_question == "no")]
    drafts = []
    for r in state["recs"]:
        cat_key = next(k for k, v in CAT.items() if v == r["category"])
        qs = panel[panel.category == cat_key].question_text.head(3).tolist()
        qlist = "\n".join(f"  - {q}" for q in qs)
        drafts.append({"variant_id": f"{state['run_id']}-{r['rec_id']}-A", "rec_id": r["rec_id"], "kind": "Buying guide outline", "status": "DRAFT - human edit needed",
                       "text": f"Title: How to choose {r['category'].lower()} in India (for shoppers who ask {r['app']})\nSections: who it suits, what to look for, how to pick by budget, top picks at Sephora India with price and availability.\nAnswer these shopper questions directly, in the first two lines of each section:\n{qlist}"})
        drafts.append({"variant_id": f"{state['run_id']}-{r['rec_id']}-B", "rec_id": r["rec_id"], "kind": "Product page FAQ block", "status": "DRAFT - human edit needed",
                       "text": f"For the top {r['category'].lower()} products on Sephora India, add a short FAQ block: skin or hair type it suits, key ingredients, how it compares with similar products, delivery and return details.\nWrite each answer in one or two plain sentences so an AI app can quote it."})
    return {"drafts": drafts, "log": note(state, "DRAFT", f"{len(drafts)} content drafts written for {len(state['recs'])} recommendations (template-based; a person must edit).")}


# ---------- Stage 5. HUMAN APPROVAL ----------
def approval(state: State) -> dict:
    """The agent stops here. A person approves, changes or rejects. Nothing is published by the agent."""
    answer = interrupt({"question": "Which recommendations do you approve? (ids like R1,R2, 'all', or 'none')",
                        "recommendations": [{k: r[k] for k in ("rec_id", "category", "app", "problem", "evidence", "confidence")} for r in state["recs"]]})
    ids = [r["rec_id"] for r in state["recs"]]
    text = str(answer.get("choice", "none")).strip().lower()
    chosen = ids if text == "all" else [i for i in ids if i.lower() in {t.strip() for t in text.split(",")}]
    return {"approved_ids": chosen, "approval_note": answer.get("note", ""), "log": note(state, "APPROVAL", f"Human approved {chosen or 'nothing'}. Note: {answer.get('note', '') or 'none'}.")}


def after_approval(state: State) -> str:
    return "plan" if state.get("approved_ids") else "report"


# ---------- Stage 6. PLAN (the brand publishes, outside the agent) ----------
def plan(state: State) -> dict:
    """Freeze the baseline for each approved fix, so the re-test has something to compare against."""
    by_cell = {r["cell_id"]: r for r in state["diagnosis"]}; out = []
    for r in state["recs"]:
        if r["rec_id"] in state["approved_ids"]:
            base = by_cell[r["cell_id"]]
            out.append({**{k: r[k] for k in ("rec_id", "category", "app", "actions", "owner", "success_check")},
                        "baseline_sephora_pct": base["sephora_pct"], "baseline_answers": base["answers"], "baseline_data_sha": state["data_sha"][:12],
                        "drafts": [d["variant_id"] for d in state["drafts"] if d["rec_id"] == r["rec_id"]], "status": "Approved. Waiting for the brand to publish."})
    return {"plan": out, "log": note(state, "PLAN", f"Baseline frozen for {len(out)} approved fixes. Publishing is done by the brand, not by the agent.")}


# ---------- Stage 7. RE-TEST ----------
def retest(state: State) -> dict:
    """Did visibility move? Two modes. With --retest-file: new answers vs baseline. Without: a drift check, earlier runs vs later runs in data-v1.0 (not an uplift claim)."""
    df, *_ = load_data(ARGS.data_file); an = df[(df.use_in_model == "yes")]
    if ARGS.retest_file:
        new = pd.read_csv(ARGS.retest_file, dtype=str, keep_default_na=False); new["sephora_named"] = new["sephora_named"].eq("TRUE")
        base, mode = an, "RE-TEST: new answers against the baseline"
    else:
        dated = an[an.run_date_iso != ""].copy(); dated["_d"] = pd.to_datetime(dated.run_date_iso.str[:10]); cut = dated["_d"].median()
        base, new = dated[dated["_d"] <= cut], dated[dated["_d"] > cut]; cut = str(cut.date())
        mode = f"DRIFT CHECK: runs up to {cut} against later runs (no new collection yet; this is not an uplift measure)"
    rows = []
    def cmp(label, b, n):
        kb, kn = int(b[FOCAL].sum()), int(n[FOCAL].sum())
        rows.append({"scope": label, "baseline_n": len(b), "baseline_pct": round(kb / max(len(b), 1) * 100, 1), "new_n": len(n), "new_pct": round(kn / max(len(n), 1) * 100, 1),
                     "p_value": None if two_prop_p(kb, len(b), kn, len(n)) is None else round(two_prop_p(kb, len(b), kn, len(n)), 3)})
    cmp("All answers", base, new)
    for p_ in state.get("plan", []):
        cat_key = next(k for k, v in CAT.items() if v == p_["category"]); app_key = next(k for k, v in APP.items() if v == p_["app"])
        cmp(f"{p_['category']} on {p_['app']} ({p_['rec_id']})", base[(base.category == cat_key) & (base.engine == app_key)], new[(new.category == cat_key) & (new.engine == app_key)])
    return {"retest": {"mode": mode, "rows": rows}, "log": note(state, "RE-TEST", mode + f". {len(rows)} comparisons.")}


# ---------- Stage 8. REPORT ----------
def report(state: State) -> dict:
    """Write the run's files. Every number can be traced to the run id and the data checksum."""
    out = HERE / "agent_runs" / state["run_id"]; out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(state["diagnosis"]).to_csv(out / "diagnosis.csv", index=False)
    (out / "run_log.jsonl").write_text("\n".join(json.dumps(x) for x in state["log"]) + "\n")
    cov = state["model_coverage"]; tot = sum(cov.values())
    L = [f"# Agent run {state['run_id']}", "",
         f"Data: data-v1.0, checksum {state['data_sha'][:12]}... ({'matches D2' if state['data_ok'] else 'DOES NOT MATCH D2'}). Rows: {state['n_rows']}, analysed: {state['n_analysed']}. Seed {SEED}.",
         f"Which model answered is known for {cov.get('stated', 0)} of {tot} rows (stated), name only for {cov.get('label_only', 0)}, not recorded for {cov.get('not_recorded', 0)}. Results are by app, not by exact model version.", "",
         "## 1. Measure", f"Sephora is named in {state['measure']['overall']['sephora']}% of answers (95% range {state['measure']['sephora_ci95'][0]} to {state['measure']['sephora_ci95'][1]}); Nykaa {state['measure']['overall']['nykaa']}%; Tira {state['measure']['overall']['tira']}%.", "",
         "## 2. Diagnose: biggest gaps", "| Category | App | Answers | Sephora % | Nykaa % | Gap (95% range) | Reliable | Model expects Sephora % |", "|---|---|---|---|---|---|---|---|"]
    for r in state["diagnosis"][:10]: L.append(f"| {r['category']} | {r['app']} | {r['answers']} | {r['sephora_pct']} | {r['nykaa_pct']} | {r['gap_pts']} ({r['gap_lo']} to {r['gap_hi']}) | {'yes' if r['reliable'] else 'no'} | {r['model_expected_pct']} |")
    L += ["", "## 3. Recommendations"]
    for r in state["recs"]:
        L += [f"**{r['rec_id']}. {r['category']} on {r['app']}: {r['problem']}** ({r['confidence']})", f"- Evidence: {r['evidence']}"] + [f"- Action: {a}" for a in r["actions"]] + [f"- Owner: {r['owner']}", f"- Check: {r['success_check']}", ""]
    L += ["## 4. Drafts"] + [f"**{d['variant_id']}** ({d['kind']}, {d['status']})\n\n{d['text']}\n" for d in state["drafts"][:4]] + [f"(All {len(state['drafts'])} drafts are in agent_run.json.)", "",
          "## 5. Human approval", f"Approved: {', '.join(state.get('approved_ids') or []) or 'nothing'}. Note: {state.get('approval_note') or 'none'}.", ""]
    if state.get("retest"):
        L += ["## 6. Re-test", state["retest"]["mode"], "", "| Scope | Baseline n | Baseline % | New n | New % | p-value |", "|---|---|---|---|---|---|"]
        L += [f"| {r['scope']} | {r['baseline_n']} | {r['baseline_pct']} | {r['new_n']} | {r['new_pct']} | {r['p_value'] if r['p_value'] is not None else 'n/a (too few)'} |" for r in state["retest"]["rows"]]
    L += ["", "## Limits", "- Answers from one question are not independent, so gap ranges come from resampling whole questions; cells hold only 10 to about 40 answers.",
          "- Drafts are templates. The agent does not publish anything and does not call any paid service.",
          f"- Libraries: " + ", ".join(f"{p} {version(p)}" for p in ["pandas", "numpy", "scikit-learn", "langgraph"])]
    (out / "report.md").write_text("\n".join(L) + "\n")
    (out / "agent_run.json").write_text(json.dumps({k: v for k, v in state.items()}, indent=1, default=str))
    return {"log": note(state, "REPORT", f"Files written to {out.relative_to(HERE)}/")}


# ---------- Stage 9. The graph ----------
def build_graph():
    g = StateGraph(State)
    for name, fn in [("measure", measure), ("diagnose", diagnose), ("recommend", recommend), ("draft", draft), ("approval", approval), ("plan", plan), ("retest", retest), ("report", report)]:
        g.add_node(name, fn)
    g.add_edge(START, "measure"); g.add_edge("measure", "diagnose"); g.add_edge("diagnose", "recommend"); g.add_edge("recommend", "draft"); g.add_edge("draft", "approval")
    g.add_conditional_edges("approval", after_approval, {"plan": "plan", "report": "report"})
    g.add_edge("plan", "retest"); g.add_edge("retest", "report"); g.add_edge("report", END)
    return g.compile(checkpointer=MemorySaver())


def main():
    graph = build_graph(); run_id = "RUN-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    cfg = {"configurable": {"thread_id": run_id}}
    result = graph.invoke({"run_id": run_id, "log": []}, cfg)            # runs until the approval step
    pending = result.get("__interrupt__")
    if pending:
        info = pending[0].value
        print("\n" + "=" * 70 + "\nHUMAN APPROVAL NEEDED\n" + "=" * 70)
        for r in info["recommendations"]: print(f"{r['rec_id']}  {r['category']} on {r['app']}: {r['problem']}\n    {r['evidence']}\n    Confidence: {r['confidence']}")
        if ARGS.auto_approve: reply = {"choice": "all", "note": "auto-approved for demo run"}; print("\n--auto-approve: approving all.")
        else: reply = {"choice": input("\n" + info["question"] + " > "), "note": input("Optional note > ")}
        result = graph.invoke(Command(resume=reply), cfg)
    print("\nDone. Report: agent_runs/" + run_id + "/report.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--auto-approve", action="store_true"); ap.add_argument("--retest-file"); ap.add_argument("--data-file")
    ARGS = ap.parse_args(); main()
