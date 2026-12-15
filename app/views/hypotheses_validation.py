"""Step 5 · Hypotheses & validation.

The argument of this page, in order: the problem statement (one drop-off, one
segment); six hypotheses for why Undecided Buyers do not add a saved item to the
bag, each formed from the secondary research (the barrier evidence in steps 2-4);
how they were tested with the target segment (survey and interviews); and what
the test found, hypothesis by hypothesis.

H1-H6 and the problem statement are the submitted deck's. The survey counts are
aggregates in data/validation/survey_summary.json; no individual response is
stored. The engine's own eight causal hypotheses, with their falsifiers, are
kept below the six as the detailed version.
"""

import json
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from lib import db, framework as F, story as S, nav, ui, pagedata

MUTED, HAIR = ui.MUTED, ui.HAIR
OK, WARN, BAD, BLUE = ui.OK, ui.WARN, ui.BAD, ui.BLUE
verdict, note, heading = ui.verdict, ui.note, ui.heading
C_COL = S.STAGE_COLOUR["C"]

section = ui.sectioner(5, colour=BAD)
globals().update(pagedata.insights())

VAL = json.loads((Path(__file__).resolve().parents[2] / "data" / "validation"
                  / "survey_summary.json").read_text())
sv, iv = VAL["survey"], VAL["interviews"]
clear, lot = sv["one_to_clear_up"], sv["held_back_a_lot"]
part, cf, stuck = (sv["photo_gap_which_part"],
                   sv["would_have_ordered_same_day_if_cleared"], sv["stuck_step"])

# The deck's six hypotheses. Each names the survey option that tested it and the
# barriers in the secondary research that suggested it.
HYP = [
    ("H1", "Digital–real gap",
     "they cannot tell whether the real item matches the photos: how the fabric "
     "feels, how well it is made.",
     ["C2", "C4", "C14"], "Whether the real thing matches the photos"),
    ("H2", "Personal fit",
     "they cannot tell whether it will fit them or suit them.",
     ["C1", "C3"], "Whether it would work for me (size, fit)"),
    ("H3", "Open comparison",
     "they are still weighing it against other options and cannot pick one.",
     ["C5"], "Whether it was the best choice"),
    ("H4", "Value for money",
     "they are not sure it is worth the price.",
     ["C6"], "Whether it was worth the money"),
    ("H5", "No reason for today",
     "nothing makes today a better day to buy than tomorrow.",
     ["C13"], "Whether I was ready to order it that day"),
    ("H6", "Lost context",
     "the reason they saved it has faded, and they are no longer sure they want it.",
     ["C12"], "Whether I still wanted it"),
]

prev = db.query("SELECT code, n, share FROM analysis_code_prevalence").set_index("code")
rank = opp.set_index("code")["rank"] if not opp.empty else {}


def _ev(code: str) -> str:
    n = int(prev.loc[code, "n"]) if code in prev.index else 0
    r = rank.get(code) if hasattr(rank, "get") else None
    rk = f", ranked {int(r)}" if r is not None and r == r else ""
    return f"{F.name_of(code)} <span style='color:{MUTED}'>({n} posts{rk})</span>"


def _pct(n: int, base: int) -> str:
    return f"{n}/{base} ({n / base:.0%})"


h1_n = clear["counts"][HYP[0][4]]
ranked_clear = sorted(clear["counts"].values(), reverse=True)
next_n = ranked_clear[1]
fabric_n = (part["counts"]["Couldn't tell what the fabric would feel like"]
            + part["counts"]["Couldn't judge how well made it was"])

ui.step_header(
    5, "Hypotheses & validation: why don't Undecided Buyers add to bag?",
    f"Six hypotheses from the secondary research, tested with a survey "
    f"({sv['responses']} responses) and {iv['n']} interviews. <b>H1 Digital–real gap "
    f"holds</b>: {h1_n / clear['base']:.0%} most wanted it cleared, against "
    f"{next_n / clear['base']:.0%} for any other.")


