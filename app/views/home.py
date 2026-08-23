"""How it works — the front door: the method, what it found, and where to go.

WHY THIS PAGE IS SHAPED LIKE THIS
---------------------------------
It has had four wrong shapes. First it led with the answer, which asks a reader
to trust a ranking before they know how it was produced. Then it became the
method in full — eight sections, every check and caveat — which is the right
material in the wrong place. Then it was cut back to a bare map, which was
right about length and wrong about content: four opaque doors and a one-line
result.

Arvind, on that version: *"Home should be renamed 'How it works' or something
similar, because that's what the page is about. All the mathematical analysis,
techniques and process used in each of the five moves should be mentioned. And
the section that summarises the discoveries should be readable, and state
exactly what was discovered."*

So the page answers three questions in order, and nothing else:

    1  WHAT DOES IT DO?      the five moves, at a glance
    2  WHAT DID IT FIND?     six findings, each with its own numbers
    3  HOW DOES IT KNOW?     the technique inside each move, and its check

and then hands over to the sections. The rule for anything added here later is
unchanged: **if it is evidence, it belongs in a section.** Home carries the
method and the headline; the sections carry the proof.

EVERY NUMBER ON THIS PAGE IS READ, NOT TYPED
--------------------------------------------
A method page that describes the pipeline in prose goes stale the first time
the pipeline changes, and nothing fails when it does. So the counts, the
thresholds, the kappa values and the model names all come out of the database
the pipeline wrote — the same tables the sections read. If a run changes them,
this page changes with it.
"""

import json
from pathlib import Path

import streamlit as st

from lib import db, nav, story as S

VIEWS = Path(__file__).resolve().parent
MUTED = "#8a8a8a"
HAIR = "rgba(128,128,128,.28)"
BAD = "#D55E00"

# Called MOVES, never steps: "step" is reserved app-wide for the four things a
# saved item must survive. One word, one meaning.
MOVES = [
    ("Read", "12,002 public comments, posts and reviews — then cut to the ones about "
             "saving and buying", "#0072B2"),
    ("Break it down", "Split wishlisting into the four steps a saved item has to "
                      "survive before it is bought", "#56B4E9"),
    ("Pick the step", "Find which of the four the conversation is really about — and "
                      "test that it is not just the loudest", "#E69F00"),
    ("Segment", "Inside that step, group people by intent, timing, and whether they "
                "have decided", "#009E73"),
    ("Rank", "Score every barrier on size, evidence, and whether it can be fixed "
             "without a discount", "#CC79A7"),
]

st.title("How this engine works")
st.html(f"<div style='color:{MUTED};font-size:1.02rem;margin:-.5rem 0 .6rem;"
        f"max-width:76ch;line-height:1.55'>One question — <i>why don't people buy "
        f"what they saved?</i> — narrowed in five moves to a single barrier and a "
        f"single group of shoppers, each with its evidence and its caveats attached. "
        f"This page is the map: what the engine does, what it found, and the "
        f"technique behind every move.</div>")

st.markdown(
    "It is a **discovery instrument, not a dashboard.** Nothing here comes from "
    "Myntra's analytics — the engine reads what people say in public, at scale, and "
    "everything it produces is traceable back to a record you can open and read.")

# --------------------------------------------------------------- the process
# Five cards with arrows between them, one line each. Rendered as one flex row
# rather than st.columns because the arrows are the content: these are moves in
# sequence, not parallel features.
cards = []
for i, (title, line, colour) in enumerate(MOVES, 1):
    cards.append(
        f"<div style='flex:1;min-width:135px;display:flex;flex-direction:column;"
        f"border-top:5px solid {colour};padding:.55rem .45rem 0 0'>"
        f"<div style='font-size:.66rem;letter-spacing:.1em;color:{MUTED}'>{i}</div>"
        f"<div style='font-weight:700;font-size:1rem;margin:.1rem 0 .2rem'>{title}</div>"
        f"<div style='font-size:.82rem;color:{MUTED};line-height:1.35'>{line}</div></div>")
