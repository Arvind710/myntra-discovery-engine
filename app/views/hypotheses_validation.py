"""Step 5 · Hypotheses & validation: testable hypotheses, each with the result
that would disprove it, then what the survey and interviews found.

Moved from Insights part 5 and 'what happens next' (2026-12-15).
"""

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

ACCENT = "#CC79A7"

# Mirrors `opportunity.COMPONENTS` — the scoring components, one slider each.
# `segment_fit` is stored but not scored, and so is deliberately absent here.
COMPONENTS = ["prevalence", "intensity", "defer_share",
              "solvable_without_money", "evidence_strength"]

# Each slider's explanation comes from the shared vocabulary layer, so the same
# words describe the same metric wherever it appears in the app.
COMPONENT_HELP = {
    "prevalence": "How much of the addressable conversation raises this pain point, "
                  "scaled against the largest. " + S.explain("share"),
    "intensity": S.explain("workaround"),
    "defer_share": S.explain("defer"),
    "solvable_without_money": S.explain("solvable"),
    "evidence_strength": S.explain("evidence_strength"),
}

# The pipeline stores these labels with their code ids attached, which is right
# for an audit trail and wrong for a page someone reads once.
COMPONENT_LABEL = {
    "prevalence": "How often it comes up",
    "intensity": "How hard people work around it",
    "defer_share": "How often intent survives",
    "solvable_without_money": "Fixable without a discount",
    "evidence_strength": "How well-supported",
}

section = ui.sectioner(5, colour=BAD)

globals().update(pagedata.insights())

_v = json.loads((Path(__file__).resolve().parents[2] / "data" / "validation"
                 / "survey_summary.json").read_text())
_c = _v["survey"]["one_to_clear_up"]
ui.step_header(5, "Hypotheses & validation: does the answer hold outside this data?",
               f"{hyp_n} testable hypotheses, each with a stated disproof. The top pain "
               f"point, <b>{F.name_of(lead_code)}</b>, held up: "
               f"{_c['counts']['Whether the real thing matches the photos'] / _c['base']:.0%} "
               f"of surveyed shoppers most wanted the photo-to-real gap cleared, and all "
               f"{_v['interviews']['n']} interviewees were checking the fabric.")

# ============================================================== PART 5
section(1, f"Hypotheses: {hyp_n}, each with the result that would disprove it",
        "Each is a causal claim with a falsification test and the evidence already "
        "against it. Counts and quotes come from the data; only the wording is the "
        "model's.", BAD, slug="hypotheses")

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

# ========================================================== research plan
section(2, "Research plan: survey and interview guide",
        "Generated from the hypotheses above, so the primary research tests what the "
        "data raised. Deterministic templates, no model call.",
        BAD, slug="research-plan")

