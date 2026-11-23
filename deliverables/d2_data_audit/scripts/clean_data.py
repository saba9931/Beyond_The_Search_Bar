#!/usr/bin/env python3
"""Team O, Beyond the Search Bar. D2 cleaning script.
Reads the raw team workbook and writes the cleaned dataset data-v1.0.
Nothing is deleted: every raw row stays, and every treatment is a flag or a new column.
Run:  python scripts/clean_data.py --raw data/raw/FINAL_Data_v14.xlsx --out data/processed/data-v1.0
Needs: pandas, numpy, openpyxl.   Same input gives byte-identical output (see data/CHECKSUMS.sha256).
"""
import argparse, hashlib, json, re, sys
from urllib.parse import urlparse
import numpy as np
import pandas as pd

VERSION = "data-v1.0"
PANEL_RE = r"^B\d\d[EH]$"
URL_RE = re.compile(r"https?://[^\s,;<>\"'\)\]]+")
BRANDS = {"sephora": r"\bsephora\b", "nykaa": r"\bnykaa\b", "tira": r"\btira\b", "purplle": r"\bpurplle\b"}

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def model_status(v):
    v = str(v)
    if v in ("NOT RECORDED", "legacy_not_recorded", "nan"):
        return "not_recorded"
    if re.search(r"version not shown|exact version unknown|exact version not visible|auto-switches|auto-selected", v):
        return "label_only"
    return "stated"

def model_label(v):
    v = str(v)
    if model_status(v) == "not_recorded":
        return "not recorded"
    return re.sub(r"\s*\((?:collector-stated|as shown on screen; collector-stated)\)\s*$", "", v).strip()

def plan_group(v):
    v = str(v)
    if v in ("nan", "NOT RECORDED"):
        return "unknown"
    if re.match(r"^(Go|Pro|Plus)\b", v):
        return "paid"
    if v.startswith("Free"):
        return "free"
    return "unknown"

def logged_in(v):
    v = str(v)
    if "not logged in" in v:
        return "no"
    if "logged in" in v or "logged-in" in v:
        return "yes"
    return "unknown"