# ================================================================ 5.1 problem
section(1, "Problem statement: one drop-off, one segment",
        "Steps 2 and 3 narrowed the problem to a single drop-off and a single group. "
        "This step asks why that group stops there.", C_COL, slug="problem")

PROBLEM = [
    ("DROP-OFF", S.stage_ref("C"), "Opens a saved item and leaves without adding it "
                                   "to the bag (step 2)."),
    ("SEGMENT", "Undecided Buyers", "High-intent, could buy today, held by an "
                                    "unresolved doubt (step 3)."),
    ("OUTCOME TO MOVE", "Add to Bag / Buy Now rate", "% of users who add a saved item "
                                                     "to the bag once they open it."),
]
st.html("<div style='display:grid;grid-template-columns:repeat(auto-fit,"
        "minmax(220px,1fr));gap:.6rem;margin:.4rem 0 .7rem'>"
        + "".join(f"<div style='border-top:3px solid {C_COL};padding:.45rem .1rem 0'>"
                  f"<div style='font-size:.62rem;font-weight:800;letter-spacing:.1em;"
                  f"color:{MUTED}'>{k}</div><div style='font-weight:700;"
                  f"font-size:.95rem;margin:.1rem 0'>{t}</div><div style='font-size:"
                  f".8rem;color:{MUTED};line-height:1.4'>{d}</div></div>"
                  for k, t, d in PROBLEM) + "</div>")
verdict("<b>How might we</b> help Undecided Buyers reach a decision on a saved item, so "
        "that adding it to the bag becomes the obvious next step?", C_COL)


# ============================================================= 5.2 hypotheses
section(2, "Hypotheses: six reasons the decision stays open",
        "Each hypothesis comes from the secondary research: the barriers Undecided "
        "Buyers raise at the decision drop-off. Each one names the survey question "
        "that tests it.", BAD, slug="hypotheses")

cards = []
for hid, name, because, codes, option in HYP:
    ev = "<br>".join(_ev(c) for c in codes)
    cards.append(
        f"<div style='border:1px solid {HAIR};border-radius:8px;padding:.75rem .85rem;"
        f"display:flex;flex-direction:column;gap:.4rem'>"
        f"<div><span style='font-size:.7rem;font-weight:800;letter-spacing:.1em;"
        f"color:{BAD}'>{hid}</span> <b style='font-size:1rem'>{name}</b></div>"
        f"<div style='font-size:.85rem;line-height:1.45'>Undecided Buyers don't add to "
        f"bag because {because}</div>"
        f"<div style='font-size:.62rem;font-weight:800;letter-spacing:.1em;"
        f"color:{MUTED};margin-top:.2rem'>EVIDENCE IN THE SECONDARY RESEARCH</div>"
        f"<div style='font-size:.8rem;line-height:1.5'>{ev}</div>"
        f"<div style='font-size:.62rem;font-weight:800;letter-spacing:.1em;"
        f"color:{MUTED};margin-top:.2rem'>TESTED BY THE SURVEY OPTION</div>"
        f"<div style='font-size:.8rem;color:{MUTED}'>“{option}”</div></div>")
st.html("<div style='display:grid;grid-template-columns:repeat(auto-fit,"
        "minmax(260px,1fr));gap:.6rem;margin:.4rem 0 .6rem'>" + "".join(cards)
        + "</div>")
note("Posts are counts across all 1,018 analysed records; ‘ranked’ is the barrier's "
     "place in the priority score on step 4. Barriers without a rank have too few "
     "posts (under 30) to rank.")

