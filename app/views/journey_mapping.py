"""Step 2 · Journey mapping: where between saving and buying shoppers get stuck,
and the check that the busiest step is not merely the loudest.

Sections moved here unchanged in substance from the old Analysis page
(parts 1-3); headings and explanatory text rewritten in plain research
vocabulary (2026-12-15).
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


# Verdicts from `analysis_gold_agreement`, mapped to something a reader who has
# never met Cohen's kappa can act on. The wording is deliberately about what to
# DO with the number, not what the number is.
RELIABILITY = {
    "reliable":       (OK,    "human coder agrees"),
    "weak":           (WARN,  "human agrees less often"),
    "unreliable":     (BAD,   "human disagreed — a lead, not a finding"),
    "not measurable": (MUTED, "too few hand labels to check"),
}

section = ui.sectioner(2, colour=S.STAGE_COLOUR["C"])

globals().update(pagedata.analysis())

ui.step_header(2, f"Journey mapping: {lead_share:.0%} of the talk is about one step",
               f"<b>{lead_share:.0%}</b> of the talk ({stage_n.get(lead, 0):,} records) is about one step, <b>{S.stage_title(lead).lower()}</b>, and it holds even if the quieter steps are heavily under-reported.")

# ============================================================== PART 1
arrow = (f"<div style='align-self:center;color:{MUTED};font-size:1.4rem;"
         f"padding:0 .25rem'>&rsaquo;</div>")

section(1, "The wishlist journey: four steps where a saved item can be lost",
        "To be bought, a saved item needs the shopper to come back to the list, find "
        "it again, settle their doubts about it, and get through checkout. Each step "
        "can fail on its own.",
        S.STAGE_COLOUR["A"], slug="four-steps")

# The model drawn as a chain rather than stated as a paragraph. Four cards with
# arrows: the arrows are the content, because these are steps in sequence and
# four parallel columns would say they are four independent buckets.
steps = []
for s in S.STAGE_ORDER:
    spec = S.stages()[s]
    quiet = bool(spec.get("note")) and s in ("A", "B")
    chip = (f"<div style='display:inline-block;font-size:.65rem;padding:.1rem .4rem;"
            f"border:1px solid {HAIR};border-radius:3px;color:{MUTED};"
            f"margin-top:.35rem'>quiet by construction</div>" if quiet else "")
    steps.append(
        f"<div style='flex:1;min-width:160px;border-top:5px solid {S.STAGE_COLOUR[s]};"
        f"padding:.6rem .5rem .2rem 0'>"
        f"<div style='font-weight:750;font-size:1.02rem'>{spec['title']}</div>"
        f"<div style='font-size:.82rem;color:{MUTED};line-height:1.4;margin-top:.25rem'>"
        f"{spec['user_situation']}</div>{chip}</div>")
st.html("<div style='display:flex;flex-wrap:wrap;gap:.3rem;margin:.4rem 0 .3rem'>"
        + arrow.join(steps) + "</div>")

note("<b>Quiet steps:</b> nobody posts about forgetting a wishlist, so the first two "
     "steps are under-reported by nature. The prioritisation check at the end of this "
     "page tests whether that changes the answer.")


# ============================================================== PART 2
section(2, f"Where the talk sits: {lead_share:.0%} at {S.stage_title(lead).lower()}",
        "Every relevant post was tagged against 33 pain points fixed before any data "
        "was read; each pain point belongs to one step. Drawn to scale.",
        S.STAGE_COLOUR["C"], slug="where-the-talk-is")

rows = [{"n": stage_n.get(s, 0), "title": S.stage_title(s), "colour": S.STAGE_COLOUR[s]}
        for s in S.STAGE_ORDER]
st.plotly_chart(charts.journey(rows, height=150), width="stretch")

cols = st.columns(4)
for col, s in zip(cols, S.STAGE_ORDER):
    share = stage_n.get(s, 0) / band_total
    col.html(
        f"<div style='border-top:4px solid {S.STAGE_COLOUR[s]};padding-top:.5rem'>"
        f"<div style='font-size:1.75rem;font-weight:750;line-height:1'>{share:.0%}</div>"
        f"<div style='font-size:.86rem;margin-top:.15rem'>{S.stage_title(s)}</div>"
        f"<div style='font-size:.74rem;color:{MUTED}'>{stage_n.get(s, 0):,} records</div>"
        f"</div>")

verdict(f"<b>{S.stage_title(lead)}: {lead_share:.0%} of mentions "
        f"({stage_n.get(lead, 0):,} records).</b> More than the other three steps "
        f"combined.",
        S.STAGE_COLOUR["C"])
note("Widths show <b>share of conversation, not drop-off.</b> One post can mention "
     "several steps, so this is not a funnel.")


# ============================================================== PART 3
section(3, f"Prioritisation check: is {S.stage_title(lead).lower()} just the loudest step?",
        "Two steps are silent by nature, so picking by volume alone could mislead. "
        "<b>Test:</b> how much would each quiet step need to be under-reported to "
        "overtake it?",
        BAD, slug="loudness-test")

if inv.empty:
    st.info("Inversion threshold not computed.")
else:
    leader_row = inv[inv["inversion_factor"].isna()]
    leader_n = int(leader_row["n"].iloc[0]) if not leader_row.empty else int(inv["n"].max())
    leader_name = (S.stage_title(str(leader_row["stage"].iloc[0]))
                   if not leader_row.empty else S.stage_title(lead))

    # The arithmetic, spelled out once in words before it is drawn. A reader who
    # understands this sentence understands the chart without a legend.
    st.html(
        f"<div style='display:flex;flex-wrap:wrap;gap:.5rem;align-items:stretch;"
        f"margin:.5rem 0 1rem'>"
        f"<div style='flex:1;min-width:190px;border:1px solid {HAIR};border-radius:6px;"
        f"padding:.7rem .85rem'><div style='font-size:.72rem;color:{MUTED};"
        f"letter-spacing:.08em'>WE OBSERVED</div>"
        f"<div style='font-size:1.5rem;font-weight:750'>{leader_n:,}</div>"
        f"<div style='font-size:.82rem'>records blaming <b>{leader_name}</b></div></div>"
        f"<div style='align-self:center;color:{MUTED};font-size:1.3rem'>&rsaquo;</div>"
        f"<div style='flex:2;min-width:260px;border:1px solid {HAIR};border-radius:6px;"
        f"padding:.7rem .85rem'><div style='font-size:.72rem;color:{MUTED};"
        f"letter-spacing:.08em'>SO WE ASK</div>"
        f"<div style='font-size:.95rem;line-height:1.45;margin-top:.15rem'>How badly "
        f"would we have to be <b>under-counting a quiet step</b> for it to overtake "
        f"{leader_n:,} and change the answer?</div></div></div>")

    d = inv[inv["inversion_factor"].notna()].copy()
    d["label"] = d["stage"].map(S.stage_title)
    d = d.sort_values("inversion_factor")
    d["colour"] = [BAD if f <= 3.0 else OK for f in d["inversion_factor"]]
    d["text"] = [f"  {f:.1f}× — we saw {int(n):,}, it would need {leader_n:,}"
                 for f, n in zip(d["inversion_factor"], d["n"])]

    fig = go.Figure(go.Bar(
        x=d["inversion_factor"], y=d["label"], orientation="h",
        marker_color=d["colour"], text=d["text"], textposition="outside",
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x:.1f}× under-reporting required<extra></extra>"))
    # The plausible-silence region, shaded rather than described. Everything
    # inside it is a stage whose ranking silence could genuinely explain.
    # layer="below" is load-bearing: Plotly draws shapes ABOVE traces by
    # default, so without it the band tints the left third of every bar and
    # they read as two-tone for no reason.
    fig.add_vrect(x0=0, x1=3.0, fillcolor=BAD, opacity=0.09, line_width=0,
                  layer="below")
    # S3-MET-3: the fragility line is DRAWN, not captioned. A threshold that
    # lives only in prose is the number a reader skips.
    fig.add_vline(x=3.0, line_dash="dash", line_color=BAD, line_width=2,
                  annotation_text="3× — as much silence as is plausible",
                  annotation_position="top", annotation_font_size=11)
    fig.update_layout(
        height=90 + 62 * len(d), margin=dict(l=10, r=10, t=34, b=28),
        plot_bgcolor="rgba(0,0,0,0)", showlegend=False, bargap=0.45,
        xaxis=dict(range=[0, float(d["inversion_factor"].max()) * 1.62],
                   title="× more records than we saw, before the answer changes",
                   title_font_size=11, showgrid=False, zeroline=False),
        yaxis=dict(showgrid=False))
    st.plotly_chart(fig, width="stretch")

    if tightest is not None:
        fragile = bool(int(tightest["fragile"]))
        verdict(
            (f"The closest call is <b>{S.stage_title(str(tightest['stage']))}</b> at "
             f"<b>{float(tightest['inversion_factor']):.1f}×</b> — ")
            + ("close enough that silence could plausibly explain it. Treat the choice "
               "of step as fragile and let the interviews settle it."
               if fragile else
               f"far past the ~3× that silence can plausibly explain "
               f"(all three quiet steps: " + ", ".join(f"{f:.1f}×" for f in d["inversion_factor"])
               + f"). <b>{leader_name} holds and is the chosen step.</b> Product "
               f"outcome to move: the share of shoppers who open a saved item and add "
               f"it to the bag."),
            BAD if fragile else OK)



ui.step_footer(2)
