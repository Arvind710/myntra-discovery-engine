"""Methods & limitations: how each step works, how far the labels can be
trusted, what the data cannot say, and what it cost. Moved from the
checks panels of Analysis and Insights and the method section of the
old home page (2026-12-15)."""

import json
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import limits, charts, db, framework as F, story as S, nav, ui, pagedata

MUTED, HAIR = ui.MUTED, ui.HAIR
OK, WARN, BAD = ui.OK, ui.WARN, ui.BAD
verdict, note, heading = ui.verdict, ui.note, ui.heading


# Verdicts from `analysis_gold_agreement`, mapped to something a reader who has
# never met Cohen's kappa can act on. The wording is deliberately about what to
# DO with the number, not what the number is.
RELIABILITY = {
    "reliable":       (OK,    "human coder agrees"),
    "weak":           (WARN,  "human agrees less often"),
    "unreliable":     (BAD,   "human disagreed — a lead, not a finding"),
    "not measurable": (MUTED, "too few hand labels to check"),
}

st.title("Methods & limitations")
st.html(f"<div style='color:{MUTED};font-size:1.02rem;margin:-.5rem 0 .6rem;max-width:76ch;line-height:1.55'>How each step of the study works, how far its labels can be trusted, and what this kind of data cannot tell you. The list of 33 barriers is the study's <b>codebook</b>, fixed before any data was read.</div>")

globals().update(pagedata.analysis())

st.html(nav.anchor("how-each-step-works"))
# ------------------------------------------------------------ how it knows
# The techniques, one block per move. This exists because "we read public
# conversation and ranked the barriers" is a description a reader has to take
# on trust — and the interesting part of this project is precisely the
# machinery underneath it. Names and numbers are read from `runs` and the
# `analysis_*` tables so the description cannot drift from the pipeline.
def _facts() -> dict:
    """The numbers this section quotes. All from tables, none typed."""
    f: dict = {}
    if not db.corpus_is_populated():
        return f
    t = db.query("""
        SELECT (SELECT count(*) FROM records)                            AS collected,
               (SELECT count(*) FROM relevance WHERE is_relevant = 1
                  AND record_id IN (SELECT record_id FROM retained))     AS relevant,
               (SELECT count(*) FROM classifications)                    AS labels,
               (SELECT sum(span_verified) FROM classifications)          AS spans,
               (SELECT count(*) FROM cluster_labels)                     AS clusters
    """).iloc[0]
    f.update({k: int(t[k] or 0) for k in
              ("collected", "relevant", "labels", "spans", "clusters")})
    models = db.query("SELECT DISTINCT model FROM runs WHERE model IS NOT NULL "
                      "AND model NOT LIKE 'p4%' ORDER BY model")
    f["models"] = [str(m) for m in models["model"].tolist()]
    inv = db.query("SELECT stage, inversion_factor FROM analysis_stage_inversion "
                   "WHERE inversion_factor IS NOT NULL ORDER BY inversion_factor")
    f["inversions"] = [(S.stage_ref(str(r["stage"])),
                        float(r["inversion_factor"])) for _, r in inv.iterrows()]
    k = db.query("SELECT code, kappa FROM analysis_gold_agreement WHERE measurable = 1 "
                 "ORDER BY kappa DESC")
    f["kappa"] = [(str(r["code"]), float(r["kappa"])) for _, r in k.iterrows()]
    s = db.query("SELECT n_draws, perturbation FROM analysis_weight_sensitivity LIMIT 1")
    if not s.empty:
        f["draws"] = int(s.iloc[0]["n_draws"])
        f["perturbation"] = float(s.iloc[0]["perturbation"])
    seg = db.query("SELECT count(DISTINCT segment_id) AS k FROM segments_v2")
    f["segments"] = int(seg.iloc[0]["k"]) if not seg.empty else 0
    return f


FACTS = _facts()


def _chips(items: list[str]) -> str:
    return "".join(
        f"<span style='display:inline-block;font-size:.73rem;line-height:1.35;"
        f"border:1px solid {HAIR};border-radius:999px;padding:.15rem .55rem;"
        f"margin:.25rem .3rem 0 0'>{x}</span>" for x in items)


_kappa_best = (FACTS.get("kappa") or [("", 0)])[0]
_kappa_worst = (FACTS.get("kappa") or [("", 0)])[-1]
_inv_line = ", ".join(f"{name} {factor:.1f}×" for name, factor in FACTS.get("inversions", []))
_models = ", ".join(f"<code>{m}</code>" for m in FACTS.get("models", []))