with st.expander(f"The engine's detailed version: {hyp_n} causal hypotheses, each "
                 f"with the result that would disprove it"):
    note("Generated from the same barrier data. Each is a cause, a mechanism and a "
         "<b>falsifier</b>: the finding that would prove it wrong. Counts and quotes "
         "come from the data; only the wording is the model's.")
    hyp = db.query("SELECT * FROM hypotheses")
    if hyp.empty:
        st.info("Hypotheses not generated yet.")
    else:
        order = {"high": 0, "medium": 1, "low": 2}
        hyp = hyp.assign(_o=hyp["confidence"].map(order).fillna(3)).sort_values(
            ["_o", "supporting_n"], ascending=[True, False]).reset_index(drop=True)

        # One quote per hypothesis, fetched in a single query rather than one per
        # card. A verified verbatim on the card is worth more than a verified
        # verbatim behind a click nobody makes.
        first_ids = {}
        for _, h in hyp.iterrows():
            vids = json.loads(h["verbatim_ids"] or "[]")
            if vids:
                first_ids[str(h["hypothesis_id"])] = vids[:3]
        flat = sorted({v for vs in first_ids.values() for v in vs})
        spans = {}
        if flat:
            ph = ",".join("?" * len(flat))
            q = db.query(
                f"""SELECT cl.record_id, cl.evidence_span FROM classifications cl
                    JOIN records rec ON rec.record_id = cl.record_id
                    WHERE cl.record_id IN ({ph}) AND cl.span_verified = 1
                      AND rec.text_available = 1""", tuple(flat))
            for _, v in q.iterrows():
                spans.setdefault(str(v["record_id"]), str(v["evidence_span"]).strip())

        BADGE = {"high": (OK, "well evidenced"), "medium": (WARN, "moderately evidenced"),
                 "low": (BAD, "thin — treat as a lead")}
        rows = list(hyp.iterrows())
        for start in range(0, len(rows), 2):
            for col, (_, h) in zip(st.columns(2), rows[start:start + 2]):
                codes = json.loads(h["codes"])
                head, _, mech = str(h["statement"]).partition("\n\nMechanism: ")
                bcol, btext = BADGE.get(str(h["confidence"]), (MUTED, str(h["confidence"])))
                quote = ""
                for vid in first_ids.get(str(h["hypothesis_id"]), []):
                    if vid in spans:
                        quote = spans[vid]
                        break
                qhtml = (f"<div style='border-left:2px solid {HAIR};padding-left:.6rem;"
                         f"margin-top:.55rem;font-size:.8rem;color:{MUTED};font-style:italic;"
                         f"line-height:1.4'>“{quote[:190]}”</div>" if quote else "")
                col.html(
                    f"<div style='border:1px solid {HAIR};border-radius:7px;"
                    f"padding:.8rem .9rem;height:100%;min-height:300px'>"
                    f"<div style='display:flex;justify-content:space-between;"
                    f"align-items:baseline;gap:.5rem'>"
                    f"<span style='font-size:.7rem;font-weight:700;letter-spacing:.1em;"
                    f"color:{bcol}'>● {btext.upper()}</span>"
                    f"<span style='font-size:.72rem;color:{MUTED}'>"
                    f"{int(h['supporting_n'])} records · {int(h['source_diversity'] or 0)} "
                    f"sources</span></div>"
                    f"<div style='font-weight:650;font-size:.95rem;line-height:1.4;"
                    f"margin:.4rem 0 .3rem'>{head}</div>"
                    + (f"<div style='font-size:.81rem;color:{MUTED};line-height:1.45'>"
                       f"{mech}</div>" if mech else "")
                    + f"<div style='margin-top:.6rem;font-size:.82rem;line-height:1.45'>"
                    f"<span style='color:{BAD};font-weight:700'>Killed by:</span> "
                    f"{h['falsifier']}</div>"
                    + qhtml + "</div>")


# ========================================================= 5.3 how it was tested
section(3, "Validation method: survey and interviews with the target segment",
        "The secondary research says what people raise in public. The primary "
        "research asks shoppers directly which doubt stopped them.",
        BLUE, slug="research-plan")