ART = Path(__file__).resolve().parents[2] / "data" / "artifacts"
FILES = [("interview_guide.md", "Interview guide",
          "5–6 interviews, 40 minutes. Every question names the hypothesis it is "
          "trying to kill."),
         ("survey_instrument.md", "Survey instrument",
          "Screener plus 12 items. The only instrument here that can measure a "
          "silent pain point."),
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


# ================================================================ validation
# Prediction -> test -> result. The counts are aggregates transcribed from the
# survey sheet and interview notes into data/validation/survey_summary.json;
# no individual response is stored in the repository.
VAL = json.loads((Path(__file__).resolve().parents[2] / "data" / "validation"
                  / "survey_summary.json").read_text())
sv, iv = VAL["survey"], VAL["interviews"]


def _pct(n: int, base: int) -> str:
    return f"{n}/{base} ({n / base:.0%})"


stuck = sv["stuck_step"]
stuck_any = stuck["base"] - stuck["counts"]["None: usually buy what I save"]
dec_n = stuck["counts"]["Deciding on the item (open it, still leave it)"]
quiet_n = (stuck["counts"]["Coming back (forget it, can't find the wishlist)"]
           + stuck["counts"]["Finding it again (buried, can't spot it)"])
clear = sv["one_to_clear_up"]
photo_n = clear["counts"]["Whether the real thing matches the photos"]
part = sv["photo_gap_which_part"]
fabric_n = (part["counts"]["Couldn't tell what the fabric would feel like"]
            + part["counts"]["Couldn't judge how well made it was"])
lot = sv["held_back_a_lot"]
fit_lot = lot["counts"]["Whether it would work for me (size, fit)"]
photo_lot = lot["counts"]["Whether the real thing matches the photos"]
cf = sv["would_have_ordered_same_day_if_cleared"]

section(3, f"Validation: {F.name_of(lead_code)} confirmed as the doubt shoppers most "
           f"want cleared",
        f"The study's predictions were tested with a survey ({sv['responses']} "
        f"responses) and {iv['n']} interviews. Prediction → test → result.",
        OK, slug="validation")

ROWS = [
    ("Shoppers get stuck most at <b>deciding on the item</b> (80% of the talk).",
     "Survey: “which step do you get stuck at most?”",
     f"<b>Supported.</b> Largest single step: {_pct(dec_n, stuck_any)} of those who get "
     f"stuck. The two quiet steps together are {_pct(quiet_n, stuck_any)}, far more than "
     f"their share of public talk, as the prioritisation check expected.", OK),
    (f"<b>{F.name_of(lead_code)}</b> (does the real thing match the photos?) is the pain "
     f"point to solve first.",
     "Survey: “if one uncertainty could be cleared up, which?”",
     f"<b>Supported.</b> Top answer: {_pct(photo_n, clear['base'])}. Of those, "
     f"{_pct(fabric_n, part['base'])} named fabric feel or build quality.", OK),
    ("The doubt is about the material itself, which a listing cannot convey.",
     f"{iv['n']} interviews: “if you could touch it for five seconds, what would you "
     f"check?”",
     f"<b>Supported.</b> All {iv['n']} named fabric quality, texture, thickness, softness "
     f"or weight. All {iv['n']} would have bought, or most likely bought, that day had "
     f"they known how it felt.", OK),
    ("Fixing the doubt converts without a discount: intent survives it.",
     "Survey: “if that uncertainty were cleared, would you have ordered that day?”",
     f"<b>Supported.</b> {_pct(cf['counts']['Yes'], cf['base'])} said yes.", OK),
    ("<b>Size &amp; fit</b> ranks second.",
     "Survey: “how much did each uncertainty hold you back?”",
     f"<b>Stronger than predicted.</b> Size &amp; fit held people back “a lot” most "
     f"often ({_pct(fit_lot, lot['base'])}, against {_pct(photo_lot, lot['base'])} for "
     f"the photo gap), though fewer chose it as the one to clear. A close second, not a "
     f"distant one.", WARN),
]
st.html(
    "<div style='display:grid;grid-template-columns:1.1fr 1fr 1.4fr;gap:0;"
    f"border:1px solid {HAIR};border-radius:8px;overflow:hidden;font-size:.86rem;"
    "line-height:1.45;margin:.6rem 0'>"
    + "".join(f"<div style='padding:.5rem .7rem;font-size:.68rem;font-weight:800;"
              f"letter-spacing:.1em;color:{MUTED};border-bottom:1px solid {HAIR}'>{h}</div>"
              for h in ("PREDICTION (FROM THE DATA)", "TEST", "RESULT"))
    + "".join(f"<div style='padding:.6rem .7rem;border-bottom:1px solid {HAIR}'>{p}</div>"
              f"<div style='padding:.6rem .7rem;border-bottom:1px solid {HAIR};"
              f"color:{MUTED}'>{t}</div>"
              f"<div style='padding:.6rem .7rem;border-bottom:1px solid {HAIR};"
              f"border-left:4px solid {c}'>{r}</div>" for p, t, r, c in ROWS)
    + "</div>")
verdict(f"<b>The study's top pain point held up outside the data:</b> "
        f"{photo_n / clear['base']:.0%} of surveyed shoppers most wanted the "
        f"photo-to-real gap cleared, and every interviewee was checking the fabric.", OK)
note(f"Small samples: {sv['responses']} survey responses (bases of {clear['base']}–"
     f"{stuck['base']} per question, because the survey branches) and {iv['n']} "
     f"interviews. They test direction, not size. Aggregate counts only; no individual "
     f"response is stored.")


ui.step_footer(5)