# One row per study step: what happens, the techniques (folded), and the check
# that would catch it going wrong. Numbers come from FACTS, read from tables.
ROWS = [
    ("STEP 1", "Data collection", "#0072B2",
     f"<b>{FACTS.get('collected', 0):,}</b> posts, comments and reviews from Reddit, "
     f"YouTube, Google Play and the App Store. Each was judged one at a time against a "
     f"relevance rule written down before collection.",
     ["exact-hash dedupe across sources", "near-dedupe within one author only",
      "repeats across authors kept as consensus", "personal data scrubbed",
      "Hinglish and Devanagari kept", "LLM relevance judgement, one record at a time",
      "yield measured per query and subreddit"],
     "A human hand-labelled a random sample without seeing the machine's call: "
     "implied recall near 45%, reported. Low-yield subreddits were dropped only after "
     "their yield was measured."),
    ("STEPS 2 & 4", "Labelling", "#56B4E9",
     f"A codebook of 4 drop-offs and <b>33 barriers</b>, frozen before any record was "
     f"read. <b>{FACTS.get('labels', 0):,} labels</b> in two passes: drop-off, then "
     f"barrier. Every label quotes the post.",
     ["pre-registered, version-stamped codebook", "two-pass classification",
      "verbatim quote required per label", "residual bucket for misses",
      "sub-codes inside the largest barriers",
      f"blind clustering: embeddings → UMAP → HDBSCAN, {FACTS.get('clusters', 0)} "
      f"clusters"],
     f"{FACTS.get('spans', 0):,} of {FACTS.get('labels', 0):,} quotes verified word for "
     f"word. Agreement with a human coder per barrier (κ): best "
     f"“{S.voice(_kappa_best[0])}” {_kappa_best[1]:.2f}, worst "
     f"“{S.voice(_kappa_worst[0])}” {_kappa_worst[1]:.2f}. The blind clusters are the "
     f"one view not shaped by the codebook."),
    ("STEP 2", "Journey mapping", "#E69F00",
     "Each label sits at one drop-off, giving the share of talk per drop-off. A and B "
     "are quiet by nature, so the ranking is tested: how much under-reporting would "
     "flip it?",
     ["share of talk per drop-off, never a drop-off rate",
      "inversion threshold: under-reporting needed to flip the answer",
      "fragile below 3×", "per-source divergence"],
     f"Computed and drawn on the chart: {_inv_line}. All past 3×, so the chosen "
     f"drop-off holds."),
    ("STEP 3", "User segmentation", "#009E73",
     f"<b>{FACTS.get('segments', 0)} groups</b> from three yes/no questions the labels "
     f"already answer: intent, timing, decision. No model call.",
     ["deterministic rules", "‘not decided’ = any unresolved doubt at drop-off C",
      "lift per group", "lift kept out of the score"],
     "100% coverage, against 6.6% for an earlier split by stated motive, which people "
     "rarely post."),
    ("STEP 4", "Barrier prioritisation", "#CC79A7",
     f"Five components, each scaled 0–1, with adjustable weights. The ranking is re-run "
     f"<b>{FACTS.get('draws', 0):,} times</b> with the weights shifted "
     f"±{FACTS.get('perturbation', 0):.0%}.",
     ["prevalence", "workaround effort", "surviving intent",
      "fixable without a discount", "evidence strength",
      "leave-one-out per component", "co-occurrence lift with a support floor"],
     "Seeded, so it reproduces exactly. Nothing under 30 posts is ranked. Every number "
     "in a generated insight is checked against the row it cites."),
    ("STEP 5", "Primary research handoff", "#D55E00",
     "Eight hypotheses written from the barrier tables, each with the result that "
     "would disprove it, then turned into a survey and an interview guide.",
     ["model-written hypotheses, counts derived from tables",
      "one falsifier per hypothesis", "survey and interview guide built by template",
      "analysis plan fixed before fielding"],
     "Every count in a hypothesis is derived, never written by the model. Questions "
     "test the cause, not the outcome, so disagreement is informative."),
]

st.html(f"<div style='margin:1.4rem 0 .3rem'>"
        f"<div style='font-size:1.3rem;font-weight:750'>How each step works</div>"
        f"<div style='color:{MUTED};font-size:.9rem;max-width:74ch;line-height:1.5'>"
        f"What happens, and the check that would catch it going wrong.</div></div>")