METHOD = [
    ("SURVEY", f"{sv['responses']} responses",
     f"Screened on wishlist use ({sv['saves_to_wishlist']['Yes, regularly'] + sv['saves_to_wishlist']['Yes, occasionally']} "
     f"save items). Asked where they get stuck, how much each of the six doubts held "
     f"them back, and which one they would most want cleared. Clothing only."),
    ("INTERVIEWS", f"{iv['n']} interviews",
     "Semi-structured, with shoppers who had left a saved item undecided. Focused on "
     "H1: what they would check if they could touch the item, and what they tried "
     "instead."),
    ("WHAT IS STORED", "Totals only",
     "Counts per answer, transcribed from the response sheet and interview notes. No "
     "names, ages or individual answers are kept in this app."),
]
st.html("<div style='display:grid;grid-template-columns:repeat(auto-fit,"
        "minmax(230px,1fr));gap:.6rem;margin:.4rem 0 .8rem'>"
        + "".join(f"<div style='border:1px solid {HAIR};border-radius:8px;"
                  f"padding:.7rem .85rem'><div style='font-size:.62rem;font-weight:800;"
                  f"letter-spacing:.1em;color:{MUTED}'>{k}</div><div style='font-weight:"
                  f"750;font-size:1.05rem;margin:.1rem 0 .25rem'>{t}</div><div style='"
                  f"font-size:.8rem;color:{MUTED};line-height:1.45'>{d}</div></div>"
                  for k, t, d in METHOD) + "</div>")

heading("Research instruments")
ART = Path(__file__).resolve().parents[2] / "data" / "artifacts"
FILES = [("interview_guide.md", "Interview guide",
          "5–6 interviews, 40 minutes. Every question names the hypothesis it is "
          "trying to kill."),
         ("survey_instrument.md", "Survey instrument",
          "Screener plus 12 items. The only instrument here that can measure a "
          "silent barrier."),
         ("problem_framing_canvas.md", "Problem-framing canvas",
          "Who, what is in the way, how confident, and what would change our mind.")]
acols = st.columns(3)
for col, (fname, title, blurb) in zip(acols, FILES):
    path = ART / fname
    if not path.exists():
        continue
    with col:
        st.html(f"<div style='font-weight:700;font-size:.98rem'>{title}</div>"
                f"<div style='font-size:.82rem;color:{MUTED};line-height:1.45;"
                f"margin:.2rem 0 .5rem;min-height:3.4em'>{blurb}</div>")
        st.download_button(f"Download {fname}", path.read_text(), file_name=fname,
                           mime="text/markdown", key=f"dl_{fname}", width="stretch")
for fname, title, _ in FILES:
    path = ART / fname
    if path.exists():
        with st.expander(f"Read {title.lower()} here"):
            st.markdown(path.read_text())


# ================================================================= 5.4 results
section(4, f"Results: H1 Digital–real gap is the main blocker",
        f"{clear['base']} respondents rated all six doubts and picked the one they "
        f"would most want cleared.", OK, slug="validation")

order = sorted(HYP, key=lambda h: clear["counts"][h[4]])
fig = go.Figure()
fig.add_trace(go.Bar(
    y=[f"{h[0]} · {h[1]}" for h in order],
    x=[lot["counts"][h[4]] / lot["base"] for h in order], orientation="h",
    name="Held them back “a lot”", marker_color="#BBBBBB",
    text=[f" {lot['counts'][h[4]]}/{lot['base']}" for h in order],
    textposition="outside", cliponaxis=False))
fig.add_trace(go.Bar(
    y=[f"{h[0]} · {h[1]}" for h in order],
    x=[clear["counts"][h[4]] / clear["base"] for h in order], orientation="h",
    name="The one doubt they would most want cleared",
    marker_color=[OK if h[0] == "H1" else BLUE for h in order],
    text=[f" {clear['counts'][h[4]]}/{clear['base']}" for h in order],
    textposition="outside", cliponaxis=False))
fig.update_layout(
    barmode="group", height=380, margin=dict(l=10, r=10, t=10, b=10),
    plot_bgcolor="rgba(0,0,0,0)", bargap=.3,
    legend=dict(orientation="h", y=-0.08, x=0),
    xaxis=dict(visible=False, range=[0, 0.72]), yaxis=dict(showgrid=False))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