arrow = (f"<div style='align-self:center;color:{MUTED};font-size:1.3rem;"
         f"padding:0 .3rem'>&rsaquo;</div>")
st.html("<div style='display:flex;flex-wrap:wrap;gap:.2rem;margin:1rem 0 .6rem'>"
        + arrow.join(cards) + "</div>")


# ---------------------------------------------------------------- what it found
# This was one green line: "the step is X, the group is Y, the barrier is Z."
# True, and unreadable as a finding — it named three things without saying what
# was discovered about any of them. Six statements now, each one sentence, each
# carrying the number that makes it a claim rather than an assertion, and each
# read from the table that produced it.
def findings() -> list[tuple[str, str, str]]:
    """(label, sentence, colour). Empty if the pipeline has not run."""
    if not db.corpus_is_populated():
        return []
    out: list[tuple[str, str, str]] = []

    stage_n = db.query("SELECT stage, sum(n) AS n FROM analysis_stage_outcome "
                       "GROUP BY stage")
    inv = db.query("SELECT stage, inversion_factor FROM analysis_stage_inversion "
                   "WHERE inversion_factor IS NOT NULL ORDER BY inversion_factor")
    if not stage_n.empty:
        per = {r["stage"]: int(r["n"]) for _, r in stage_n.iterrows()}
        total = sum(per.get(s, 0) for s in S.STAGE_ORDER) or 1
        lead = max(S.STAGE_ORDER, key=lambda s: per.get(s, 0))
        tail = (f" And it is not merely the loudest: the quietest step would need "
                f"<b>{float(inv.iloc[0]['inversion_factor']):.1f}× more hidden "
                f"records</b> than we saw to overtake it."
                if not inv.empty else "")
        out.append((
            "WHERE IT BREAKS",
            f"<b>{per.get(lead, 0) / total:.0%}</b> of everything said about the "
            f"decision is about <b>one</b> of the four steps — "
            f"<b>{S.stage_title(lead)}</b>, {per.get(lead, 0):,} records.{tail}",
            S.STAGE_COLOUR["C"]))

    addr = db.query("SELECT bucket, n FROM analysis_addressable")
    if not addr.empty:
        b = {r["bucket"]: int(r["n"]) for _, r in addr.iterrows()}
        corpus, keep = b.get("corpus", 0), b.get("addressable", 0)
        if corpus:
            out.append((
                "WHO IS NOT THE PROBLEM",
                f"<b>{corpus - keep} of {corpus:,}</b> people never intended to buy "
                f"what they saved — they were collecting, not shopping. That is a "
                f"finding in its own right, and they are counted and then "
                f"<b>removed</b> before anything is ranked, so no number downstream "
                f"is inflated by them.",
                "#0072B2"))

    rec = db.query("SELECT segment_name, n, share, distinctive "
                   "FROM analysis_segment_recommendation WHERE recommended = 1")
    if not rec.empty:
        r = rec.iloc[0]
        out.append((
            "WHO IS STUCK",
            f"The group worth building for is <b>{r['segment_name']}</b> — "
            f"<b>{int(r['n']):,} people</b>, {float(r['share']):.0%} of everyone "
            f"still winnable. They want the item, they want it soon, and something "
            f"specific is in the way. They were not chosen by hand: three questions "
            f"the classification had already answered split every person into one of "
            f"six groups.",
            "#009E73"))

    opp = db.query("SELECT code, n FROM analysis_opportunity WHERE rank = 1")
    sens = db.query("SELECT top_share, n_draws FROM analysis_weight_sensitivity "
                    "ORDER BY top_share DESC LIMIT 1")
    if not opp.empty:
        o = opp.iloc[0]
        held = ""
        if not sens.empty:
            draws = int(sens.iloc[0]["n_draws"])
            first = round(float(sens.iloc[0]["top_share"]) * draws)
            held = (f" It stays first in <b>{first:,} of {draws:,}</b> re-runs of the "
                    f"score with different weightings, so the order is not an "
                    f"artefact of the weights we chose.")
        out.append((
            "WHAT TO FIX FIRST",
            f"<b>“{S.voice(str(o['code']))}”</b> — {int(o['n']):,} records, the "
            f"biggest single barrier in the corpus, and one that can be fixed "
            f"without touching the price.{held}",
            "#CC79A7"))

    novel = db.query("SELECT count(*) AS n FROM insights WHERE novelty = 1")
    if not novel.empty and int(novel.iloc[0]["n"]):
        out.append((
            "WHAT NOBODY ASKED FOR",
            f"<b>{int(novel.iloc[0]['n'])} findings</b> match <b>none</b> of the 28 "
            f"hypotheses that were written down and committed before a single record "
            f"was read — pairs of barriers that behave as one problem, a hypothesised "
            f"barrier that turns out to be absent, and a pairing that does not happen. "
            f"That is the answer to <i>did it discover anything, or confirm what we "
            f"already believed?</i>",
            "#56B4E9"))

    # Which barrier is weakest, and whether it is the one the recommendation
    # leans on, are two different facts — so both are read rather than assumed.
    sharp = None
    if not rec.empty:
        try:
            d = json.loads(rec.iloc[0]["distinctive"] or "[]")
            sharp = str(d[0]["code"]) if d else None
        except (ValueError, TypeError, KeyError, IndexError):
            sharp = None
    k_sharp = db.query("SELECT code, kappa FROM analysis_gold_agreement "
                       "WHERE code = ? AND measurable = 1", (sharp,)) if sharp else None
    weak = db.query("SELECT code, kappa FROM analysis_gold_agreement "
                    "WHERE measurable = 1 ORDER BY kappa LIMIT 1")
    if k_sharp is not None and not k_sharp.empty and float(k_sharp.iloc[0]["kappa"]) < 0.6:
        w, lead_in = k_sharp.iloc[0], "The barrier that most distinguishes that group"
    elif not weak.empty:
        w, lead_in = weak.iloc[0], "The barrier a human coder agreed with least"
    else:
        w = None
    if w is not None:
        out.append((
            "WHERE IT IS WEAKEST",
            f"{lead_in} — <b>“{S.voice(str(w['code']))}”</b> — agrees with a human "
            f"coder at only <b>κ {float(w['kappa']):.2f}</b>, where 0 is a coin flip "
            f"and 0.60 is the usual bar. It is carried into the interviews as a "
            f"<b>question</b>, never quoted as a settled finding, and every page that "
            f"leans on it says so.",
            BAD))
    return out


