"""Overview: the front door of the study. The question, the five steps with
their key numbers, what was found, and where to go.

Rewritten from the old "How it works" page (2026-12-15): the five moves are
now the five numbered research steps, each card links to its page, and the
per-step method blocks moved to Methods & limitations.
"""

import json
from pathlib import Path

import streamlit as st

from lib import db, framework as F, nav, story as S, ui

VIEWS = Path(__file__).resolve().parent
MUTED, HAIR = ui.MUTED, ui.HAIR

st.html(f"<div style='font-size:.7rem;font-weight:800;letter-spacing:.16em;"
        f"color:{ui.BLUE};margin:0 0 .3rem'>A PROBLEM-DISCOVERY STUDY</div>")
st.title("Why don't Myntra shoppers buy what they wishlist?")
st.html(f"<div style='color:{MUTED};font-size:1.02rem;margin:-.5rem 0 .6rem;"
        f"max-width:76ch;line-height:1.55'>Myntra's goal is to raise the share of "
        f"shoppers who buy a wishlisted item within 30 days, without discounts. This "
        f"study finds the problem to solve: it reads 12,002 public posts, maps them "
        f"onto the wishlist journey, picks the drop-off where people stop, finds who "
        f"stops there and the barriers (pain points) that stop them, then tests the "
        f"reasons with a survey and interviews.</div>")
st.markdown("**Secondary research at scale, not a dashboard.** No Myntra data is "
            "used. Every number traces back to a public post you can open.")


def findings() -> list[tuple[str, str, str, str, str]]:
    """(kicker, value, claim, foot, colour). Empty if the pipeline has not run.

    The four steps of the narrowing, in the order the engine performs them:
    which step breaks, who is not a conversion problem at all, who is left and
    stuck, and what to build for them.
    """
    if not db.corpus_is_populated():
        return []
    out: list[tuple[str, str, str, str, str]] = []

    stage_n = db.query("SELECT stage, sum(n) AS n FROM analysis_stage_outcome "
                       "GROUP BY stage")
    if not stage_n.empty:
        per = {r["stage"]: int(r["n"]) for _, r in stage_n.iterrows()}
        total = sum(per.get(s, 0) for s in S.STAGE_ORDER) or 1
        lead = max(S.STAGE_ORDER, key=lambda s: per.get(s, 0))
        out.append((
            "DROP-OFF WHERE SHOPPERS STOP",
            f"{per.get(lead, 0) / total:.0%}",
            f"of the talk is about <b>one</b> of the four drop-offs: "
            f"<b>{S.stage_ref(lead)}</b>",
            f"{per.get(lead, 0):,} records — tested, not just the loudest",
            S.STAGE_COLOUR["C"]))

    addr = db.query("SELECT bucket, n FROM analysis_addressable")
    if not addr.empty:
        b = {r["bucket"]: int(r["n"]) for _, r in addr.iterrows()}
        corpus, keep = b.get("corpus", 0), b.get("addressable", 0)
        if corpus:
            out.append((
                "NOT THE TARGET",
                f"{corpus - keep}",
                f"of the {corpus:,} never meant to buy — they were collecting, "
                f"not shopping",
                "counted, then removed before anything is ranked",
                "#0072B2"))

    rec = db.query("SELECT segment_name, n, share "
                   "FROM analysis_segment_recommendation WHERE recommended = 1")
    if not rec.empty:
        r = rec.iloc[0]
        out.append((
            "TARGET SEGMENT",
            f"{int(r['n']):,}",
            f"<b>{F.rename_text(str(r['segment_name']))}</b> — they want it, they want it soon, and one "
            f"doubt is in the way",
            f"{float(r['share']):.0%} of the people who still intend to buy",
            "#009E73"))

    opp = db.query("SELECT code, n FROM analysis_opportunity WHERE rank = 1")
    if not opp.empty:
        o = opp.iloc[0]
        out.append((
            "TOP BARRIER",
            f"{int(o['n']):,}",
            f"records name it: <b>{F.name_of(str(o['code']))}</b>, "
            f"“{S.voice(str(o['code']))}”",
            "the biggest, and fixable without a discount",
            "#CC79A7"))

    val = VIEWS.parents[1] / "data" / "validation" / "survey_summary.json"
    if val.exists():
        v = json.loads(val.read_text())
        c = v["survey"]["one_to_clear_up"]
        n = c["counts"]["Whether the real thing matches the photos"]
        out.append((
            "VALIDATED",
            f"{n / c['base']:.0%}",
            "of surveyed shoppers most wanted <b>H1, the digital–real gap</b>, cleared",
            f"survey {v['survey']['responses']} responses · all {v['interviews']['n']} "
            f"interviewees checking the fabric",
            "#D55E00"))
    return out


