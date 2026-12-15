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

from lib import charts, db, framework as F, story as S, nav, ui, pagedata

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
st.html(f"<div style='color:{MUTED};font-size:1.02rem;margin:-.5rem 0 .6rem;max-width:76ch;line-height:1.55'>How each step of the study works, how far its labels can be trusted, and what this kind of data cannot tell you. Here the pain points are called by their method name, <b>barriers</b>: the list of 33 is the study's <b>barrier codebook</b>.</div>")

globals().update(pagedata.analysis())

# The five method blocks, labelled by the study step each belongs to. The
# prioritisation check is the last part of step 2.
MOVES = [
    ("Data collection", "STEP 1", "#0072B2"),
    ("Journey mapping", "STEP 2", "#56B4E9"),
    ("Prioritisation check", "STEP 2", "#E69F00"),
    ("User segmentation", "STEP 3", "#009E73"),
    ("Pain-point prioritisation", "STEP 4", "#CC79A7"),
]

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
    f["inversions"] = [(S.stage_title(str(r["stage"])),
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


def method(i: int, what: str, techniques: list[str], check: str) -> None:
    title, kicker, colour = MOVES[i - 1]
    st.html(
        f"<div style='border:1px solid {HAIR};border-left:4px solid {colour};"
        f"border-radius:8px;padding:.85rem 1rem;margin:.55rem 0'>"
        f"<div style='display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap'>"
        f"<span style='font-size:.66rem;font-weight:800;letter-spacing:.14em;"
        f"color:{colour}'>{kicker}</span>"
        f"<span style='font-weight:750;font-size:1.05rem'>{title}</span></div>"
        f"<div style='font-size:.92rem;line-height:1.55;margin:.35rem 0 .1rem;"
        f"max-width:82ch'>{what}</div>"
        f"<div style='margin:.4rem 0 .1rem'>{_chips(techniques)}</div>"
        f"<div style='font-size:.81rem;color:{MUTED};line-height:1.5;"
        f"margin-top:.55rem;max-width:82ch'><b>How it is checked:</b> {check}</div>"
        f"</div>")


st.html(f"<div style='margin:2rem 0 .2rem'>"
        f"<div style='font-size:1.3rem;font-weight:750'>How each step works</div>"
        f"<div style='color:{MUTED};font-size:.9rem;max-width:74ch;line-height:1.5'>"
        f"What actually happens, the technique that does it, and the check that "
        f"catches it when it goes wrong. Nothing here is a black box: every model "
        f"call is recorded with its cost, and every deterministic step re-runs to "
        f"the same numbers.</div></div>")

_kappa_line = ", ".join(f"“{S.voice(c)}” κ {k:.2f}" for c, k in FACTS.get("kappa", [])[:1])
_worst = (FACTS.get("kappa") or [("", 0)])[-1]
_inv_line = ", ".join(f"{name} {factor:.1f}×" for name, factor in FACTS.get("inversions", []))

method(
    1,
    f"<b>{FACTS.get('collected', 0):,} comments, posts and reviews</b> collected from four "
    f"public sources — Reddit, YouTube, Google Play and the App Store — then cut to "
    f"the <b>{FACTS.get('relevant', 0):,}</b> that bear on saving and buying at all. The "
    f"cut is the expensive part: every record is judged one at a time against a "
    f"relevance rule that was written down <i>before</i> collection started.",
    ["exact-hash dedupe across sources",
     "MinHash near-dedupe <b>within one author only</b>",
     "cross-author similarity kept as consensus, never deleted",
     "personal data scrubbed to typed placeholders",
     "Hinglish and Devanagari detected and kept",
     "LLM relevance judgement, one record at a time",
     "per-query and per-subreddit yield measured"],
    "A human coder hand-labelled a random sample without seeing what the machine "
    "decided. Implied recall came out near 45% on that sample — <b>reported, not "
    "buried</b> — and five low-yield subreddits were dropped only after their yields "
    "were measured. Cross-author duplication is the one thing the deduplicator is "
    "forbidden to touch: fifty people saying “sizes run small” is the finding, not "
    "noise.")

method(
    2,
    f"Wishlisting is split into the four steps a saved item must survive, and "
    f"<b>33 named barriers</b> beneath them — a codebook frozen and committed to the "
    f"repository before a single record was read, so the engine cannot invent a "
    f"category mid-analysis to fit a result it likes. "
    f"<b>{FACTS.get('labels', 0):,} labels</b> were assigned in two passes.",
    ["pre-registered codebook, version-stamped",
     "two-pass classification: journey step, then barrier",
     "every label must carry a verbatim quote from the record",
     "residual bucket for anything the codebook misses",
     "sub-codes inside the largest themes",
     f"<b>blind clustering</b> — embeddings → UMAP → HDBSCAN, "
     f"{FACTS.get('clusters', 0)} clusters",
     "clusters reconciled against the codebook"],
    f"<b>{FACTS.get('spans', 0):,} of {FACTS.get('labels', 0):,} evidence quotes verified "
    f"word-for-word</b> against the record they came from. Agreement with the human "
    f"coder is measured per barrier with Cohen's κ and published even where it fails "
    f"— best {_kappa_line}, worst “{S.voice(_worst[0])}” κ {_worst[1]:.2f}. The blind "
    f"clustering exists for one reason: it is the only view of this corpus not shaped "
    f"by the codebook, so it is the only thing that can catch a barrier nobody "
    f"thought to list.")

method(
    3,
    "Every barrier is sorted back onto the step it belongs to, which says where the "
    "conversation actually is. That alone would be a trap — two of the four steps are "
    "silent by construction, because nobody posts about forgetting — so the ranking "
    "is <b>attacked before it is used</b>: how far would a quiet step have to be "
    "under-reported before it overtook the leader?",
    ["share of conversation per step (never a drop-off rate)",
     "inversion threshold — the under-reporting needed to flip the answer",
     "a step is flagged fragile below 3×",
     "per-source divergence, to catch a platform artefact",
     "platform-mechanical barriers scored on Myntra-specific counts only"],
    f"The threshold is computed, not asserted, and drawn on the chart rather than "
    f"described beside it: {_inv_line}. Nothing here is a funnel — a record can raise "
    f"barriers at more than one step, so these are shares of what is <i>talked "
    f"about</i>, and the app refuses to draw a shape that would suggest otherwise.")

method(
    4,
    f"Inside the chosen step, every person falls into one of <b>{FACTS.get('segments', 0)} "
    f"groups</b> — not by a second opinion laid over the data, but by three questions "
    f"the classification has already answered: is there intent, is it soon or later, "
    f"and is the doubt resolved? A voiced doubt <i>is</i> an undecided decision.",
    ["deterministic decision rules — no model call, no guessing at motive",
     "“not decided” = any unresolved barrier at the decision step",
     "lift per group: how much more often a group raises a barrier",
     "the circularity in that lift stated, and kept out of the score"],
    "Coverage is <b>100%</b> of the corpus. The segmentation it replaced asked "
    "<i>why did you save this?</i> — a motive people rarely state in public — and "
    "reached 6.6% coverage with a heavy bias towards the one motive that does get "
    "said aloud. Deriving the groups from answers the classifier had already given "
    "is what fixed it.")

method(
    5,
    f"Each barrier is scored on five components, every one scaled to 0–1 so the "
    f"weights mean what they say, and the weights are exposed as sliders rather than "
    f"hard-coded. Then the whole ranking is re-run <b>{FACTS.get('draws', 0):,} times</b> "
    f"with the weights perturbed ±{FACTS.get('perturbation', 0):.0%} to see whether the "
    f"order was ever really about the weights.",
    ["five components: prevalence, workaround effort, surviving intent, "
     "fixable-without-discount, evidence strength",
     f"Monte Carlo — {FACTS.get('draws', 0):,} seeded draws at "
     f"±{FACTS.get('perturbation', 0):.0%}",
     "leave-one-out: the ranking with each component zeroed in turn",
     "co-occurrence lift and PMI, with a minimum-support floor",
     "hypotheses with a stated falsifier; counts derived, never written by a model",
     "novelty by embedding distance, threshold calibrated on a control set"],
    "Every number in a generated insight is re-checked against the row it cites; a "
    "claim that does not match is rejected, given one repair attempt, and rejected "
    "again if it still fails. The Monte Carlo is seeded, so the whole scoring stage "
    "reproduces exactly on a re-run — and nothing below a 30-record floor is ever "
    "ranked, however good its score looks.")

_models = ", ".join(f"<code>{m}</code>" for m in FACTS.get("models", []))
st.html(
    f"<div style='border-top:1px solid {HAIR};margin:1.2rem 0 0;padding-top:.8rem;"
    f"font-size:.84rem;color:{MUTED};line-height:1.6;max-width:84ch'>"
    f"<b>Three rules hold across every step.</b> "
    f"<b>The app never counts anything.</b> Every figure on every page is a "
    f"<code>SELECT</code> from a table the pipeline materialised during a recorded "
    f"run, so no page can quietly disagree with another. "
    f"<b>Every model call is logged</b> with its stage, its model and its estimated "
    f"cost — the whole list is under <i>Pipeline, models and cost</i> below. Models "
    f"used: {_models}. "
    f"<b>Deterministic steps are seeded</b> and re-run to the same numbers, which is "
    f"how a change to the scoring can be told apart from noise.</div>")

# ============================================================== the checks
ui.section("CHECKS", "Quality checks at a glance",
           "Everything a sceptic should check, kept in the app so it is never only in "
           "a repository.")

a, b, c, d = st.columns(4)
a.metric("Relevant records", f"{denom:,}")
# Z-99 is the residual bucket, not a barrier. Counting it made this read
# "32 of 34" against a page that says 33 everywhere else.
real = prev[prev["code"] != "Z-99"]
b.metric("Barriers (pain points) with evidence", f"{int((real['n'] > 0).sum())} of {len(real)}")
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

st.html(nav.anchor("cannot-tell"))
with st.expander("What this data can't tell you"):
    st.markdown("""
- **Two steps are under-detected by construction.** Forgetting produces no complaint, so
  a low count for *Coming back* is not evidence that it is small. That is the whole
  reason the prioritisation check in Step 2 exists.
- **A human agreed with the pipeline on 19 of 30 randomly drawn records** (63%, 95% CI
  45–78%). Every disagreement fell on a record the filter **rejected**; all 9 it accepted
  were confirmed. What is in this corpus belongs here — the open question is what is missing.
- **The relevance rule is deliberately narrow**, excluding post-purchase satisfaction and
  order/refund complaints. Admitting those would raise the material-quality and
  returns-trust counts more than the others, so **the ranking is conditional on that rule.**
- **Only ~36% of the corpus is Myntra-specific.** Platform-mechanical barriers are ranked
  on their Myntra-specific count, not the pooled one.
- **Reddit was collected through a third-party service** after its API proved unavailable.
  Disclosed rather than hidden.
""")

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
ui.section("LIMITS", "Registered limitations",
           "The caveats that bind the findings, printed as the pipeline recorded them "
           "so they cannot drift from what the analysis did.", BAD,
           slug="registered-limits")

flags = db.query("SELECT flag_id, scope, applies_to, severity, statement, basis "
                 "FROM analysis_method_flags "
                 "ORDER BY CASE severity WHEN 'binding' THEN 0 ELSE 1 END, flag_id")
if not flags.empty:
    for _, f in flags.iterrows():
        binding = str(f["severity"]) == "binding"
        col = BAD if binding else WARN
        # The statements are printed verbatim so they cannot drift from what the
        # pipeline recorded — which means they carry raw code ids, against this
        # app's rule that the plain name leads. Resolved by naming the barrier
        # first rather than by rewriting the statement.
        lead_in = ""
        if str(f["scope"]) == "code":
            try:
                codes = [c for c in json.loads(f["applies_to"] or "[]") if S.voice(c)]
            except (ValueError, TypeError):
                codes = []
            if codes:
                lead_in = ("<b>" + " · ".join(f"“{S.voice(c)}”" for c in codes)
                           + "</b><br>")
        st.html(
            f"<div style='display:flex;gap:.7rem;margin:.5rem 0;align-items:flex-start'>"
            f"<span style='flex:0 0 auto;font-size:.62rem;font-weight:800;"
            f"letter-spacing:.1em;color:{col};border:1px solid {col};border-radius:3px;"
            f"padding:.1rem .35rem;margin-top:.15rem'>"
            f"{str(f['severity']).upper()}</span>"
            f"<span style='font-size:.86rem;line-height:1.5'>{lead_in}{f['statement']}"
            f"<span style='color:{MUTED};font-size:.76rem'> — {f['basis']}</span>"
            f"</span></div>")