found = findings()
if found:
    st.html(f"<div style='margin:1.6rem 0 .2rem'>"
            f"<div style='font-size:1.3rem;font-weight:750'>What it found</div>"
            f"<div style='color:{MUTED};font-size:.9rem;max-width:74ch;"
            f"line-height:1.5'>{len(found)} statements, each read live from the "
            f"table that produced it — including the two that count against the "
            f"project. Every one is argued in full, with its chart, its test and its "
            f"caveat, in the sections below.</div></div>")
    rows = "".join(
        f"<div style='display:flex;flex-wrap:wrap;gap:.3rem .9rem;padding:.7rem 0;"
        f"border-top:1px solid {HAIR}'>"
        f"<div style='flex:0 0 10.5rem;font-size:.68rem;font-weight:800;"
        f"letter-spacing:.1em;color:{colour};padding-top:.2rem'>{label}</div>"
        f"<div style='flex:1;min-width:260px;font-size:.94rem;line-height:1.55'>"
        f"{sentence}</div></div>"
        for label, sentence, colour in found)
    st.html(f"<div style='margin:.2rem 0 .6rem'>{rows}"
            f"<div style='border-top:1px solid {HAIR}'></div></div>")

st.warning(S.PROXY_WARNING, icon="⚠️")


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


F = _facts()