# ------------------------------------------------------------------ findings
found = findings()
if found:
    st.html(f"<div style='margin:1.6rem 0 .3rem'>"
            f"<div style='font-size:1.3rem;font-weight:750'>Key findings</div>"
            f"<div style='color:{MUTED};font-size:.9rem;max-width:74ch;"
            f"line-height:1.5'>In the order the study narrows to them. Each is read "
            f"live from the table that produced it and argued in full on its step's "
            f"page.</div></div>")
    cards = "".join(
        f"<div style='flex:1;min-width:150px;border-top:4px solid {colour};"
        f"padding:.6rem .8rem .2rem 0'>"
        f"<div style='font-size:.63rem;font-weight:800;letter-spacing:.11em;"
        f"color:{colour}'>{kicker}</div>"
        f"<div style='font-size:2.1rem;font-weight:750;line-height:1.15;"
        f"margin:.15rem 0 .1rem'>{value}</div>"
        f"<div style='font-size:.92rem;line-height:1.45'>{claim}</div>"
        f"<div style='font-size:.76rem;color:{MUTED};line-height:1.4;"
        f"margin-top:.35rem'>{foot}</div></div>"
        for kicker, value, claim, foot, colour in found)
    st.html("<div style='display:flex;flex-wrap:wrap;gap:.4rem 1.1rem;"
            "margin:.5rem 0 1.1rem'>" + cards + "</div>")


# ------------------------------------------------------------- the study
# One card per step: its number, its question, its key number, a link. The
# list of sub-sections comes from lib/nav.py, so this map and the sidebar
# cannot disagree.
KEY = {
    "data_collection.py": "12,002 public posts → 1,018 analysed",
    "journey_mapping.py": "80% of the talk is about C · Did not add to bag",
    "user_segmentation.py": "6 groups; target: Undecided Buyers",
    "pain_points.py": "33 barriers; Material truth ranks first",
    "hypotheses_validation.py": "6 hypotheses; survey + 5 interviews support H1 Digital–real gap",
    "ask.py": "Ask the corpus anything; every claim cited",
}
QUESTION = {info["file"]: info["question"] for info in nav.STEPS.values()}
QUESTION["ask.py"] = ("An AI research analyst: plans what evidence would settle "
                      "your question, pulls it, and shows its reasoning.")

st.html(f"<div style='margin:2rem 0 .2rem'>"
        f"<div style='font-size:1.3rem;font-weight:750'>Explore the study</div>"
        f"<div style='color:{MUTED};font-size:.9rem;max-width:70ch;line-height:1.5'>"
        f"Five steps, in order, then the analyst. The same list is pinned in the "
        f"sidebar; every step page ends with a link to the next one.</div></div>")

ordered = [row for row in nav.PAGES if row[0] in KEY]
for start in range(0, len(ordered), 2):
    for col, (filename, title, icon, url_path, subs) in zip(
            st.columns(2), ordered[start:start + 2]):
        with col:
            with st.container(border=True):
                st.page_link(str(VIEWS / filename), label=f"**{title}**", icon=icon)
                st.html(
                    f"<div style='font-size:.9rem;line-height:1.5;margin:-.2rem 0 .3rem'>"
                    f"{QUESTION[filename]}</div>"
                    f"<div style='font-size:.86rem;font-weight:700'>{KEY[filename]}</div>"
                    + ("<div style='margin-top:.6rem;padding-top:.5rem;border-top:1px "
                       f"solid {HAIR};display:flex;flex-wrap:wrap;gap:.3rem .55rem'>"
                       + "".join(f"<span style='font-size:.76rem;color:{MUTED}'>"
                                 f"{label}</span>" for _slug, label in subs)
                       + "</div>" if subs else ""))

st.html(f"<div style='margin-top:1rem;font-size:.84rem;color:{MUTED}'>How each step "
        f"works, how far its labels can be trusted, and what the data cannot tell you: "
        f"<b>Methods &amp; limitations</b> in the sidebar.</div>")
