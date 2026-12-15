"""Step 4 · Barrier prioritisation: what stops people at the chosen step,
which barrier to solve first, and whether that ranking survives other
weights and an independent clustering.

Moved from Analysis part 4 and Insights parts 2-3, 'what it found on its
own' and the remaining insights (2026-12-15). 'Barrier' here means what
stops a saved item from being bought; the codebook calls them barriers.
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

section = ui.sectioner(4, colour=ACCENT)

globals().update(pagedata.analysis())
globals().update(pagedata.insights())

ui.step_header(4, "Pain points (barriers): what stops Undecided Buyers, and what to solve first",
               f"<b>{F.name_of(lead_code)}</b> ranks first: {int(lead_row['n'].iloc[0]):,} records, " f"and first in {top_hold:.1%} of {n_draws:,} random re-weightings.")

# ============================================================== PART 4
section(1, f"Barriers at {S.stage_ref(lead)}: what stops a saved item from being "
           f"bought",
        "A barrier (pain point) is what stops a saved item from being bought. Each bar "
        "is one, in shoppers' own words. Grey = fewer than 30 records: shown, not ranked.",
        "#CC79A7", slug="barriers")

shown = prev[(prev["stage"] == lead) & (prev["n"] > 0) & (prev["code"] != "Z-99")].copy()
if shown.empty:
    st.info("No evidence recorded at this step.")
else:
    shown["label"] = shown["code"].map(S.chart_label)
    top = shown.sort_values("n", ascending=False)
    plot = top.head(12).sort_values("n")
    fig = go.Figure(go.Bar(
        x=plot["n"], y=plot["label"], orientation="h",
        marker_color=["#BBBBBB" if v < charts.MIN_N_RANKED else charts.PALETTE[0]
                      for v in plot["n"]],
        text=[f" {int(v):,}" for v in plot["n"]], textposition="outside",
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x:,} records<extra></extra>"))
    fig.update_layout(
        height=120 + 34 * len(plot), margin=dict(l=10, r=10, t=10, b=30),
        plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
        xaxis=dict(range=[0, float(plot["n"].max()) * 1.16], showgrid=False,
                   zeroline=False, title="records mentioning it", title_font_size=11),
        yaxis=dict(showgrid=False))
    st.plotly_chart(fig, width="stretch")

    # Six cards instead of fourteen expanders. An expander that has to be
    # opened one at a time is a wall of clicks, and the mechanism line is the
    # part that actually tells a reader what could be built.
    st.html(f"<div style='font-weight:700;margin:.8rem 0 .1rem'>The six biggest, and "
            f"what each one really is</div>")
    grid = top.head(6).reset_index(drop=True)
    for start in (0, 3):
        for col, (_, r) in zip(st.columns(3), grid.iloc[start:start + 3].iterrows()):
            c = r["code"]
            rr = rel_by_code.get(c)
            if rr is not None and str(rr["verdict"]) in RELIABILITY:
                rcol, rtext = RELIABILITY[str(rr["verdict"])]
                kap = (f" · κ {float(rr['kappa']):.2f}" if int(rr["measurable"]) else "")
                chip = (f"<div style='font-size:.68rem;color:{rcol};margin-top:.5rem'>"
                        f"● {rtext}{kap}</div>")
            else:
                chip = ""
            col.html(
                f"<div style='border:1px solid {HAIR};border-radius:7px;padding:.75rem .8rem;"
                f"height:100%;min-height:172px'>"
                f"<div style='font-size:1.35rem;font-weight:750;line-height:1'>"
                f"{int(r['n']):,}</div>"
                f"<div style='font-size:.72rem;color:{MUTED};margin-bottom:.45rem'>"
                f"records · {int(r['n_distinct_authors']):,} different people · "
                f"{float(r['share']):.0%} of all talk</div>"
                f"<div style='font-weight:650;font-size:.93rem;line-height:1.35'>"
                f"“{S.voice(c)}”</div>"
                f"<div style='font-size:.81rem;color:{MUTED};line-height:1.4;"
                f"margin-top:.3rem'>{S.plain(c)}</div>{chip}</div>")

    # What is INSIDE the biggest barrier. Its headline number says how often it
    # comes up; only the split says what could be built for it.
    big = str(top.iloc[0]["code"])
    sub = db.query("SELECT * FROM analysis_subcode WHERE theme = ? ORDER BY n DESC", (big,))
    if not sub.empty:
        st.html(f"<div style='font-weight:700;margin:1.4rem 0 .1rem'>Inside the biggest "
                f"one — “{S.voice(big)}”</div>")
        note("A barrier's headline number does not tell you what to build; this split "
             "does. A record can carry more than one, so these add to more than 100%.")
        d2 = sub.copy().sort_values("n")
        d2["what"] = d2["subcode"].map(
            lambda x: "not specific enough to place" if x == "unclear"
            else F.subcode_label(big, x))
        fig = go.Figure(go.Bar(
            x=d2["share"], y=d2["what"], orientation="h",
            marker_color=[charts.PALETTE[2] if s != "unclear" else "#BBBBBB"
                          for s in d2["subcode"]],
            text=[f" {v:.0%}  ({int(n):,})" for v, n in zip(d2["share"], d2["n"])],
            textposition="outside", cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>%{x:.0%} of this barrier<extra></extra>"))
        fig.update_layout(
            height=100 + 34 * len(d2), margin=dict(l=10, r=10, t=10, b=10),
            plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
            xaxis=dict(range=[0, float(d2["share"].max()) * 1.3], visible=False),
            yaxis=dict(showgrid=False))
        st.plotly_chart(fig, width="stretch")

    # Co-occurrence, cut from ten pairs to three. Lift is the one statistic here
    # a newcomer will not know, and "2.7x more often than chance" was still a
    # number with a footnote — a reader who has never met the word cannot check
    # it, so they either take it or skip it. It is now drawn as the two rates it
    # is a ratio OF: how often people who raised the first barrier also raised
    # the second, against how often anyone raises the second at all. Both come
    # straight off the stored row, the gap between the bars IS the lift, and the
    # word is introduced underneath once the picture has already made the point.
    # Restricted to pairs where BOTH barriers belong to the step this section is
    # about. Unfiltered, the strongest pairing in the whole corpus is two
    # Coming-back barriers — a real finding, but printed under "inside Deciding
    # on the item" it simply reads as a mistake.
    co = db.query("""SELECT * FROM analysis_cooccurrence
                     WHERE min_support_met = 1 AND code_a <> 'Z-99' AND code_b <> 'Z-99'
                     ORDER BY lift DESC""")
    if not co.empty:
        co = co[(co["code_a"].map(S.stage_of) == lead)
                & (co["code_b"].map(S.stage_of) == lead)].head(3)
    if not co.empty:
        st.html(f"<div style='font-weight:700;margin:1.4rem 0 .1rem'>Barriers that "
                f"travel together</div>")
        note("Each card compares two rates. <b>The top bar</b> is how often the people "
             "who raised the first barrier <i>also</i> raised the second. <b>The bottom "
             "bar</b> is how often anyone in the corpus raises that second barrier at "
             "all. When the top bar is several times the bottom one, the two barriers "
             "are travelling together rather than turning up side by side by accident — "
             "which usually means <b>one compound problem with one fix</b>. That ratio "
             "between the two bars is what the rest of this app calls <i>lift</i>. The "
             "three shown are the pairings with the widest gap, not the ones that come "
             "up most often — two very common barriers land together a lot by accident.")

        def _rate_bar(pct: float, of_max: float, colour: str, label: str) -> str:
            """One rate, drawn to the same scale as its neighbour so the two bars
            can be compared by eye. Scaling each bar to its own maximum would
            make every pairing look identical, which is the opposite of the
            point — the DIFFERENCE between the bars is the finding."""
            width = (pct / of_max * 100) if of_max else 0
            return (f"<div style='font-size:.74rem;line-height:1.35;margin-top:.45rem'>"
                    f"{label} <b>{pct:.0%}</b></div>"
                    f"<div style='margin-top:.2rem;height:8px;background:{HAIR};"
                    f"border-radius:4px;overflow:hidden'>"
                    f"<div style='width:{width:.0f}%;height:100%;background:{colour}'>"
                    f"</div></div>")

        for col, (_, r) in zip(st.columns(len(co)), co.iterrows()):
            lift = float(r["lift"])
            n_a, n_b = int(r["n_a"]), int(r["n_b"])
            n_joint, denom = int(r["n_joint"]), int(r["denominator"])
            together = n_joint / n_a if n_a else 0.0      # P(second | raised the first)
            anyone = n_b / denom if denom else 0.0        # P(second) across the corpus
            top = max(together, anyone)
            col.html(
                f"<div style='border:1px solid {HAIR};border-radius:7px;padding:.75rem .8rem;"
                f"height:100%;min-height:250px'>"
                f"<div style='font-size:.88rem;font-weight:650;line-height:1.35'>"
                f"“{S.voice(r['code_a'])}”</div>"
                f"<div style='color:{MUTED};font-size:.78rem;margin:.25rem 0'>and</div>"
                f"<div style='font-size:.88rem;font-weight:650;line-height:1.35'>"
                f"“{S.voice(r['code_b'])}”</div>"
                f"<div style='height:1px;background:{HAIR};margin:.6rem 0 .1rem'></div>"
                + _rate_bar(together, top, charts.PALETTE[3],
                            f"of the {n_a:,} who raised the first, this many raised "
                            f"the second too:")
                + _rate_bar(anyone, top, "#BBBBBB",
                            "of everyone, this many raise the second at all:")
                + f"<div style='font-size:.78rem;margin-top:.5rem'>"
                f"<b>{lift:.1f}× more likely</b> when the first one is there</div>"
                f"<div style='font-size:.72rem;color:{MUTED}'>"
                f"{n_joint} people raised both</div></div>")

# The pre-registration, and every barrier that found nothing. Collapsed because
# it is a defence rather than a finding — but kept in the page, because a
# barrier list assembled after the fact would be worthless and the only proof
# that this one was not is the list itself.
with st.expander("All 33 barriers (the list was fixed before the data was read)"):
    note("Committed to the repository with a version string and a date <b>before "
         "collection</b>. That is the defence against finding what you expected to "
         "find: the engine cannot invent a category mid-analysis to fit a result it "
         "likes. Barriers that turned out to have no evidence are still shown, greyed — "
         "a barrier nobody mentions is a result; a barrier never <i>checked</i> would "
         "be a hole.")

    def _barrier(code: str, n: int) -> str:
        grey = "" if n else f";color:{MUTED}"
        foot = f"{n} records" if n else "no evidence found"
        return (f"<div style='font-size:.82rem;line-height:1.3;margin-bottom:.45rem"
                f"{grey}'>“{S.voice(code)}”<br><span style='color:{MUTED};"
                f"font-size:.72rem'>{foot} · {S.tag(code)}</span></div>")

    # Stage C gets a double-width column split in two: it holds 14 of the 33, and
    # four equal columns leave three stubs beside one long one — a shape that says
    # "one big category" rather than "this is where everything happens".
    for col, stg in zip(st.columns([1, 1, 2, 1]), S.STAGE_ORDER):
        with col:
            st.html(f"<div style='border-top:4px solid {S.STAGE_COLOUR[stg]};"
                    f"padding-top:.45rem;font-weight:700'>{S.stage_ref(stg)}</div>"
                    f"<div style='color:{MUTED};font-size:.74rem;margin-bottom:.5rem'>"
                    f"{stage_n.get(stg, 0):,} records</div>")
            rs = prev[prev["stage"] == stg].sort_values("n", ascending=False)
            items = [_barrier(r["code"], int(r["n"])) for _, r in rs.iterrows()]
            if len(items) > 8:
                half = (len(items) + 1) // 2
                for sub_col, chunk in zip(st.columns(2), (items[:half], items[half:])):
                    sub_col.html("".join(chunk))
            else:
                st.html("".join(items))


# ============================================================== PART 2
# The provenance of the five components — that there were six, and why one was
# dropped as circular — stood here as a paragraph and made the page clunky
# without teaching a first-time reader anything they needed. It lives in
# `story.explain("segment_fit")`, DECISIONS.md and architecture.md §7.2 instead.
# What a reader DOES need here is the shape of the argument: many barriers, one
# to build for, so every barrier gets asked the same five questions.
n_ranked = int(((opp["excluded"] == 0) & (opp["rank"].notna())).sum())

section(2, f"Prioritisation: {F.name_of(lead_code)} ranks first",
        f"{n_ranked} barriers have enough evidence to rank. Each is scored 0–1 on "
        f"five criteria: <b>how often it comes up</b>, <b>workaround effort</b>, "
        f"<b>would-have-bought signals</b>, <b>fixable without a discount</b>, and "
        f"<b>evidence strength</b>.",
        slug="what-to-solve")

heading("The five weights — how much each question counts", top=".2rem")
note("<b>Adjust the weights:</b> they start equal, because the evidence gives no "
     "reason to favour one criterion. Move a slider and the ranking re-sorts; try to "
     "break it.")

wcols = st.columns(3)
weights = {}
for i, comp in enumerate(COMPONENTS):
    weights[comp] = wcols[i % 3].slider(
        COMPONENT_LABEL[comp], 0.0, 2.0, 1.0, 0.05, help=COMPONENT_HELP[comp])

total_w = sum(weights.values()) or 1.0
opp["live_score"] = sum(opp[c] * weights[c] for c in COMPONENTS) / total_w

ranked = opp[(opp["excluded"] == 0) & (opp["rank"].notna())].copy()
ranked = ranked.sort_values("live_score", ascending=False).reset_index(drop=True)
ranked["live_rank"] = ranked.index + 1

if len(ranked) and lead_code and str(ranked.iloc[0]["code"]) != lead_code:
    st.error(f"**At these weights the answer changes** — from “{S.voice(lead_code)}” "
             f"to “{S.voice(str(ranked.iloc[0]['code']))}”. That is a finding, not a "
             f"malfunction: it means the ranking depends on a judgement you have just "
             f"disagreed with.", icon="↕️")

dec = ranked.head(9).copy()
dec["display"] = dec["code"].map(S.chart_label)
st.plotly_chart(
    charts.contribution(dec.iloc[::-1], "display",
                        {c: COMPONENT_LABEL[c] for c in COMPONENTS},
                        title="", height=440, weights=weights),
    width="stretch")
note("<b>The longest bar is the answer</b> — bar length is the score at the weights "
     "you have set, and each coloured slice is how much one of the five questions "
     "contributed to it. So the length says <i>which barrier wins</i> and the colours "
     "say <i>what it won on</i>. Only the top nine are drawn; the full table is under "
     "the chart. Barriers under 30 records are scored but never ranked — a handful of "
     "comments cannot settle which problem is bigger.")

# Robust to the WEIGHTS and robust to the LABELLING are different claims, and
# the winner is only one of them. Both facts were already in the app, three tabs
# apart; putting them together is the difference between a report and a claim.
if len(ranked):
    top_code = str(ranked.iloc[0]["code"])
    lead_k = db.query("SELECT kappa, verdict FROM analysis_gold_agreement "
                      "WHERE code = ? AND measurable = 1", (top_code,))
    if not lead_k.empty and str(lead_k.iloc[0]["verdict"]) != "reliable":
        st.warning(
            f"**Robust to the weights is not the same as robust to the labelling.** "
            f"“{S.voice(top_code)}” agrees with the human coder at "
            f"κ {float(lead_k.iloc[0]['kappa']):.2f} — *{lead_k.iloc[0]['verdict']}*, "
            "short of the 0.60 bar. Its **rank** survives a thousand reweightings; its "
            "**boundary** against neighbouring doubts does not yet survive a second "
            "reader. That is the first thing the interviews are for.", icon="⚖️")

# The numbers in this callout are read from the stored components rather than
# asserted: an earlier draft said price scored "near zero" on solvability when
# it actually scores 0.50, which the chart directly above would have contradicted.
# Small counts read as words in a sentence and as digits in a table. These are
# sentences.
_WORD = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}


def _ordinal(i: int) -> str:
    return f"{i}{'th' if 11 <= i % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(i % 10, 'th')}"


# Price is the one place where the reader can see the project's own constraint
# change an answer, so it is called out. Both ranks are READ, never asserted:
# an earlier draft hard-coded "8th against 2nd" and went stale the moment the
# score changed, which is the same failure it exists to warn about.
price_live = ranked[ranked["code"] == "C6"]
if not price_live.empty and len(ranked):
    pr = price_live.iloc[0]
    price_rank = int(pr["live_rank"])
    by_size = ranked.sort_values("n", ascending=False).reset_index(drop=True)
    size_rank = int(by_size.index[by_size["code"] == "C6"][0]) + 1
    if price_rank > size_rank:
        st.info(
            # Each ** must close before the following *italic* opens, or Markdown
            # swallows the pair and prints the asterisks. Numbers bold, component
            # names italic, never overlapping.
            f"**Price ranks {_ordinal(price_rank)} here against "
            f"{_ordinal(size_rank)} on size alone, and that is the constraint doing "
            f"its job.** It scores **{float(pr['prevalence']):.2f}** on *how often it "
            f"comes up* — near the top — but only "
            f"**{float(pr['solvable_without_money']):.2f}** on *fixable without a "
            f"discount*, because the research scope rules out monetary remedies. One low "
            f"slice out of five is enough to move it down "
            f"{price_rank - size_rank} places. That is a statement about what this "
            f"project is allowed to build, not a claim that price does not matter — "
            f"it has to be resolved into transparency, anchoring and timing, or "
            f"reported as out of scope.", icon="💰")

# The precise table, under the picture rather than instead of it. This is also
# the element `test_the_weight_sliders_are_live` reads, so it must stay a real
# dataframe and must stay the FIRST one on the page.
with st.expander("The same ranking as numbers, with every component"):
    show = ranked.copy()
    show["what the shopper is thinking"] = show["code"].map(S.voice)
    tbl = show[["live_rank", "what the shopper is thinking", "n", "live_score"] + COMPONENTS]
    tbl.columns = (["#", "what the shopper is thinking", "records", "score"]
                   + [COMPONENT_LABEL[c] for c in COMPONENTS])
    st.dataframe(tbl, width="stretch", hide_index=True,
                 column_config={c: st.column_config.ProgressColumn(
                     c, min_value=0.0, max_value=1.0, format="%.2f")
                     for c in ["score"] + [COMPONENT_LABEL[c] for c in COMPONENTS]})

# "the only one that is large AND fixable" was overclaiming: C1 is also large
# and also scores 1.0 on solvability. It wins on the whole five, not on two.
if lead_code and not lead_row.empty:
    lr = lead_row.iloc[0]
    strong = [c for c in COMPONENTS if float(lr[c]) >= 0.70]
    weakest = min(COMPONENTS, key=lambda c: float(lr[c]))
    verdict(f"<b>Solve first: {F.name_of(lead_code)}</b> (“{S.voice(lead_code)}”): "
            f"{int(lr['n']):,} records, the biggest single barrier, no price change "
            f"needed, and <b>0.70 or better on "
            f"{_WORD.get(len(strong), len(strong))} of the five</b> criteria. Its "
            f"weakest is "
            f"<i>{COMPONENT_LABEL[weakest].lower()}</i> at "
            f"{float(lr[weakest]):.2f}, which is the honest soft spot in the case "
            f"for it.", ACCENT)


# ============================================================== PART 3
section(3, "Sensitivity analysis: does the ranking survive different weights?",
        f"The weights are a judgement call. So the ranking was re-run "
        f"{n_draws:,} times, each weight moved at random by up to ±30%.",
        OK, slug="how-sure")

note(f"Each re-run re-sorts all {n_ranked} barriers with the same scores and "
     f"different emphasis, and records where each one lands.")

if sens.empty:
    st.info("Sensitivity not computed.")
else:
    top = sens.iloc[0]
    n_first = round(float(top["top_share"]) * int(top["n_draws"]))
    st.html(
        f"<div style='display:flex;flex-wrap:wrap;gap:.5rem;margin:.4rem 0 .5rem'>"
        f"<div style='flex:1;min-width:230px;border:1px solid {HAIR};border-radius:7px;"
        f"padding:.75rem .9rem'>"
        # A count, not only a percentage: "1,000 of the 1,000" is a fact about
        # an experiment a reader can picture, where "100.0%" reads as a
        # certainty claim about the world and is rightly disbelieved.
        f"<div style='font-size:2rem;font-weight:750;line-height:1;color:{OK}'>"
        f"{n_first:,} of {int(top['n_draws']):,}</div>"
        f"<div style='font-size:.88rem;margin-top:.25rem'>reweightings still put "
        f"<b>“{S.voice(str(top['code']))}”</b> first "
        f"({float(top['top_share']):.1%})</div></div>"
        f"<div style='flex:1;min-width:230px;border:1px solid {HAIR};border-radius:7px;"
        f"padding:.75rem .9rem'>"
        f"<div style='font-size:2rem;font-weight:750;line-height:1'>±30%</div>"
        f"<div style='font-size:.88rem;margin-top:.25rem'>how far every weight was "
        f"pushed, in both directions, on each of those draws</div></div></div>")

    # Written because the number is high enough to read as a promise. A reader
    # who takes "100%" as "we are certain" will disbelieve the whole page, and
    # they would be right to — the claim is much narrower than that.
    st.warning(
        f"**What this number is not.** It is not a probability that the finding is "
        f"correct, and it is not a confidence level. It answers one narrow question — "
        f"*would a different weighting have given a different winner?* — and the "
        f"answer is no. It says **nothing** about whether the labels underneath are "
        f"right, whether the corpus represents shoppers who never post, or whether "
        f"what people write matches what they do. Two of those are recorded as "
        f"**failing** their thresholds, on this page and in Step 2. A high number "
        f"here means one honest objection has been ruled out, not that there are none "
        f"left.", icon="🔍")

    d = sens.copy()
    d["label"] = d["code"].map(S.chart_label)
    d = d.sort_values("mean_rank", ascending=False)
    d["span"] = d["p95_rank"] - d["p05_rank"]
    d["fixed"] = d["span"] == 0

    fig = go.Figure()
    # The bar runs from the 5th to the 95th percentile rank, so it starts AT
    # p05 rather than half a rank before it — an earlier version offset both
    # ends by -0.5 and the mean marker sat outside its own band.
    #
    # A zero-width band gets a visible marker rather than a bar of no width
    # that silently disappears, because "it did not move" is the strongest
    # result this evidence can produce and must not be the invisible one.
    fig.add_trace(go.Bar(
        x=d["span"], base=d["p05_rank"], y=d["label"], orientation="h",
        marker_color=[OK if f else charts.PALETTE[0] for f in d["fixed"]],
        opacity=0.45, showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(
        x=d["mean_rank"], y=d["label"], mode="markers", showlegend=False,
        marker=dict(size=11, color=[OK if f else charts.PALETTE[0] for f in d["fixed"]],
                    line=dict(width=0)),
        text=[(f"rank {int(a)} in 90% of draws" if f
               else f"ranks {int(a)}–{int(b)} in 90% of draws")
              for f, a, b in zip(d["fixed"], d["p05_rank"], d["p95_rank"])],
        hovertemplate="<b>%{y}</b><br>average rank %{x:.1f}<br>%{text}<extra></extra>"))
    fig.update_layout(
        height=110 + 30 * len(d), margin=dict(l=10, r=20, t=10, b=34),
        plot_bgcolor="rgba(0,0,0,0)", bargap=0.55,
        xaxis=dict(title="rank across 1,000 reweightings (1 is best)",
                   title_font_size=11, showgrid=True, gridcolor=HAIR,
                   dtick=1, range=[0.4, float(d["p95_rank"].max()) + 0.6]),
        yaxis=dict(showgrid=False))
    st.plotly_chart(fig, width="stretch")
    note("Each bar spans the <b>5th to the 95th percentile</b> of where that barrier "
         "landed — the band it stayed inside on 90% of the draws — and the dot is its "
         "average rank. A bare dot means the same rank on essentially every draw, "
         "however the weights were set. That is the strongest form this evidence can "
         "take, and most of this ranking has it.")

    if float(top["top_share"]) >= 0.75:
        # The margin is READ off the two stored scores rather than described, so
        # this sentence cannot drift from the table it is explaining.
        by_score = opp[opp["rank"].notna()].sort_values("rank")
        margin = (float(by_score.iloc[0]["score"]) - float(by_score.iloc[1]["score"])
                  if len(by_score) > 1 else 0.0)
        verdict(f"<b>Robust: {F.name_of(str(top['code']))} ranks first in "
                f"{top_hold:.1%} of {n_draws:,} re-weightings.</b> The reason: "
                f"<b>“{S.voice(str(top['code']))}”</b> leads the runner-up by "
                f"<b>{margin:.2f}</b> of a possible 1.00, and nudging five weights by "
                f"±30% cannot close a gap that size. A result nearer <b>60%</b> would "
                f"have meant the top two cannot be separated on this evidence, and "
                f"would have been reported as a tie.", OK)
    else:
        verdict("The top two cannot be separated on this evidence. The honest headline "
                "is a tie, and the interviews are the tiebreak rather than a "
                "formality.", WARN)

note("This tests the <b>barrier</b> ranking. The matching test for the journey "
     "step (how much under-reporting would change it) is the prioritisation check in "
     "<b>Step 2 · Journey mapping</b>.")


# ================================================================ insights
# The stored insight statements are the audit trail: model-written, every
# number checked against the row it cites, never hand-edited. They carry raw
# code ids and ratios, so each gets a plain headline here (display only) and
# the stored statement sits underneath as the detail.
HEADLINE = {
    "INS-01": ("How barriers connect", "Material doubt and buyer proof come together",
               "People doubting the fabric are 2.7× likelier to also want proof from "
               "real buyers. Fixing one means fixing both."),
    "INS-02": ("How barriers connect", "Fit doubts often bring in someone else's approval",
               "2.9× likelier together; the approval side is coded with lower "
               "confidence."),
    "INS-08": ("How barriers connect", "Sizing is one moment, several barriers",
               "Posts about sizing spill into approval, styling and material doubts."),
    "INS-09": ("How barriers connect", "Quality, price, fit and risk blend into one decision",
               "A cluster of posts found without the barrier list ties six barriers "
               "together."),
    "INS-12": ("How barriers connect", "Return worry goes with quality doubt, not price",
               "Return risk is twice as likely alongside material doubt, and rarer than "
               "chance alongside price."),
    "INS-03": ("Who", "Undecided Buyers: material doubt and fit, almost equally",
               "Material truth in 43% of their posts, Size & fit in 41%."),
    "INS-04": ("Who", "Hesitant Waiters wait on price and value",
               "Price & timing in 71% of their posts; quality doubt in 55%."),
    "INS-05": ("Behaviour", "Shoppers leave Myntra to verify items",
               "Two in three who need outside proof use a workaround to get it."),
    "INS-06": ("Behaviour", "Checkout blockers name their own fix",
               "About a third of checkout complaints say exactly what would have "
               "unblocked them (small bases)."),
    "INS-14": ("Behaviour", "At the decision drop-off, intent mostly survives",
               "Posts that defer the purchase outnumber posts that abandon it, 52% to "
               "20%: a large pool that can still be won."),
    "INS-07": ("Where", "Price complaints are inflated by app-store reviews",
               "Price & timing is 53% of Play Store posts against 24% on Reddit: partly "
               "a source effect."),
    "INS-10": ("What is missing", "Two expected wishlist problems never came up",
               "No post mentions a reverse-chronological list or a missing change "
               "signal."),
    "INS-11": ("Confirms", "The chosen drop-off holds under under-reporting",
               "The same check as step 2's prioritisation check."),
    "INS-13": ("Confirms", "Material truth ranks first under any weighting",
               "The same result as the sensitivity analysis above."),
}
GROUP_ORDER = ["How barriers connect", "Who", "Behaviour", "Where", "What is missing",
               "Confirms"]

ins = db.query("SELECT * FROM insights ORDER BY insight_id")
if not ins.empty:
    n_new = int((ins["novelty"] == 1).sum())
    section(4, f"Insights: {len(ins)} patterns in the barrier data",
            "What the barrier data shows beyond the ranking: which barriers come "
            "together, who raises what, and what people do about it. "
            f"<b>NEW</b> marks the {n_new} that nobody expected before the data was read.",
            ACCENT, slug="insights")
    ins = ins.assign(_g=ins["insight_id"].map(
        lambda i: GROUP_ORDER.index(HEADLINE.get(i, ("Confirms",))[0])))
    for g, rows_ in ins.sort_values(["_g", "insight_id"]).groupby("_g", sort=True):
        heading(GROUP_ORDER[int(g)])
        cards = []
        for _, i in rows_.iterrows():
            _, title, plain = HEADLINE.get(i["insight_id"],
                                           ("", str(i["statement"])[:80], ""))
            new_chip = (f"<span style='font-size:.6rem;font-weight:800;letter-spacing:"
                        f".1em;color:{ACCENT};border:1px solid {ACCENT};border-radius:3px;"
                        f"padding:.02rem .3rem;margin-left:.4rem'>NEW</span>"
                        if int(i["novelty"]) == 1 else "")
            cites = "; ".join(f"{c['table']}[{c['key']}]"
                              for c in json.loads(i["cites"] or "[]"))
            cards.append(
                f"<div style='border:1px solid {HAIR};border-radius:7px;"
                f"padding:.65rem .8rem'>"
                f"<div style='font-weight:700;font-size:.93rem;line-height:1.35'>"
                f"{title}{new_chip}</div>"
                f"<div style='font-size:.84rem;line-height:1.45;margin:.25rem 0'>{plain}"
                f"</div>"
                f"<details style='margin-top:.35rem'><summary style='font-size:.74rem;"
                f"color:{MUTED};cursor:pointer'>As stored, with its source</summary>"
                f"<div style='font-size:.78rem;color:{MUTED};line-height:1.45;"
                f"margin-top:.2rem'>{F.rename_text(str(i['statement']))}<br>"
                f"<b>So what:</b> {F.rename_text(str(i['so_what']))}<br>"
                f"<i>{i['insight_id']} · cites {cites}</i></div></details></div>")
        st.html("<div style='display:grid;grid-template-columns:repeat(auto-fill,"
                "minmax(300px,1fr));gap:.55rem;margin:.2rem 0 .4rem'>"
                + "".join(cards) + "</div>")
    with st.expander("How these were produced and checked"):
        note("A model wrote each insight from the analysis tables. Every insight cites "
             "the rows it rests on, and every number in it was matched against that "
             "row before it was stored; insights failing either check were rejected. "
             "Counts are in the P3 gate report on <b>Methods &amp; limitations</b>.")
        note("<b>NEW</b> means not anticipated by the 28 expectations written down "
             "before any data was read (in the problem statement, not the hypotheses "
             "handed over on step 5). Each insight was compared against all 28 by text similarity, "
             "then the shortlist was checked by hand.")
        note("Two insights (Material truth ranks first) quote the score as 0.819 and "
             "99.6% of weightings, written before a 2026-08-23 rescore. The table now "
             "reads 0.825 and 100%; the claim is unchanged, and the text is left as "
             "written rather than edited by hand.")


section(5, "Barriers too thin to rank",
        "Every barrier that was scored but has fewer than 30 posts, with the reason "
        "it is not ranked.", ACCENT, slug="other-findings")

excl = opp[(opp["excluded"] == 1) | (opp["rank"].isna())].copy()
if excl.empty:
    st.info("Every scored barrier is ranked.")
else:
    with st.expander(f"{len(excl)} barriers scored but not ranked"):
        excl["voice"] = excl["code"].map(S.voice)
        lines = ["| barrier | posts | why it is not ranked |", "|---|---|---|"]
        for _, e in excl.sort_values("n", ascending=False).iterrows():
            lines.append(f"| {F.name_of(e['code'])}: “{e['voice']}” | {int(e['n'])} | "
                         f"{e['exclusion_reason']} |")
        st.markdown("\n".join(lines))


ui.step_footer(4)