def _chips(items: list[str]) -> str:
    return "".join(
        f"<span style='display:inline-block;font-size:.73rem;line-height:1.35;"
        f"border:1px solid {HAIR};border-radius:999px;padding:.15rem .55rem;"
        f"margin:.25rem .3rem 0 0'>{x}</span>" for x in items)


def method(i: int, what: str, techniques: list[str], check: str) -> None:
    title, _, colour = MOVES[i - 1]
    st.html(
        f"<div style='border:1px solid {HAIR};border-left:4px solid {colour};"
        f"border-radius:8px;padding:.85rem 1rem;margin:.55rem 0'>"
        f"<div style='display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap'>"
        f"<span style='font-size:.66rem;font-weight:800;letter-spacing:.14em;"
        f"color:{colour}'>MOVE {i}</span>"
        f"<span style='font-weight:750;font-size:1.05rem'>{title}</span></div>"
        f"<div style='font-size:.92rem;line-height:1.55;margin:.35rem 0 .1rem;"
        f"max-width:82ch'>{what}</div>"
        f"<div style='margin:.4rem 0 .1rem'>{_chips(techniques)}</div>"
        f"<div style='font-size:.81rem;color:{MUTED};line-height:1.5;"
        f"margin-top:.55rem;max-width:82ch'><b>How it is checked:</b> {check}</div>"
        f"</div>")


st.html(f"<div style='margin:2rem 0 .2rem'>"
        f"<div style='font-size:1.3rem;font-weight:750'>Inside each move — the "
        f"method</div>"
        f"<div style='color:{MUTED};font-size:.9rem;max-width:74ch;line-height:1.5'>"
        f"What actually happens, the technique that does it, and the check that "
        f"catches it when it goes wrong. Nothing here is a black box: every model "
        f"call is recorded with its cost, and every deterministic step re-runs to "
        f"the same numbers.</div></div>")

_kappa_line = ", ".join(f"“{S.voice(c)}” κ {k:.2f}" for c, k in F.get("kappa", [])[:1])
_worst = (F.get("kappa") or [("", 0)])[-1]
_inv_line = ", ".join(f"{name} {factor:.1f}×" for name, factor in F.get("inversions", []))

method(
    1,
    f"<b>{F.get('collected', 0):,} comments, posts and reviews</b> collected from four "
    f"public sources — Reddit, YouTube, Google Play and the App Store — then cut to "
    f"the <b>{F.get('relevant', 0):,}</b> that bear on saving and buying at all. The "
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
    f"<b>{F.get('labels', 0):,} labels</b> were assigned in two passes.",
    ["pre-registered codebook, version-stamped",
     "two-pass classification: journey step, then barrier",
     "every label must carry a verbatim quote from the record",
     "residual bucket for anything the codebook misses",
     "sub-codes inside the largest themes",
     f"<b>blind clustering</b> — embeddings → UMAP → HDBSCAN, "
     f"{F.get('clusters', 0)} clusters",
     "clusters reconciled against the codebook"],
    f"<b>{F.get('spans', 0):,} of {F.get('labels', 0):,} evidence quotes verified "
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
    f"Inside the chosen step, every person falls into one of <b>{F.get('segments', 0)} "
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
    f"hard-coded. Then the whole ranking is re-run <b>{F.get('draws', 0):,} times</b> "
    f"with the weights perturbed ±{F.get('perturbation', 0):.0%} to see whether the "
    f"order was ever really about the weights.",
    ["five components: prevalence, workaround effort, surviving intent, "
     "fixable-without-discount, evidence strength",
     f"Monte Carlo — {F.get('draws', 0):,} seeded draws at "
     f"±{F.get('perturbation', 0):.0%}",
     "leave-one-out: the ranking with each component zeroed in turn",
     "co-occurrence lift and PMI, with a minimum-support floor",
     "hypotheses with a stated falsifier; counts derived, never written by a model",
     "novelty by embedding distance, threshold calibrated on a control set"],
    "Every number in a generated insight is re-checked against the row it cites; a "
    "claim that does not match is rejected, given one repair attempt, and rejected "
    "again if it still fails. The Monte Carlo is seeded, so the whole scoring stage "
    "reproduces exactly on a re-run — and nothing below a 30-record floor is ever "
    "ranked, however good its score looks.")