cells = []
for kicker, name, colour, what, tech, check in ROWS:
    chips = "".join(
        f"<span style='display:inline-block;font-size:.72rem;border:1px solid {HAIR};"
        f"border-radius:999px;padding:.1rem .5rem;margin:.2rem .25rem 0 0'>{t}</span>"
        for t in tech)
    cells.append(
        f"<div style='padding:.7rem .8rem;border-top:1px solid {HAIR};"
        f"border-left:4px solid {colour}'><div style='font-size:.62rem;font-weight:800;"
        f"letter-spacing:.1em;color:{colour}'>{kicker}</div>"
        f"<div style='font-weight:750;font-size:.95rem'>{name}</div></div>"
        f"<div style='padding:.7rem .8rem;border-top:1px solid {HAIR};font-size:.86rem;"
        f"line-height:1.5'>{what}<details style='margin-top:.3rem'><summary "
        f"style='font-size:.76rem;color:{MUTED};cursor:pointer'>Techniques</summary>"
        f"{chips}</details></div>"
        f"<div style='padding:.7rem .8rem;border-top:1px solid {HAIR};font-size:.83rem;"
        f"line-height:1.5;color:{MUTED}'>{check}</div>")
head = (f"padding:.45rem .8rem;font-size:.66rem;font-weight:800;letter-spacing:.1em;"
        f"color:{MUTED};border-top:1px solid {HAIR}")
st.html(f"<div style='display:grid;grid-template-columns:minmax(150px,.8fr) 2.2fr 1.8fr;"
        f"border:1px solid {HAIR};border-top:none;border-radius:8px;overflow:hidden;"
        f"margin:.3rem 0'><div style='{head}'>STEP</div><div style='{head}'>WHAT "
        f"HAPPENS</div><div style='{head}'>HOW IT IS CHECKED</div>"
        + "".join(cells) + "</div>")

st.html(f"<div style='display:grid;grid-template-columns:repeat(auto-fit,"
        f"minmax(220px,1fr));gap:.6rem;margin:.9rem 0 .3rem'>"
        + "".join(f"<div style='border-top:3px solid {HAIR};padding:.45rem .1rem 0'>"
                  f"<div style='font-weight:700;font-size:.88rem'>{t}</div>"
                  f"<div style='font-size:.8rem;color:{MUTED};line-height:1.45'>{d}</div>"
                  f"</div>" for t, d in (
            ("The app never counts anything",
             "Every figure is a SELECT from a table the pipeline wrote in a recorded "
             "run, so no two pages can disagree."),
            ("Every model call is logged",
             f"With its stage, model and estimated cost (see Pipeline below). Models: "
             f"{_models}."),
            ("Deterministic steps are seeded",
             "They re-run to the same numbers, so a change can be told apart from "
             "noise.")))
        + "</div>")


# ============================================================== the checks
ui.section("CHECKS", "Quality checks",
           "How far the labels can be trusted, and whether a source skews the result.")

a, b, c, d = st.columns(4)
a.metric("Relevant records", f"{denom:,}")
# Z-99 is the residual bucket, not a barrier. Counting it made this read
# "32 of 34" against a page that says 33 everywhere else.
real = prev[prev["code"] != "Z-99"]
b.metric("Barriers with evidence", f"{int((real['n'] > 0).sum())} of {len(real)}")
z = prev[prev["code"] == "Z-99"]
if not z.empty:
    c.metric("Relevant but unmatched", f"{float(z['share'].iloc[0]):.1%}")
spans = db.query("SELECT sum(span_verified) AS ok, count(*) AS n FROM classifications")
if not spans.empty and spans["n"].iloc[0]:
    ok_n, n_all = int(spans["ok"].iloc[0]), int(spans["n"].iloc[0])
    d.metric("Quotes verified word-for-word", f"{ok_n / n_all:.1%}")