def parse_date(v):
    v = str(v)
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", v)
    if not m:
        return pd.NA, "none"
    if re.search(r"\d{2}:\d{2}:\d{2}", v):
        return m.group(1), "exact_time"
    if re.search(r"\d{2}:\d{2}", v):
        return m.group(1), "time_or_window"
    if "collector-stated" in v or "evening" in v:
        return m.group(1), "day_collector_stated"
    return m.group(1), "day"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import os
    os.makedirs(a.out, exist_ok=True)
    log = []   # (step, rows_in, rows_out, note)

    raw = pd.read_excel(a.raw, sheet_name="Final_Data", dtype=object)
    qs = pd.read_excel(a.raw, sheet_name="Questions", header=2, dtype=object)
    op = pd.read_excel(a.raw, sheet_name="Off_Panel_Questions", dtype=object)
    n0 = len(raw)
    log.append(("C0 load Final_Data", n0, n0, "raw rows read, no row removed in any step"))
    df = raw.copy()

    # C1 text columns: strip, no other edit to answer text
    for c in df.columns:
        if df[c].map(lambda x: isinstance(x, str)).any():
            df[c] = df[c].map(lambda x: x.strip() if isinstance(x, str) else x)
    df["run_no"] = df["run_no"].astype(int)
    for c in ("sephora_word_in_answer", "nykaa_word_in_answer", "same_text_as_earlier_row"):
        df[c] = df[c].map(lambda x: bool(x))
    log.append(("C1 trim spaces, set types", n0, n0, "answer text only stripped at both ends"))

    txt = df["full_response_text"].fillna("").astype(str)
    # C2 brand word search, re-computed and compared with the team's columns
    chk = {}
    for b, rx in BRANDS.items():
        df[f"{b}_named"] = txt.str.contains(rx, case=False, regex=True)
    chk["sephora_mismatch"] = int((df["sephora_named"] != df["sephora_word_in_answer"]).sum())
    chk["nykaa_mismatch"] = int((df["nykaa_named"] != df["nykaa_word_in_answer"]).sum())
    assert chk["sephora_mismatch"] == 0 and chk["nykaa_mismatch"] == 0, chk
    df = df.drop(columns=["sephora_word_in_answer", "nykaa_word_in_answer"])
    log.append(("C2 brand word search", n0, n0, "recomputed; matches the team columns on all rows; tira and purplle added"))

    # C3 dates
    pd_ = df["run_date"].map(parse_date)
    df["run_date_iso"] = pd_.map(lambda t: t[0])
    df["run_date_precision"] = pd_.map(lambda t: t[1])
    df = df.rename(columns={"run_date": "run_date_raw"})
    log.append(("C3 dates to ISO", n0, n0, "original text kept in run_date_raw"))

    # C4 model, plan, login
    df["model_status"] = df["model_version_used"].map(model_status)
    df["model_label"] = df["model_version_used"].map(model_label)
    df["plan_group"] = df["plan_tier"].map(plan_group)
    df["logged_in"] = df["plan_tier"].map(logged_in)
    log.append(("C4 model, plan, login labels", n0, n0, "original text kept; coded NOT RECORDED values are not guessed"))

    # C5 fresh chat flag
    df["fresh_chat"] = df["collection_method"].map({"single_chat": "yes", "batched_chat": "no", "api": "n/a"})
    assert df["fresh_chat"].notna().all()

    # C6 text and citation features
    df["answer_words"] = txt.str.split().str.len().astype(int)
    df["answer_chars"] = txt.str.len().astype(int)
    cites = df["citation_urls"].fillna("").astype(str)
    urls = cites.map(lambda s: [u.rstrip(".,") for u in URL_RE.findall(s)])
    doms = urls.map(lambda L: sorted({(urlparse(u).netloc.lower().replace("www.", "")) for u in L}))
    df["n_urls"] = urls.map(len)
    df["n_domains"] = doms.map(len)
    df["citations_present"] = (df["n_urls"] > 0)
    df["n_retailers_named"] = df[["sephora_named", "nykaa_named", "tira_named"]].sum(axis=1).astype(int)
    pos = []
    for t in txt:
        m = re.search(BRANDS["sephora"], t, flags=re.I)
        pos.append(round(m.start() / max(len(t), 1), 4) if m else np.nan)
    df["sephora_first_pos"] = pos
    log.append(("C6 text and citation features", n0, n0, "words, chars, urls, domains, retailers named, first position"))

    # C7 duplicates
    norm = txt.str.replace(r"\s+", " ", regex=True).str.strip().str.lower()
    dup_first = norm.duplicated(keep="first")
    chk["same_text_recomputed"] = int(dup_first.sum())
    chk["same_text_team_flag"] = int(df["same_text_as_earlier_row"].sum())
    chk["same_text_flag_mismatch"] = int((dup_first.values != df["same_text_as_earlier_row"].values).sum())
    df["same_text_as_earlier_row"] = dup_first.values
    grp = norm.map(lambda s: None)
    codes = {t: i + 1 for i, t in enumerate(dict.fromkeys(norm[norm.duplicated(keep=False)]))}
    df["same_text_group"] = norm.map(lambda s: codes.get(s, 0))
    key = df.duplicated(["collector", "engine", "prompt_id", "run_no"], keep=False)
    df["dup_run_key"] = key.values
    log.append(("C7 duplicates flagged", n0, n0, "same text and repeated run key are flags, nothing dropped"))

    # C8 panel membership, base id, language
    df["is_panel_question"] = df["prompt_id"].str.match(PANEL_RE)
    df["base_id"] = np.where(df["is_panel_question"], df["prompt_id"].str[:3], df["prompt_id"])
    df["is_hinglish"] = (df["language"] == "hinglish")

    # C9 prompt match confidence (rows that were split out of a batch answer)
    sc = df["source"].fillna("").astype(str).str.extract(r"match\s+([0-9.]+)")[0].astype(float)
    df["prompt_match_score"] = sc
    df["prompt_match_low"] = (sc < 0.6) | df["source"].fillna("").astype(str).str.contains("LOW CONFIDENCE")

    # C10 length outliers per engine (Tukey fences on answer_words)
    lo = {}; hi = {}
    for e, g in df.groupby("engine"):
        q1, q3 = g["answer_words"].quantile(.25), g["answer_words"].quantile(.75)
        lo[e], hi[e] = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    df["words_outlier"] = df.apply(lambda r: "high" if r["answer_words"] > hi[r["engine"]] else ("low" if r["answer_words"] < lo[r["engine"]] else "no"), axis=1)
    # suspect: answer shorter than 15 words and no sentence (title line, not an answer)
    df["answer_suspect"] = (df["answer_words"] < 15)

    # C11 model-use rule
    named = df["question_names_brand"].eq("yes")
    use = df["is_panel_question"] & ~named
    chk["use_in_model_mismatch"] = int((use.map({True: "yes", False: "no"}) != df["use_in_model"]).sum())
    assert chk["use_in_model_mismatch"] == 0, chk
    df["use_in_model"] = use.map({True: "yes", False: "no"})
    df["use_strict"] = (df["use_in_model"].eq("yes") & ~df["same_text_as_earlier_row"] & ~df["answer_suspect"])
    df["exclusion_reason"] = np.select([~df["is_panel_question"], named], ["off_panel_question", "question_names_brand"], default="")
    df = df.drop(columns=["reason_not_in_model"])
    log.append(("C11 model-use rule", n0, n0, "use_in_model = panel question and question does not name a brand; use_strict also drops repeats and non-answers"))

    cols = ["run_id", "collector", "engine", "run_no", "prompt_id", "base_id", "language", "is_hinglish", "question_type", "category",
            "is_panel_question", "question_names_brand", "run_date_raw", "run_date_iso", "run_date_precision",
            "model_version_used", "model_label", "model_status", "plan_tier", "plan_group", "logged_in",
            "response_status", "collection_method", "fresh_chat", "source", "prompt_match_score", "prompt_match_low",
            "full_response_text", "citation_urls", "answer_words", "answer_chars", "words_outlier", "answer_suspect",
            "n_urls", "n_domains", "citations_present", "sephora_named", "nykaa_named", "tira_named", "purplle_named",
            "n_retailers_named", "sephora_first_pos", "same_text_as_earlier_row", "same_text_group", "dup_run_key",
            "use_in_model", "use_strict", "exclusion_reason"]
    out = df[cols].copy()
    assert len(out) == n0 and out["run_id"].is_unique
    for c in out.columns:
        if out[c].dtype == bool:
            out[c] = out[c].map({True: "TRUE", False: "FALSE"})
    out["sephora_first_pos"] = out["sephora_first_pos"].map(lambda v: "" if pd.isna(v) else f"{v:.4f}")
    out["prompt_match_score"] = out["prompt_match_score"].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
    out = out.fillna("")
    p_csv = f"{a.out}/responses_clean_v1.0.csv"
    out.to_csv(p_csv, index=False, encoding="utf-8", lineterminator="\n")

    # panel file
    q = qs[qs["prompt_id"].astype(str).str.match(PANEL_RE)].copy()
    q = q.rename(columns={"question": "question_text", "names_brand_in_question": "names_brand_in_question", "status": "panel_status"})
    q["base_id"] = q["prompt_id"].str[:3]; q["in_panel"] = "yes"
    firstop = df[~df["is_panel_question"]].groupby("prompt_id").first()
    o = op.rename(columns={"off_panel_id": "prompt_id", "question (exactly as in the Word file)": "question_text"})[["prompt_id", "question_text"]].copy()
    o["language"] = o["prompt_id"].map(firstop["language"]); o["category"] = o["prompt_id"].map(firstop["category"])
    o["question_type"] = "off_panel"; o["names_brand_in_question"] = "no"; o["panel_status"] = "not in panel"; o["base_id"] = o["prompt_id"]; o["in_panel"] = "no"
    pc = ["prompt_id", "base_id", "language", "category", "question_type", "question_text", "names_brand_in_question", "in_panel", "panel_status"]
    panel = pd.concat([q[pc], o[pc]], ignore_index=True)
    panel.to_csv(f"{a.out}/prompt_panel_v1.0.csv", index=False, encoding="utf-8", lineterminator="\n")

    # numbers for the report
    R = {"version": VERSION, "rows": int(n0), "checks": chk, "log": log}
    R["rows_by"] = {k: {str(i): int(v) for i, v in df[k].value_counts().items()} for k in ["collector", "engine", "language", "response_status", "collection_method", "model_status", "plan_group", "logged_in", "run_date_precision", "use_in_model", "words_outlier", "category", "question_type"]}
    R["missing"] = {
        "model_version_not_recorded": int((df["model_status"] == "not_recorded").sum()),
        "model_label_only": int((df["model_status"] == "label_only").sum()),
        "model_stated": int((df["model_status"] == "stated").sum()),
        "run_date_none": int((df["run_date_precision"] == "none").sum()),
        "plan_unknown": int((df["plan_group"] == "unknown").sum()),
        "logged_in_unknown": int((df["logged_in"] == "unknown").sum()),
        "citations_empty": int((df["n_urls"] == 0).sum()),
        "answer_empty": int((df["answer_words"] == 0).sum()),
        "plan_tier_empty_cell": int(raw["plan_tier"].isna().sum()),
        "citation_cell_empty": int(raw["citation_urls"].isna().sum()),
    }
    R["citations_empty_by_engine"] = {e: round(float((g["n_urls"] == 0).mean()), 3) for e, g in df.groupby("engine")}
    R["dups"] = {"run_id_dup": int(df["run_id"].duplicated().sum()), "same_text_rows_beyond_first": int(dup_first.sum()),
                 "same_text_rows_involved": int(norm.duplicated(keep=False).sum()), "same_text_groups": len(codes),
                 "same_text_by_collector_engine": {f"{c}|{e}": int(v) for (c, e), v in df[df.same_text_as_earlier_row].groupby(["collector", "engine"]).size().items()},
                 "dup_run_key_rows": int(key.sum()), "dup_run_key_extra": int(df.duplicated(["collector", "engine", "prompt_id", "run_no"]).sum()),
                 "dup_run_key_also_same_text": int((key & df["same_text_as_earlier_row"]).sum())}
    R["outliers"] = {"fences": {e: [round(lo[e], 1), round(hi[e], 1)] for e in lo}, "by_engine": {e: {"high": int(((g["words_outlier"] == "high")).sum()), "low": int(((g["words_outlier"] == "low")).sum())} for e, g in df.groupby("engine")},
                     "max_words": int(df["answer_words"].max()), "min_words": int(df["answer_words"].min()),
                     "median_words_by_engine": {e: float(g["answer_words"].median()) for e, g in df.groupby("engine")},
                     "suspect_rows": df.loc[df["answer_suspect"], "run_id"].tolist()}
    R["match"] = {"rows_with_score": int(sc.notna().sum()), "low": int(df["prompt_match_low"].sum()), "low_ids": df.loc[df["prompt_match_low"], "run_id"].tolist()}
    R["use"] = {"use_in_model": int((df["use_in_model"] == "yes").sum()), "use_strict": int(df["use_strict"].sum()), "off_panel": int((~df["is_panel_question"]).sum()), "names_brand": int(named.sum()),
                "same_text_inside_model_set": int((df["same_text_as_earlier_row"] & (df["use_in_model"] == "yes")).sum())}
    pan = df[df["is_panel_question"]]
    R["panel"] = {"rows": int(len(pan)), "questions_covered": int(pan["prompt_id"].nunique()), "by_language": {k: int(v) for k, v in pan["language"].value_counts().items()},
                  "by_engine": {k: int(v) for k, v in pan["engine"].value_counts().items()}}
    mdl = df[df["use_in_model"] == "yes"]
    R["model_set"] = {"rows": int(len(mdl)), "sephora": int(mdl["sephora_named"].sum()), "nykaa": int(mdl["nykaa_named"].sum()), "tira": int(mdl["tira_named"].sum()), "purplle": int(mdl["purplle_named"].sum()),
                      "by_engine": {k: int(v) for k, v in mdl["engine"].value_counts().items()}, "by_language": {k: int(v) for k, v in mdl["language"].value_counts().items()},
                      "by_collector": {k: int(v) for k, v in mdl["collector"].value_counts().items()}, "by_status": {k: int(v) for k, v in mdl["response_status"].value_counts().items()}}
    R["questions"] = {"panel_status": q["panel_status"].value_counts().to_dict(), "n_panel": int(len(q)), "n_off_panel": int(len(o))}
    R["date_range"] = [str(df["run_date_iso"].dropna().min()), str(df["run_date_iso"].dropna().max())]
    R["pii_scan"] = {"emails": int(txt.str.contains(r"[\w.+-]+@[\w-]+\.[\w.-]+").sum()), "indian_mobile": int(txt.str.contains(r"(?<!\d)[6-9]\d{9}(?!\d)").sum()),
                     "emails_in_other_text_cols": int(df[["plan_tier", "source", "citation_urls"]].astype(str).apply(lambda s: s.str.contains(r"[\w.+-]+@[\w-]+\.[\w.-]+")).sum().sum())}
    R["sha256"] = {"raw": sha256(a.raw), "clean": sha256(p_csv), "panel": sha256(f"{a.out}/prompt_panel_v1.0.csv")}
    with open(f"{a.out}/results.json", "w", encoding="utf-8") as f:
        json.dump(R, f, indent=1, sort_keys=True, default=str)
    print("rows", n0, "->", len(out)); print("clean sha256", R["sha256"]["clean"]); print("checks", chk)

if __name__ == "__main__":
    sys.exit(main())