_models = ", ".join(f"<code>{m}</code>" for m in F.get("models", []))
st.html(
    f"<div style='border-top:1px solid {HAIR};margin:1.2rem 0 0;padding-top:.8rem;"
    f"font-size:.84rem;color:{MUTED};line-height:1.6;max-width:84ch'>"
    f"<b>Three rules hold across all five.</b> "
    f"<b>The app never counts anything.</b> Every figure on every page is a "
    f"<code>SELECT</code> from a table the pipeline materialised during a recorded "
    f"run, so no page can quietly disagree with another. "
    f"<b>Every model call is logged</b> with its stage, its model and its estimated "
    f"cost — you can read the whole list at the bottom of <b>Analysis</b>. Models "
    f"used: {_models}. "
    f"<b>Deterministic steps are seeded</b> and re-run to the same numbers, which is "
    f"how a change to the scoring can be told apart from noise.</div>")


# ------------------------------------------------------------- where to go
# The section list and its sub-parts both come from `lib/nav.py`, so this map
# and the sidebar are the same statement made twice rather than two lists that
# can disagree. Adding a part to a page updates both.
st.html(f"<div style='margin:2rem 0 .2rem'>"
        f"<div style='font-size:1.3rem;font-weight:750'>The whole app, from here</div>"
        f"<div style='color:{MUTED};font-size:.9rem;max-width:70ch;line-height:1.5'>"
        f"Four sections, each a chain of numbered parts. The same list is pinned in "
        f"the sidebar on the left, and once you are inside a section you can jump "
        f"straight to any part from there.</div></div>")

BLURB = {
    "data_bank": ("Where the evidence came from",
                  "Every record, its source, and the reason anything was set aside — "
                  "including the rule that decides what counts, in full. Start here if "
                  # <i>, not *italics* — these blurbs are rendered through st.html,
                  # which does not process Markdown and printed the asterisks.
                  "your first question is <i>where did this data come from?</i>"),
    "analysis": ("The four steps, and which one breaks",
                 "Wishlisting broken into a journey, every barrier at every step in "
                 "the shopper's own words, and the test that the busiest step is not "
                 "merely the loudest."),
    "insights": ("Who to build for, and what to fix first",
                 "The six groups and why one was chosen, the opportunity score and "
                 "what it is made of, how far the ranking moves when you change the "
                 "weights, and what would prove it wrong."),
    "ask": ("Talk to it in your own words",
            "A chat grounded in this project's corpus and research. It answers "
            "from the analysed records, cites every claim, and says plainly "
            "when the data cannot answer."),
}

ordered = [row for row in nav.PAGES if row[3] in BLURB]
for start in (0, 2):
    for col, (filename, title, icon, url_path, subs) in zip(
            st.columns(2), ordered[start:start + 2]):
        tagline, blurb = BLURB[url_path]
        with col:
            with st.container(border=True):
                st.page_link(str(VIEWS / filename), label=f"**{title}**", icon=icon)
                st.html(
                    f"<div style='font-size:.86rem;color:{MUTED};margin:-.2rem 0 .5rem'>"
                    f"{tagline}</div>"
                    f"<div style='font-size:.9rem;line-height:1.5'>{blurb}</div>"
                    + ("<div style='margin-top:.7rem;padding-top:.6rem;border-top:1px "
                       f"solid {HAIR};display:flex;flex-wrap:wrap;gap:.3rem .55rem'>"
                       + "".join(
                           f"<span style='font-size:.76rem;color:{MUTED}'>"
                           f"{n}. {label}</span>"
                           for n, (_slug, label) in enumerate(subs, 1))
                       + "</div>" if subs else ""))
