"""Step 3 · User segmentation: who is stuck at the chosen step, who can still
be converted, and which group to build for.

Moved from Analysis part 5 and Insights parts 1 and 4 (2026-12-15).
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
ACCENT = "#CC79A7"

# Mirrors `opportunity.COMPONENTS` — the scoring components, one slider each.
# `segment_fit` is stored but not scored, and so is deliberately absent here.
COMPONENTS = ["prevalence", "intensity", "defer_share",
              "solvable_without_money", "evidence_strength"]

# Each slider's explanation comes from the shared vocabulary layer, so the same
# words describe the same metric wherever it appears in the app.
COMPONENT_HELP = {
    "prevalence": "How much of the addressable conversation raises this barrier, "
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

section = ui.sectioner(3, colour=OK)

globals().update(pagedata.analysis())
globals().update(pagedata.insights())

ui.step_header(3, "Segmentation: six groups of wishlisters, one target",
               f"<b>{F.SEGMENTS[F.TARGET_SEGMENT][0]}</b>: {target_n:,} records, " f"{target_n / max(n_addr, 1):.0%} of the {n_addr:,} people who still intend to buy.")

# ============================================================== PART 5
section(1, "Segmentation: three questions split every wishlister into six groups",
        "Three questions about the wishlister, asked in order. Each one sets a group "
        "aside. Every analysed post already answers all three, so the groups cover "
        "everyone.",
        OK, slug="six-groups")

if seg.empty:
    st.info("Segments not derived yet.")
else:
    n_root = sum(seg_by_id.values())
    C = S.STAGE_COLOUR["C"]

    # The deck's decision tree, with the engine's counts on it, drawn as a tree:
    # nested lists, with the connector lines made by CSS borders. st.html strips
    # <svg>, but keeps a <style> block. Each branch's width is weighted by how
    # many groups sit under it, so the four leaves under "Yes" get room.
    LINE = "rgba(128,128,128,0.55)"
    css = f"""<style>
    .segtree ul {{ display:flex; justify-content:center; padding:18px 0 0;
                   margin:0; position:relative; }}
    .segtree li {{ list-style:none; text-align:center; position:relative;
                   padding:18px 4px 0; display:flex; flex-direction:column;
                   align-items:center; min-width:0; }}
    .segtree li::before, .segtree li::after {{ content:''; position:absolute; top:0;
                   right:50%; width:50%; height:18px; border-top:1.5px solid {LINE}; }}
    .segtree li::after {{ right:auto; left:50%; border-left:1.5px solid {LINE}; }}
    .segtree li:only-child::before, .segtree li:only-child::after {{ display:none; }}
    .segtree li:only-child {{ padding-top:0; }}
    .segtree li:first-child::before, .segtree li:last-child::after {{ border:0; }}
    .segtree li:last-child::before {{ border-right:1.5px solid {LINE}; }}
    .segtree ul ul::before {{ content:''; position:absolute; top:0; left:50%;
                   height:18px; border-left:1.5px solid {LINE}; }}
    .segtree > ul {{ padding-top:0; }}
    .segtree .edge {{ font-size:.6rem; font-weight:800; letter-spacing:.08em;
                   color:{MUTED}; margin:-2px 0 4px; min-height:1.1em; }}
    .segtree .q {{ border:1.5px dashed {MUTED}; border-radius:8px; padding:.4rem .7rem;
                   font-size:.84rem; max-width:300px; }}
    .segtree .leaf {{ border:1px solid {HAIR}; border-radius:8px; padding:.5rem .55rem;
                   text-align:left; width:100%; max-width:220px; }}
    </style>"""

    def q(num: str, text: str, count: str = "") -> str:
        return (f"<div class='q'>{count}<span style='color:{MUTED};font-weight:800;"
                f"font-size:.64rem;letter-spacing:.1em'>◆ {num}</span><br>"
                f"<b>{text}</b></div>")

    def leaf(sid: int, mark: str, blurb: str) -> str:
        name = F.SEGMENTS[sid][0]
        n = seg_by_id.get(sid, 0)
        target = sid == F.TARGET_SEGMENT
        style = (f" style='border:2px solid {C};background:rgba(230,159,0,0.10)'"
                 if target else "")
        tag = (f"<div style='font-size:.58rem;font-weight:800;letter-spacing:.1em;"
               f"color:{C}'>TARGET</div>" if target else "")
        return (f"<div class='leaf'{style}>{tag}"
                f"<div style='font-weight:750;font-size:.88rem'>{mark} {name}</div>"
                f"<div style='font-size:1rem;font-weight:750;margin:.1rem 0'>{n:,}"
                f"<span style='font-size:.72rem;color:{MUTED};font-weight:400'> · "
                f"{n / max(n_root, 1):.0%}</span></div>"
                f"<div style='font-size:.74rem;color:{MUTED};line-height:1.35'>{blurb}"
                f"</div></div>")

    def li(edge: str, body: str, kids: str = "", grow: int = 1) -> str:
        return (f"<li style='flex:{grow} 1 0'><div class='edge'>{edge}</div>{body}"
                + (f"<ul>{kids}</ul>" if kids else "") + "</li>")

    today = (li("YES", leaf(3, "③", "Nothing unresolved. Whatever stopped them sits "
                                     "in checkout, not in the decision."))
             + li("NO", leaf(4, "④", "They want it, could buy it today, and something "
                                     "specific is still in the way.")))
    later = (li("YES", leaf(5, "⑤", "Waiting for the trigger, not for an answer."))
             + li("NO", leaf(6, "⑥", "Two blockers at once: timing has to clear before "
                                     "the doubt matters.")))
    q2_kids = (li("YES: A SALE, AN OCCASION, PAYDAY",
                  q("Q3", "Has the buying decision been made?"), later, grow=2)
               + li("NO: COULD BUY TODAY",
                    q("Q3", "Has the buying decision been made?"), today, grow=2))
    q1_kids = (li("NO", leaf(1, "①", "Saved as reference or inspiration. Buying was "
                                     "never the point."))
               + li("NOT ANY MORE", leaf(2, "②", "Meant to buy once. Bought it "
                                                  "elsewhere, or the want faded."))
               + li("YES", q("Q2", "Is the purchase waiting on a future event?"),
                    q2_kids, grow=4))
    root = q("Q1", "Is there an intent to purchase?",
             f"<div style='font-size:.74rem;color:{MUTED}'>{n_root:,} analysed "
             f"records</div>")
    st.html(css + "<div class='segtree' style='margin:.6rem 0 .6rem;overflow-x:auto'>"
            f"<ul>{li('', root, q1_kids)}</ul></div>")

    verdict(f"<b>Undecided Buyers are high-intent, soon-to-buy wishlisters held by "
            f"indecision</b> ({target_n:,}, {target_n / max(n_root, 1):.0%}, the largest "
            f"group). The others either don't have the intent, or aren't buying right "
            f"away if they have decided.", C)
    note(f"<b>How each post is placed:</b> any unresolved doubt at {S.stage_ref(lead)} "
         f"counts as 'not decided', so the groups re-cut evidence the study already has "
         f"(100% coverage, against 6.6% for an earlier split by motive). Collectors are "
         f"removed before ranking (next section); Lapsed Intenders stay in, but the data "
         f"is too thin to say what to build for them (see Target segment).")


# ============================================================== PART 1
section(2, f"Who can be converted: {n_addr:,} people still intend to buy",
        f"Collectors ({int(addr.loc['collectors', 'n']) if 'collectors' in addr.index else 0}) "
        f"and others who never meant to buy are counted, then removed before ranking: "
        f"converting them would work against the user.",
        "#0072B2", slug="who-its-about")

# One bar, to scale, instead of four metric tiles. The subtraction IS the point
# of this step, and four numbers side by side do not show a subtraction.
fig = go.Figure()
for label, value, colour, tone in (
        ("Actually winnable", n_addr, "#0072B2", "white"),
        ("Not a conversion problem", n_removed, "#8C8C8C", "white")):
    fig.add_trace(go.Bar(
        x=[value], y=["corpus"], orientation="h", marker_color=colour,
        text=[f"<b>{label}</b><br>{value:,} · {value / n_corpus:.0%}"],
        textposition="inside", insidetextanchor="middle", textangle=0,
        textfont=dict(color=tone),
        hovertemplate=f"<b>{label}</b><br>{value:,} records<extra></extra>"))
fig.update_layout(
    barmode="stack", height=110, showlegend=False,
    margin=dict(l=6, r=6, t=6, b=6), plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)", xaxis=dict(visible=False),
    yaxis=dict(visible=False), uniformtext=dict(mode="hide", minsize=9))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

cols = st.columns(2)
for col, bucket, title in ((cols[0], "collectors", "Saving for reference"),
                           (cols[1], "c9_no_live_intent", "Never meant to buy")):
    if bucket in addr.index:
        r = addr.loc[bucket]
        col.html(
            f"<div style='border:1px solid {HAIR};border-radius:7px;padding:.7rem .85rem'>"
            f"<div style='font-size:1.4rem;font-weight:750;line-height:1'>"
            f"{int(r['n']):,}</div>"
            f"<div style='font-weight:650;font-size:.92rem;margin-top:.2rem'>{title}</div>"
            f"<div style='font-size:.79rem;color:{MUTED};line-height:1.4;margin-top:.2rem'>"
            f"{float(r['share_of_corpus']):.1%} of everyone we heard from</div></div>")

overlap = int(addr.loc["overlap", "n"]) if "overlap" in addr.index else 0
note(f"The two rules overlap by {overlap}, so they are not additive — "
     f"{n_removed} records come out in total, not "
     f"{int(addr.loc['collectors', 'n']) + int(addr.loc['c9_no_live_intent', 'n'])}.")
verdict(f"<b>All rankings from here use the {n_addr:,} people who still intend to "
        f"buy, not all {n_corpus:,}.</b>", "#0072B2")


# ============================================================== PART 4
section(3, f"Target segment: {F.SEGMENTS[F.TARGET_SEGMENT][0]} "
           f"({target_n:,}, {target_n / max(n_addr, 1):.0%})",
        "Chosen on four tests: size, reachable without a discount, distinctive, and "
        "evidence deep enough to say what stops them.",
        "#56B4E9", slug="who-to-build-for")

PROFILE = [
    ("INTENT TO PURCHASE", "They save in order to buy",
     "A shortlist, not an archive: owning it was already being considered."),
    ("TIME TO PURCHASE", "Nothing external is holding them",
     "No sale or restock to wait for. The delay lasts as long as the doubt."),
    ("DECISION", "Still open, and that is the whole problem",
     "Neither buying nor deleting feels safe, so it stays saved."),
    ("RE-ENGAGEMENT", "They keep coming back inside 30 days",
     "The same item, the size chart, the reviews, near-substitutes."),
    ("PRICE SENSITIVITY", "A budget is already set",
     "Saved inside the band they had in mind. Price is not the blocker."),
    ("BINDING CONSTRAINT", "An unresolved doubt about the item itself",
     "Not money, timing or availability: something the page cannot settle."),
]
heading("What an Undecided Buyer looks like")
st.html("<div style='display:grid;grid-template-columns:repeat(auto-fit,"
        "minmax(300px,1fr));gap:.55rem;margin:.3rem 0 1rem'>"
        + "".join(f"<div style='border-top:3px solid #56B4E9;padding:.45rem .1rem 0'>"
                  f"<div style='font-size:.62rem;font-weight:800;letter-spacing:.1em;"
                  f"color:{MUTED}'>{k}</div><div style='font-weight:700;"
                  f"font-size:.92rem;margin:.1rem 0'>{t}</div><div style='font-size:"
                  f".8rem;color:{MUTED};line-height:1.4'>{d}</div></div>"
                  for k, t, d in PROFILE) + "</div>")
heading("Why this group: four tests")

if rec.empty:
    st.info("Segment recommendation not computed.")
else:
    r = rec.copy()
    r["group"] = r["segment_name"].astype(str)
    # Parsed out of the rationale the pipeline wrote rather than recomputed here,
    # so this cannot disagree with the synthesis step about its own recommendation.
    r["solvable"] = pd.to_numeric(
        r["rationale"].str.extract(r"(\d+)% of its coded barriers are solvable")[0],
        errors="coerce")
    r["sharpest"] = pd.to_numeric(
        r["rationale"].str.extract(r"at ([\d.]+)x the corpus rate")[0], errors="coerce")
    r["cells"] = r["rankable_cells"].astype(int)
    r["pct"] = r["share"].astype(float) * 100
    target = int(F.TARGET_SEGMENT)

    # Four small multiples rather than one eight-column table. The argument here
    # is "wins on the combination, not on any single column", and four charts
    # side by side make that readable in one pass where a table does not.
    TESTS = [
        ("How big", "pct", "% of the winnable population", "{:.0f}%"),
        ("Fixable without a discount", "solvable", "% of its barriers", "{:.0f}%"),
        ("How distinctive", "sharpest", "× the corpus rate, sharpest barrier", "{:.1f}×"),
        ("Can we say what to build?", "cells", "barrier cells with enough evidence", "{:.0f}"),
    ]
    # ONE order for all four charts, fixed here. Sorting each chart by its own
    # field put the groups in four different orders under a single column of
    # labels, so a reader tracing "Undecided Buyers" across the row read its size
    # off chart one and Lapsed Intenders' 11.4x distinctiveness off chart three.
    # Ascending because Plotly draws the first horizontal bar at the bottom.
    dd = r.sort_values("pct", ascending=True)
    colours = ["#56B4E9" if int(sid) == target else "#BBBBBB"
               for sid in dd["segment_id"]]
    for col, (title, field, axis, fmt) in zip(st.columns(4), TESTS):
        fig = go.Figure(go.Bar(
            x=dd[field], y=dd["group"], orientation="h", marker_color=colours,
            text=[fmt.format(v) if pd.notna(v) else "—" for v in dd[field]],
            textposition="outside", cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>%{x}<extra></extra>"))
        fig.update_layout(
            height=250, margin=dict(l=4, r=8, t=42, b=30),
            title=dict(text=title, font=dict(size=12.5), x=0, xanchor="left"),
            plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
            xaxis=dict(visible=False,
                       range=[0, float(dd[field].max() or 1) * 1.35]),
            yaxis=dict(showgrid=False, showticklabels=field == "pct",
                       tickfont=dict(size=10.5)))
        col.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    note("Highlighted bar is the recommended group. Group names appear once, on the "
         "left chart — every chart uses that same row order, so you can read straight "
         "across. Undecided Buyers are top or joint-top on three of the four, and last "
         "on the fourth.")
    note("<b>Distinctive</b> = how often the group raises its top barrier ÷ how "
         "often everyone does. <b>2.2×</b> means twice as often; <b>1×</b> means no "
         "different from everyone else.")

    if not winner.empty:
        w = winner.iloc[0]
        st.success(str(w["rationale"]), icon="🎯")
        if str(w["basis"]) != "segment x code":
            st.warning(
                "This rests on **segment × stage**, not segment × code — too few code "
                "cells reach n ≥ 30. Code-level detail for this segment is "
                "directional: read it as a hint, not as a ranking.", icon="⚠️")

        dist = json.loads(w["distinctive"] or "[]")
        if dist:
            heading("What makes this group distinctive, not merely large")
            dd = pd.DataFrame(dist).sort_values("lift")
            dd["label"] = dd["code"].map(S.voice)
            fig = go.Figure(go.Bar(
                x=dd["lift"], y=dd["label"], orientation="h",
                marker_color="#56B4E9",
                text=[f" {v:.1f}× · {int(n)} people" for v, n in zip(dd["lift"], dd["n"])],
                textposition="outside", cliponaxis=False,
                hovertemplate="<b>%{y}</b><br>%{x:.2f}× the corpus rate<extra></extra>"))
            fig.add_vline(x=1.0, line_dash="dash", line_color=MUTED, line_width=1.5,
                          annotation_text="1× — as common as everywhere else",
                          annotation_position="top", annotation_font_size=10.5)
            fig.update_layout(
                height=110 + 34 * len(dd), margin=dict(l=10, r=10, t=34, b=26),
                plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
                xaxis=dict(range=[0, float(dd["lift"].max()) * 1.55], showgrid=False,
                           title="× more common than in the corpus overall",
                           title_font_size=11),
                yaxis=dict(showgrid=False))
            st.plotly_chart(fig, width="stretch")
            st.info(
                "**One caveat on these multiples.** 'Undecided' is defined as raising a "
                "doubt about the item, so doubt barriers cannot appear in three of the "
                "six groups. Part of each multiple is the definition, not a finding.\n\n"
                "That is why the barrier ranking does not use it: this measure is stored "
                "but kept out of the five-part score.",
                icon="🔁")

    st.warning(
        "**Why not Lapsed Intenders?** They are sharper: their top barrier runs at "
        "**11.4×** the corpus rate, against 2.2× for Undecided Buyers.\n\n"
        "- **But they are 78 people with one barrier** that has enough evidence to "
        "rank. The data says who they are, not what to build for them.\n"
        "- **Undecided Buyers win on the combination:** the largest group that can be "
        "won, fully reachable without a discount, and the only one with enough evidence "
        "to act on.\n"
        "- **Lapsed Intenders are kept as a lead**, carried into the interview guide.",
        icon="⚖️")
    note("Collectors are absent from these four charts: they were removed in section "
         "3.2 before any of this was computed.")



ui.step_footer(3)