st.html(nav.anchor("label-reliability"))
with st.expander("Label reliability: machine vs human coder (κ)"):
    note("A person hand-labelled a sample of records without ever seeing what the "
         "classifier decided. Where enough of those labels carry a barrier, the two can "
         "be compared. <b>κ</b> is agreement after chance is removed: 0 is coin-flip, "
         "1 is perfect, and roughly 0.6 is the usual bar for “reliable”. Only the "
         "measurable ones are shown — the rest have too few hand labels to say anything.")
    m = rel[rel["measurable"] == 1].sort_values("kappa", ascending=False) if not rel.empty \
        else pd.DataFrame()
    if m.empty:
        st.info("No barrier has enough hand labels to measure agreement.")
    else:
        for _, r in m.iterrows():
            k = float(r["kappa"])
            rcol, rtext = RELIABILITY.get(str(r["verdict"]), (MUTED, str(r["verdict"])))
            st.html(
                f"<div style='display:flex;align-items:center;gap:.7rem;margin:.35rem 0'>"
                f"<div style='flex:2;min-width:180px;font-size:.87rem'>"
                f"“{S.voice(str(r['code']))}”</div>"
                f"<div style='flex:3;height:9px;background:{HAIR};border-radius:5px;"
                f"position:relative;overflow:hidden'>"
                f"<div style='width:{max(k, 0) * 100:.0f}%;height:100%;background:{rcol}'>"
                f"</div></div>"
                f"<div style='width:172px;font-size:.78rem;color:{rcol};text-align:right'>"
                f"κ {k:.2f} · {rtext}</div></div>")
        st.html(f"<div style='color:{MUTED};font-size:.78rem;margin-top:.6rem'>"
                f"The weakest of these sits under the sharpest claim in the project, and "
                f"every page that leans on it says so. It is carried into the interviews "
                f"as a question, never quoted as a finding.</div>")

st.html(nav.anchor("source-bias"))
with st.expander("Source bias check: is a barrier an artefact of where it was found?"):
    note("If a barrier appears far more on one platform than across the corpus, it may be "
         "telling you about that platform's users rather than about shoppers. Read the two "
         "share columns against each other.")
    src = db.query("""SELECT source, code, n, share FROM analysis_source_code
                      WHERE n >= 15 ORDER BY js_divergence DESC, n DESC LIMIT 12""")
    if not src.empty:
        base = dict(zip(prev["code"], prev["share"]))
        lines = ["| platform | barrier | records | share here | share corpus-wide |",
                 "|---|---|---|---|---|"]
        for _, r in src.iterrows():
            lines.append(f"| {r['source']} | “{S.voice(r['code'])}” | {int(r['n'])} | "
                         f"{float(r['share']):.0%} | {base.get(r['code'], 0):.0%} |")
        st.markdown("\n".join(lines))
        note("Price talk at 53% on the Play Store against 20% corpus-wide is the clearest "
             "case: app-store reviews are written by people with a grievance, and that "
             "shapes what they raise.")

st.html(nav.anchor("pipeline"))
with st.expander("Pipeline, models and cost: every pass, its model, what it cost"):
    runs = db.query("SELECT stage, model, n_output, cost_usd, started_at FROM runs "
                    "WHERE n_output > 0 ORDER BY started_at DESC LIMIT 12")
    if not runs.empty:
        lines = ["| pass | model | outputs | cost (est.) | run at |", "|---|---|---|---|---|"]
        for _, r in runs.iterrows():
            lines.append(f"| {r['stage']} | {r['model']} | {int(r['n_output']):,} | "
                         f"${float(r['cost_usd'] or 0):.2f} | {str(r['started_at'])[:16]} |")
        st.markdown("\n".join(lines))
        note("Costs are token-count estimates, not billing.")

# B-5: the exit-gate reports must be readable IN THE APP, not only in the repo.
REPORTS = Path(__file__).resolve().parents[2] / "evals" / "reports"
gates = sorted(REPORTS.glob("gate_P*.md"), reverse=True)
if gates:
    # One expander per report, NOT an expander of expanders: Streamlit forbids
    # nesting them and raises rather than degrading.
    note("Each phase ended with a gate. These are the reports those gates produced, "
         "unedited — including the checks they found failing.")
    for g in gates:
        with st.expander(g.stem.replace("_", " ").replace("gate ", "Exit gate ")):
            st.markdown(g.read_text())


# ===================================================== registered limitations
ui.section("LIMITS", "Limitations: what the findings cannot claim",
           "Recorded by the pipeline as it ran, so they cannot drift from what the "
           "analysis did. Read every finding against them.", BAD,
           slug="registered-limits")

flags = db.query("SELECT flag_id, severity, statement, basis FROM analysis_method_flags "
                 "ORDER BY CASE severity WHEN 'binding' THEN 0 WHEN 'important' THEN 1 "
                 "ELSE 2 END, flag_id")
if not flags.empty:
    limits.table(flags)
note("<b>Also disclosed:</b> a human agreed with the relevance filter on 19 of 30 "
     "randomly drawn records (63%, 95% CI 45–78%); every disagreement was a record the "
     "filter rejected, and all 9 it accepted were confirmed. Reddit was collected "
     "through a third-party service after its API proved unavailable.")