fit_lot = lot["counts"][HYP[1][4]]
VERDICT = {
    "H1": ("SUPPORTED", OK,
           f"The top answer: {_pct(h1_n, clear['base'])} most wanted it cleared. "
           f"{_pct(fabric_n, part['base'])} of them meant fabric feel or build quality."),
    "H2": ("SUPPORTED, SECOND", WARN,
           f"Held people back “a lot” most often: {_pct(fit_lot, lot['base'])}. But "
           f"few pick it as the one to clear: size charts and fit tools already exist."),
}
rows = []
for hid, name, _, _, option in HYP:
    tag, col, why = VERDICT.get(hid, (
        "NOT THE MAIN BLOCKER", MUTED,
        f"{_pct(clear['counts'][option], clear['base'])} would most want it cleared; "
        f"held {lot['counts'][option]} back “a lot”."))
    rows.append(
        f"<div style='padding:.55rem .75rem;border-top:1px solid {HAIR};"
        f"border-left:4px solid {col}'><b>{hid}</b> {name}</div>"
        f"<div style='padding:.55rem .75rem;border-top:1px solid {HAIR};"
        f"font-size:.66rem;font-weight:800;letter-spacing:.08em;color:{col}'>{tag}</div>"
        f"<div style='padding:.55rem .75rem;border-top:1px solid {HAIR};"
        f"font-size:.84rem;line-height:1.45'>{why}</div>")
st.html("<div style='display:grid;grid-template-columns:minmax(170px,1fr) "
        "minmax(120px,.8fr) 3fr;border:1px solid {0};border-top:none;"
        "border-radius:8px;overflow:hidden;margin:.4rem 0 .9rem'>".format(HAIR)
        + "".join(rows) + "</div>")

heading("Inside H1: what the gap is about")
quick = [
    (f"{fabric_n}/{part['base']}", "named fabric feel or build quality",
     "as the part of the photo-to-real gap that stopped them"),
    (f"{iv['n']}/{iv['n']}", "interviewees checked the fabric first",
     "texture, thickness, softness or weight, if they could touch it"),
    (f"{cf['counts']['Yes']}/{cf['base']}", "would have ordered that day",
     "had the one doubt been cleared: intent survives the doubt"),
]
st.html("<div style='display:grid;grid-template-columns:repeat(auto-fit,"
        "minmax(200px,1fr));gap:.6rem;margin:.3rem 0 .8rem'>"
        + "".join(f"<div style='border-top:3px solid {OK};padding:.45rem .1rem 0'>"
                  f"<div style='font-size:1.6rem;font-weight:750;line-height:1.1'>{a}"
                  f"</div><div style='font-weight:650;font-size:.88rem'>{b}</div>"
                  f"<div style='font-size:.78rem;color:{MUTED};line-height:1.4'>{c}</div>"
                  f"</div>" for a, b, c in quick) + "</div>")

dec_n = stuck["counts"]["Deciding on the item (open it, still leave it)"]
quiet_n = (stuck["counts"]["Coming back (forget it, can't find the wishlist)"]
           + stuck["counts"]["Finding it again (buried, can't spot it)"])
stuck_any = stuck["base"] - stuck["counts"]["None: usually buy what I save"]
note(f"<b>The drop-off check.</b> Asked where they get stuck most, {_pct(dec_n, stuck_any)} "
     f"of those who get stuck named deciding on the item, the largest answer. The two "
     f"quiet drop-offs, A and B, came to {_pct(quiet_n, stuck_any)}: far more than their "
     f"share of public talk, as the prioritisation check on step 2 warned.")
verdict(f"<b>H1 holds outside the data.</b> The barrier ranked first in the secondary "
        f"research, {F.name_of('C2')}, is the doubt Undecided Buyers most want cleared, "
        f"and the doubt is about the fabric itself.", OK)
note(f"Small samples: {sv['responses']} survey responses (bases of {clear['base']}–"
     f"{stuck['base']} per question, because the survey branches) and {iv['n']} "
     f"interviews. They test direction, not size.")


ui.step_footer(5)
