"""Home — orientation only. What this is, how it works, where to go next.

WHY THIS PAGE IS SHORT
----------------------
It has had three wrong shapes. First it led with the answer, which asks a
reader to trust a ranking before they know how it was produced. Then it became
the method in full — eight sections, every check and caveat — which is the
right material in the wrong place. Then it was cut back to a map, which was
right, but it still described the four sections as four opaque doors.

Home is the map, and a map shows the streets. Each section now lists its own
parts, read from `lib/nav.py` so the front door and the sidebar cannot fall out
of step with each other. A first-time reader can see the entire app — four
sections, twenty-odd parts — without clicking anything.

The rule for anything added here later is unchanged: **if it is evidence, it
belongs in a section.** Home carries only what someone needs in order to know
where to click.
"""

from pathlib import Path

import streamlit as st

from lib import db, nav, story as S

VIEWS = Path(__file__).resolve().parent
MUTED = "#8a8a8a"
HAIR = "rgba(128,128,128,.28)"

st.title("Where is the biggest opportunity in wishlisting?")
st.html(f"<div style='color:{MUTED};font-size:1.02rem;margin:-.5rem 0 .6rem;"
        f"max-width:74ch;line-height:1.55'>People save things and don't buy them. "
        f"This engine reads public conversation at scale to find out where that breaks "
        f"down, and which group of shoppers is worth building for.</div>")

st.markdown(
    "It is a **discovery instrument, not a dashboard.** It takes one question — *why "
    "don't people buy what they saved?* — and narrows it, in five moves, to a single "
    "barrier and a single group, each with its evidence and its caveats attached.")

# --------------------------------------------------------------- the process
# Five cards with arrows between them, one line each. This is the whole argument
# of the app in the order it is made, and it is the only thing on Home that is
# not navigation. Rendered as one flex row rather than st.columns because the
# arrows are the content: these are moves in sequence, not parallel features.
#
# Called MOVES rather than steps throughout: "step" is reserved, app-wide, for
# the four things a saved item must survive. One word, one meaning.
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

# ---------------------------------------------------------------- the result
# One line on where it landed. A reader who has just been shown the method will
# ask what it produced, and making them hunt for it is its own kind of unclear.
# Read from the same tables the sections read, so it cannot drift from them.
if db.corpus_is_populated():
    rec = db.query("SELECT segment_name, n, share FROM analysis_segment_recommendation "
                   "WHERE recommended = 1")
    opp = db.query("SELECT code, n FROM analysis_opportunity WHERE rank = 1")
    if not rec.empty and not opp.empty:
        r, o = rec.iloc[0], opp.iloc[0]
        st.success(
            f"**Where it lands:** the step is **{S.stage_title('C')}**, the group is "
            f"**{r['segment_name']}** ({int(r['n'])} people, {float(r['share']):.0%} of "
            f"the winnable population), and the barrier to solve first is "
            f"**“{S.voice(o['code'])}”** ({int(o['n'])} records). How each of those was "
            "decided, and what would overturn it, is in the sections below.", icon="🎯")

st.warning(S.PROXY_WARNING, icon="⚠️")

# ------------------------------------------------------------- where to go
# The section list and its sub-parts both come from `lib/nav.py`, so this map
# and the sidebar are the same statement made twice rather than two lists that
# can disagree. Adding a part to a page updates both.
st.html(f"<div style='margin:1.8rem 0 .2rem'>"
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
