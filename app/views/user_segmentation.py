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

section = ui.sectioner(3, colour=OK)

globals().update(pagedata.analysis())
globals().update(pagedata.insights())

ui.step_header(3, "Segmentation: six groups of wishlisters, one target",
               f"<b>{F.SEGMENTS[F.TARGET_SEGMENT][0]}</b>: {target_n:,} records, " f"{target_n / max(n_addr, 1):.0%} of the {n_addr:,} people who still intend to buy.")

# ============================================================== PART 5
section(1, "Segmentation: three questions split every wishlister into six groups",
        "Intent to buy? Waiting on an event? Decision made? Every analysed post "
        "already answers all three, so the groups cover 100% of the records.",
        OK, slug="six-groups")

if seg.empty:
    st.info("Segments not derived yet.")
else:
    n_root = sum(seg_by_id.values())
    no_intent = seg_by_id.get(1, 0) + seg_by_id.get(2, 0)
    live = seg_by_id.get(3, 0) + seg_by_id.get(4, 0) + seg_by_id.get(5, 0) + seg_by_id.get(6, 0)
    soon = seg_by_id.get(3, 0) + seg_by_id.get(4, 0)
    later = seg_by_id.get(5, 0) + seg_by_id.get(6, 0)

    # The derivation drawn as the decision tree it actually is. This was three
    # numbered sentences of prose, which asks a reader to hold a branching
    # structure in their head — the one thing a diagram does for free.
    #
    # Drawn in Plotly rather than as inline SVG on purpose: `st.html` runs its
    # input through a sanitiser that DROPS <svg> entirely, leaving the wrapper
    # div and an empty gap where the diagram should be. It fails silently, so
    # it is only visible by looking at the rendered page. Plotly also inherits
    # the viewer's light/dark theme, which a hand-rolled SVG would not.
    # Plotly rejects 8-digit hex and bare-dot alpha, and `font.weight` is not
    # available on every version it may be installed against — so tints are
    # written as rgba() and emphasis as <b> markup, both of which are stable.
    C = S.STAGE_COLOUR["C"]
    RULE, TINT = "rgba(128,128,128,0.35)", "rgba(230,159,0,0.14)"
    tree = go.Figure()
    shapes, notes = [], []

    def node(x0, y0, w, label, count, *, sub="", accent=None, h=42):
        x1 = x0 + w
        shapes.append(dict(type="rect", x0=x0, y0=y0, x1=x1, y1=y0 + h,
                           line=dict(color=accent or RULE, width=1.6),
                           fillcolor=TINT if accent else "rgba(0,0,0,0)",
                           layer="below"))
        head = f"<b>{label}</b>" if accent else label
        notes.append(dict(x=x0 + 12, y=y0 + (15 if sub else h / 2), text=head,
                          xanchor="left", yanchor="middle", showarrow=False,
                          font=dict(size=12.5, color=accent) if accent
                          else dict(size=12.5)))
        notes.append(dict(x=x1 - 12, y=y0 + (15 if sub else h / 2),
                          text=f"<b>{count:,}</b>", xanchor="right",
                          yanchor="middle", showarrow=False,
                          font=dict(size=13, color=accent) if accent
                          else dict(size=13)))
        if sub:
            notes.append(dict(x=x0 + 12, y=y0 + 31, text=sub, xanchor="left",
                              yanchor="middle", showarrow=False,
                              font=dict(size=10.5, color=MUTED)))

    def elbow(x1, y1, x2, y2):
        mid = x1 + (x2 - x1) / 2
        shapes.append(dict(type="path", path=f"M {x1},{y1} L {mid},{y1} "
                                             f"L {mid},{y2} L {x2},{y2}",
                           line=dict(color=RULE, width=1.6), layer="below"))

    for x, txt, col in ((196, "① DO THEY STILL WANT IT?", MUTED),
                        (406, "② SOON, OR LATER?", MUTED),
                        (596, "③ IS THE DOUBT RESOLVED?", C)):
        notes.append(dict(x=x, y=18, text=f"<b>{txt}</b>", xanchor="left",
                          yanchor="middle", showarrow=False,
                          font=dict(size=10.5, color=col)))

    elbow(150, 181, 196, 95);  elbow(150, 181, 196, 267)
    elbow(346, 95, 406, 61);   elbow(346, 95, 406, 117)
    elbow(346, 267, 406, 212); elbow(346, 267, 406, 322)
    elbow(536, 212, 596, 193); elbow(536, 212, 596, 245)
    elbow(536, 322, 596, 309); elbow(536, 322, 596, 361)

    # Two lines: "Everyone we heard from" on one line runs straight through
    # the right-aligned count at this box width.
    node(0, 160, 150, "Everyone", n_root, sub="relevant records")
    node(196, 74, 150, "No live intent", no_intent)
    node(196, 246, 150, "Wants to buy", live)
    # These two were bare labels on 130px boxes, and "Lapsed" with a number
    # beside it is not a group a reader can picture — the one person who read
    # this page carefully went looking for "the ones who wanted it and don't any
    # more" and did not find them, because they were sitting right there under a
    # word that did not say so. Nothing branches off these two, so they take the
    # full width of the leaf column and carry the same sub-line as the others.
    node(406, 40, 190, "Collectors", seg_by_id.get(1, 0),
         sub="never meant to buy it")
    node(406, 96, 190, "Lapsed Intenders", seg_by_id.get(2, 0),
         sub="wanted it once — not any more")
    node(406, 191, 130, "Soon", soon)
    node(406, 301, 130, "Later", later)
    node(596, 172, 244, "Ready Buyers", seg_by_id.get(3, 0),
         sub="decided — nothing in the way")
    node(596, 224, 244, "Undecided Buyers", seg_by_id.get(4, 0),
         sub="a doubt is still blocking them", accent=C)
    node(596, 288, 244, "Committed Waiters", seg_by_id.get(5, 0),
         sub="decided, waiting on a condition")
    node(596, 340, 244, "Hesitant Waiters", seg_by_id.get(6, 0),
         sub="waiting, and still unsure")

    tree.update_layout(
        shapes=shapes, annotations=notes, height=420,
        margin=dict(l=4, r=4, t=4, b=4), dragmode=False,
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(range=[-4, 846], visible=False, fixedrange=True),
        yaxis=dict(range=[392, 4], visible=False, fixedrange=True))
    st.plotly_chart(tree, width="stretch", config={"displayModeBar": False})

    note(f"<b>Collectors</b> ({seg_by_id.get(1, 0):,}) never meant to buy, so they are "
         f"counted and then removed before ranking (next section). <b>Lapsed "
         f"Intenders</b> ({seg_by_id.get(2, 0):,}) meant to buy and stopped; they stay "
         f"in, but the data is too thin to say what to build for them (see Target "
         f"segment).")

    note(f"<b>Why it covers everyone:</b> any unresolved pain point at "
         f"{S.stage_title(lead).lower()} means 'not decided', so the groups re-cut the "
         f"same evidence (100% coverage, against 6.6% for an earlier motive-based "
         f"split).")

    verdict(f"<b>Undecided Buyers</b> are the largest group at {target_n:,} "
            f"({target_n / n_root:.0%}) — they want the item, they want it soon, and "
            f"something specific is in the way. Size is only one of the four tests for "
            f"the target segment below.",
            OK)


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
        ("Fixable without a discount", "solvable", "% of its pain points", "{:.0f}%"),
        ("How distinctive", "sharpest", "× the corpus rate, sharpest pain point", "{:.1f}×"),
        ("Can we say what to build?", "cells", "pain point cells with enough evidence", "{:.0f}"),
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
    note("<b>Distinctive</b> = how often the group raises its top pain point ÷ how "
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
                "**Read these multiples with one caveat.** Segments are derived from the "
                "classification: *not decided* is operationalised as the presence of a "
                "Confidence-phase code, so those codes cannot appear in three of the six "
                "groups at all. Part of what you are seeing is the derivation rule "
                "rather than a measurement. **The pain point ranking does not rest on it "
                "at all** — how characteristic a pain point is of this group is measured "
                "and stored, and deliberately kept out of the five-part score for "
                "exactly this reason.",
                icon="🔁")

    st.warning(
        "**The chosen group does not win every column, and the honest reading matters.** "
        "Lapsed Intenders are far *sharper* — their most distinctive pain point runs at "
        "11.4× the corpus rate against 2.2× for Undecided Buyers — so on distinctiveness "
        "alone they would lead. They lose because they are 78 people with **one** "
        "rankable pain point cell: the engine can say who they are and not what to build "
        "for them. Undecided Buyers win on the *combination* — the largest winnable "
        "group, wholly addressable without a discount, and the only one evidenced "
        "deeply enough to act on. A sharper group that cannot be acted on is a research "
        "lead, not a target, and it is carried into the interview guide as one.",
        icon="⚖️")
    note("Collectors are absent from these four charts: they were removed in section "
         "3.2 before any of this was computed.")



ui.step_footer(3)
