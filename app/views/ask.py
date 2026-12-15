"""Ask AI — a conversation with the corpus.

WHAT CHANGED, AND WHY
---------------------
Arvind, on the page this replaces: *"too cluttered ... has information that it
shouldn't have like 5-step process, answered/partly answered etc ... it takes
like 40sec ... doesn't have the context of the chat either. It can't have
conversations about the data. It seems very rigid."*

Every one of those was a real defect, and they had a common cause: the page was
built to SHOW OFF the engine rather than to be used. The five-step pipeline, the
route badges and the answer contract are all things the engine genuinely does —
and all of them are the engine's business, not the reader's. A reader wants to
ask a question and get an answer they can read.

So this page is now a chat window and nothing else: threads on the left, sample
questions when a thread is empty, an input at the bottom. What was removed from
the SCREEN was not removed from the SYSTEM — retrieval, the deterministic gate
and post-hoc verification all still run, and the answer still cites every claim.
The refusal is still there too; it just arrives as a sentence saying the corpus
cannot answer that, rather than as a badge above the answer.

THREE FIXES BEHIND THE GLASS
----------------------------
1. **It streams.** First words in a few seconds instead of a forty-second blank.
   The 40s was never one slow call — it was two calls plus a silent regeneration
   with nothing on screen throughout.
2. **It remembers.** Earlier turns now carry what was ANSWERED, not just what
   was asked, so a follow-up can be a follow-up. See `_history_block` in
   `lib/analyst.py` for why that distinction is the whole difference.
3. **It is allowed to be short.** The answer contract used to mandate seven
   headings on every reply, which is why a one-line question produced a page.

WHAT IS DELIBERATELY KEPT
-------------------------
The restatement line. AR-6 exists because a misread question answered
confidently is the worst failure this system can produce — nothing about the
output looks wrong. It is one muted line above the answer rather than a heading,
but it is still the first thing on screen.

THE SECOND PASS, 2026-08-23 — WHAT A FIRST-TIME READER SEES
-----------------------------------------------------------
Four changes, all from watching someone meet this page for the first time.

1. **The empty state is the shape everyone already knows.** A centred *What can
   I help you with?*, the input directly under it, and six one-line prompts
   below that. `st.chat_input` pins itself to the window bottom at page level
   and renders inline inside a container, so the same widget is the centrepiece
   here and the ordinary bottom bar once a conversation exists.
2. **The wait says how long it will be.** Roughly five seconds of planning and
   retrieval pass before the first token, and unexplained silence is what a
   newcomer reads as a broken page. The status names the stage it is in and
   states the typical total up front.
3. **Two faces, two sides.** The question sits left and narrow with a person's
   avatar; the answer sits right and wide with the engine's. You can see whose
   turn it is without reading a word.
4. **Only evidence failures reach the screen.** The verifier's finding that an
   answer did not carry its caveat in the contracted form is a defect in the
   WRITING, not in the evidence — showing it under a red heading taught readers
   to distrust answers that were fine. The app now appends the standing caveat
   itself and keeps the miss in the record. A number or a quote that cannot be
   traced still gets the warning, because that one means the answer may be
   wrong.
"""

import html
import re
import time
import uuid

import streamlit as st

from lib import analyst as A
from lib import db, nav, story as S, verify as V
from lib.evidence import SOURCE_NAME, example_quote, humanise_row
from lib import reasoning as RSN

MUTED = "#8a8a8a"
HAIR = "rgba(128,128,128,.28)"
ACCENT = "#0072B2"          # the app's default series colour, Okabe-Ito

# The page's own look, injected once. Every selector here was checked against
# the rendered DOM before it was written — `data-testid="stChatMessage"` and
# `.stButton button` are the two stable hooks; the `st-emotion-cache-*` classes
# beside them are build hashes and must never be selected on.
#
# User turns are told apart from answers by a marker element this page renders
# INSIDE the message (`.ask-q`), not by Streamlit's internal classes, so a
# Streamlit upgrade can rename its own classes without silently swapping the
# two styles. If `:has()` is unavailable the messages simply all take the
# answer shape, which is a plainer page rather than a broken one.
CSS = f"""
<style>
[data-testid="stChatMessage"] {{
  border: 1px solid {HAIR};
  border-radius: 14px;
  padding: .9rem 1.1rem;
  margin: .55rem 0 .9rem;
  background: rgba(128,128,128,.045);
}}
/* Two people talking: the question sits left and short, the answer sits right
   and wide, and both keep a face. The offset is what makes a transcript
   readable at a glance — you can see whose turn it is without reading a word.
   WIDTH, not margin. Streamlit gives the message box a full-width block, so a
   margin does not narrow it — it pushes the box out of its own container and
   the answer overflowed to the right. Measured in the DOM: both boxes came
   back 1016px wide inside a 1016px parent with the margins applied. Setting an
   explicit width and letting `auto` do the aligning is what actually tilts
   them. */
[data-testid="stChatMessage"]:has(.ask-q) {{
  background: transparent;
  border: 1px solid {HAIR};
  border-radius: 14px 14px 14px 4px;
  padding: .6rem .95rem;
  width: 76%;
  max-width: 100%;
  margin: 1.5rem auto .2rem 0;
}}
[data-testid="stChatMessage"]:has(.ask-a) {{
  border-radius: 14px 14px 4px 14px;
  width: 92%;
  max-width: 100%;
  margin: .5rem 0 1.1rem auto;
}}
@media (max-width: 800px) {{
  [data-testid="stChatMessage"]:has(.ask-q),
  [data-testid="stChatMessage"]:has(.ask-a) {{ width: 100%; margin-left: 0; }}
}}
/* The marker element is empty but still a flex item, so the block gap pushed
   the question a line below its own accent rule. Closing the gap fixes the
   alignment; removing the element entirely collapses the message box instead,
   which is worse. */
[data-testid="stChatMessage"]:has(.ask-q) [data-testid="stVerticalBlock"] {{
  gap: 0;
}}
/* Streamlit trims trailing space inside a chat message with a -1rem margin on
   the markdown container. That is invisible under its own 1rem padding and
   eats the bottom of any tighter box — it collapsed this one to 12px with the
   text hanging out below. Measured in the DOM, not guessed. */
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {{
  margin-bottom: 0;
}}
[data-testid="stChatMessage"]:has(.ask-q) p {{
  font-size: 1.02rem; font-weight: 620; line-height: 1.45; margin-bottom: 0;
}}
/* the closing invitation the contract asks for, set apart from the answer */
[data-testid="stChatMessage"]:has(.ask-a) p:last-child em {{
  color: {ACCENT}; font-style: normal; font-weight: 600;
}}
/* Suggestions sit UNDER the input on the empty state, so they are quiet
   prompts rather than the main event: small, pill-shaped, one line each. */
.stButton button {{
  text-align: left;
  justify-content: flex-start;
  white-space: normal;
  line-height: 1.35;
  min-height: 0;
  padding: .42rem .8rem;
  border-radius: 999px;
  border: 1px solid {HAIR};
  font-size: .84rem;
  font-weight: 500;
  transition: border-color .13s ease, transform .13s ease;
}}
.stButton button:hover {{
  border-color: {ACCENT};
  transform: translateY(-1px);
}}
/* The label sits in a nested flex box of Streamlit's own, which centres it,
   so left-aligning the button element alone does nothing — the rendered DOM
   shows the inner div doing the centring.
   NEVER write an HTML tag inside one of these comments: `st.html` sanitises
   its input, sees the tag, and silently drops the ENTIRE style block. That is
   how this whole stylesheet went missing once, with no error anywhere. */
.stButton button > div {{ justify-content: flex-start; width: 100%; }}
.stButton button [data-testid="stMarkdownContainer"] {{
  width: 100%; text-align: left;
}}
/* the sidebar's own buttons are navigation, and must stay compact */
[data-testid="stSidebar"] .stButton button {{
  min-height: 0;
  padding: .34rem .6rem;
  font-size: .86rem;
  border-radius: 8px;
  transform: none;
}}
/* chips size to their text and sit centred under the input; the sidebar's
   buttons are navigation and stay full width */
[data-testid="stChatInput"] {{ border-radius: 12px; }}
.stButton {{ display: flex; justify-content: center; }}
[data-testid="stSidebar"] .stButton {{ display: block; }}
</style>
"""

# The canonical ten (FR-4.4), in the reader's words rather than the codebook's.
# (chip, question): the chip is what fits under an input box, the question is
# the one the engine was actually graded on and the one that gets sent.
SUGGESTED = [
    ("What stops people buying?",
     "What stops people from buying the things they have saved?"),
    ("Fit or price — which matters more?",
     "How much does fit and size uncertainty matter compared with price?"),
    ("Do savers actually mean to buy?",
     "Are people who wishlist actually intending to buy, or just bookmarking?"),
    ("Where do they go to check?",
     "What do people go looking for outside the app before they buy?"),
    ("Who gets stuck, and how?",
     "Do different kinds of shoppers get stuck in different ways?"),
    ("What should we build first?",
     "What should we build first, and what would prove it wrong?"),
]

# Human names for the tables a citation can point at, so a reference reads as
# evidence rather than as a schema.
TABLE_LABEL = {
    "analysis_code_prevalence": "how often it comes up",
    "analysis_source_code": "by source",
    "analysis_segment_code_v2": "by shopper group",
    "analysis_cooccurrence": "appears together with",
    "analysis_stage_outcome": "journey stage and outcome",
    "analysis_opportunity": "opportunity score",
    "analysis_evidence_strength": "how well-supported",
    "analysis_counterfactuals": "would have bought if",
    "analysis_workaround": "effort spent working around it",
    "analysis_addressable": "who is actually winnable",
    "analysis_stage_inversion": "how fragile the stage ranking is",
    "analysis_subcode": "finer breakdown",
    "analysis_cluster_code": "blind clusters vs the codebook",
    "analysis_weight_sensitivity": "robustness of the ranking",
    "analysis_segment_recommendation": "which group to target",
    "analysis_gold_agreement": "agreement with the human coder",
    "analysis_method_flags": "registered limitation",
    "cluster_labels": "what the blind clustering called it",
    "insights": "generated insight",
    "hypotheses": "hypothesis",
    "record": "what someone actually said",
}

# A citation that is still arriving looks like `[[analysis_code_pre` mid-stream.
# Hiding the tail keeps the machinery off the screen while the text lands.
_PARTIAL_CITE = re.compile(r"\[\[[^\]]*$")


def _hide_open_marks(text: str) -> str:
    """Mid-stream, drop a bold mark whose partner hasn't arrived yet.

    `**86% (of 241` would otherwise show its raw stars until the closing `**`
    lands. The words still show, unbolded, and turn bold once the pair closes.
    """
    text = re.sub(r"\*+$", "", text)           # a mark still arriving
    if text.count("**") % 2:
        i = text.rfind("**")
        text = text[:i] + text[i + 2:]
    return text

# The engine gets the same face it wears in the nav; the reader keeps
# Streamlit's default. An avatar is the cheapest way to tell two voices apart
# on a long page, and it survives any theme.
AVATAR = {"user": "🙋", "assistant": "🔎"}

# Zero-height, invisible, and the only thing the stylesheet needs in order to
# tell a question from an answer. See the note above CSS for why this is not
# done with Streamlit's own class names.
QUESTION_MARK = "<span class='ask-q' style='display:none'></span>"
ANSWER_MARK = "<span class='ask-a' style='display:none'></span>"

# The typical wait, from the timings recorded in `analyst.py`: the planner runs
# about 5s and the answer starts arriving about 9s after that. A number here is
# the difference between "it is working" and "it is broken" for someone who has
# never used this page.
TYPICAL_SECONDS = "about 15–20 seconds"

# Shown in place of the contract's own caveat clause when the model omits it.
# The app's own words, never the model's, and deliberately the narrowest true
# statement — the standing caveat that binds every number this page can produce.
CAVEAT_LINE = (
    "<div style='color:#8a8a8a;font-size:.82rem;line-height:1.5;"
    "border-left:2px solid rgba(128,128,128,.28);padding-left:.6rem;"
    "margin:.6rem 0 .2rem'>Read this as a share of what people <i>said</i> in "
    "public — never as a drop-off or conversion rate.</div>")

VERIFY_WARNING = (
    "**One claim above could not be traced to its evidence.** Every number is "
    "checked against the rows the engine retrieved and every quote against the "
    "records it read. These did not match, so they are flagged here rather than "
    "quietly removed — treat them as unverified, and the rest of the answer on "
    "its own merits."
)

# What the reader is shown when a check fails, and what is kept off the screen.
#
# The verifier makes two very different kinds of finding. One says a NUMBER or a
# QUOTE in the answer is not supported by the evidence retrieved — that is a
# reason to distrust the answer, and it must be on screen. The other says the
# answer did not carry its caveat in the form the contract asks for. That is a
# defect in the WRITING, not in the evidence, and showing it under a red
# heading taught first-time readers to distrust an answer that was fine.
# Arvind: *"the new person might mistake it for a wrong answer."*
#
# So the presentation miss is handled rather than announced: the standing
# caveat is appended in the app's own words, deterministically, and the miss is
# still recorded in the turn and still counted by the eval suite.
EVIDENCE_PROBLEMS = (
    "unsupported number", "unverifiable quote", "citation not retrieved",
    "uncited claim", "missing evidence type", "out-of-scope claim",
    "share stated as a funnel measure",
)


def evidence_problems(problems: list[str] | None) -> list[str]:
    """Only the findings that bear on whether the answer can be trusted."""
    return [p for p in (problems or [])
            if str(p).split(":")[0].strip() in EVIDENCE_PROBLEMS]


def missing_caveat(problems: list[str] | None) -> bool:
    return any(str(p).startswith("missing section") for p in (problems or []))


def number_citations(text: str) -> tuple[str, list[dict]]:
    """Replace `[[table|key]]` with `[n]`, returning the reference list.

    Numbering follows first appearance, the way a paper does, so a reader
    scanning down the references meets them in the order the argument used them.
    """
    refs: list[dict] = []
    index: dict[tuple[str, str], int] = {}

    def repl(m: re.Match) -> str:
        table = "record" if m.group(1) in ("rec", "record") else m.group(1)
        key = m.group(2).strip()
        hit = index.get((table, key))
        if hit is None:
            hit = len(refs) + 1
            index[(table, key)] = hit
            refs.append({"n": hit, "table": table, "key": key})
        return f"<sup>[{hit}]</sup>"

    return (V.CITATION.sub(repl, text or ""), refs)


def _describe_key(table: str, key: str) -> str:
    """Turn a citation key into something a reader recognises."""
    if table == "record":
        return "a post in the study's data"
    parts = [p.strip() for p in str(key).split("|")]
    named = []
    for p in parts:
        if re.fullmatch(r"[A-DZ]\d+(\.\d+)?|Z-99", p):
            named.append(S.name(p) or p)
        elif "_" in p:
            # Flag ids and bucket names are snake_case internals. Left as-is
            # they put `proxy_not_funnel` in front of a reader, which is the
            # same mistake the readability pass removed from the other pages.
            named.append(p.replace("_", " "))
        else:
            named.append(p)
    return " · ".join(named)


def resolve_references(refs: list[dict], answer, con=None) -> list[dict]:
    """Turn citations into plain, self-contained dicts.

    Resolved once, at answer time, rather than on every rerun: a Streamlit
    script re-executes top to bottom on every interaction, and a thread list
    that had to keep whole `Retrieved` objects alive to redraw an old answer
    would grow its memory with the conversation. These are strings.
    """
    if not refs:
        return []
    by_record = {r.get("record_id"): r for r in answer.records}
    rows = {(r["_cite"]["table"], str(r["_cite"]["key"])): r
            for r in answer.rows if r.get("_cite")}

    # Records the answer already quotes are not repeated as a figure's example,
    # and no two figures share one.
    quoted = {ref["key"] for ref in refs if ref["table"] == "record"}
    out = []
    for ref in refs:
        item = {"n": ref["n"],
                "label": TABLE_LABEL.get(ref["table"], ref["table"]),
                "kind": ref["table"]}
        if ref["table"] == "record":
            rec = by_record.get(ref["key"])
            if rec is None:
                item["detail"] = "record not in this answer's evidence"
            else:
                item["source"] = rec.get("source", "")
                item["url"] = rec.get("source_url") or ""
                item["codes"] = ", ".join(
                    S.name(c) for c in (rec.get("_codes") or []) if c)
                body = rec.get("_span") or (rec.get("text_raw") or "")[:300]
                item["quote"] = html.escape(str(body))[:400]
        else:
            item["detail"] = _describe_key(ref["table"], ref["key"])
            row = rows.get((ref["table"], str(ref["key"])))
            if row:
                shown = {k: v for k, v in row.items()
                         if not str(k).startswith("_") and k != "run_id"
                         and v is not None}
                item["pretty"] = humanise_row(ref["table"], shown)
                ex = example_quote(con, ref["table"], row, skip=quoted)
                if ex:
                    quoted.add(ex["record_id"])
                    item["example"] = ex
        out.append(item)
    return out


# ---------------------------------------------------------------- presentation
# Display only. The verifier reads the RAW answer text, `Interpretation:` and
# all, before any of this runs, so nothing here can loosen what it checks.

INTERP_TAG = "Analyst's reading"

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITAL = re.compile(r"(?<![\*\w])\*(?!\s)(.+?)(?<!\s)\*(?![\*\w])")
_INTERP_PARA = re.compile(r"^\s*Interpretation:\s*", re.I)


def _inline_md(text: str) -> str:
    """The two inline marks an answer uses, as HTML: a paragraph rendered as a
    raw HTML block is not parsed as markdown, so `**241**` would show stars."""
    return _ITAL.sub(r"<i>\1</i>", _BOLD.sub(r"<b>\1</b>", text))


_SENTENCE = re.compile(
    r".+?(?:[.!?…][\"”’)]*|$)(?:\s*<sup>\[\d+\]</sup>)*(?=\s+|$)", re.S)
_CITED = re.compile(r"<sup>\[\d+\]</sup>")


def _reading_block(text: str) -> str:
    return (f"<div style='border-left:3px solid {ACCENT};"
            f"background:rgba(0,114,178,.07);border-radius:0 8px 8px 0;"
            f"padding:.45rem .75rem;margin:.15rem 0 .9rem'>"
            f"<div style='font-size:.66rem;font-weight:800;letter-spacing:.12em;"
            f"text-transform:uppercase;color:{ACCENT};margin-bottom:.2rem'>"
            f"{INTERP_TAG}</div>"
            f"<div style='line-height:1.55'>{_inline_md(text)}</div></div>")


# The answer ends with one suggested follow-up, in italics. It is shown as a
# button under the answer, so a reader can ask it with one click.
_FOLLOW_UP = re.compile(r"\n\s*\n\s*\*([^*\n]+\?)\*\s*$")


def split_follow_up(text: str) -> tuple[str, str | None]:
    m = _FOLLOW_UP.search(text or "")
    if not m:
        return text, None
    return text[:m.start()].rstrip(), m.group(1).strip()


def follow_up_button(q: str | None, key: str, disabled: bool = False) -> None:
    if q and st.button(f"↳ {q}", key=key, disabled=disabled):
        st.session_state["pending"] = q
        st.rerun()


def present_answer(rendered: str) -> str:
    """Show the analyst's own reading as a labelled block, apart from evidence.

    An `Interpretation:` paragraph often carries cited facts as well as the
    reading itself ("...doesn't validate it. Doubts about fabric ranked highest,
    with 241 records [1]."). Boxing the whole paragraph would label evidence as
    inference, so it is split by sentence: uncited sentences go in the reading
    block, cited ones render as ordinary evidence, in the order written. Every
    other paragraph is left exactly as the model wrote it."""
    out = []
    for para in re.split(r"\n\s*\n", rendered or ""):
        if not _INTERP_PARA.match(para):
            out.append(para)
            continue
        body = _INTERP_PARA.sub("", para, count=1).strip()
        runs: list[tuple[bool, list[str]]] = []
        for sent in (m.group(0).strip() for m in _SENTENCE.finditer(body)):
            if not sent:
                continue
            cited = bool(_CITED.search(sent))
            if runs and runs[-1][0] == cited:
                runs[-1][1].append(sent)
            else:
                runs.append((cited, [sent]))
        for cited, sents in runs:
            text = " ".join(sents)
            out.append(text if cited else _reading_block(text))
    return "\n\n".join(out)


ANSWER_KEY = (
    f"<div style='color:{MUTED};font-size:.74rem;margin:.1rem 0 .5rem'>"
    f"<sup>[n]</sup> sentences are evidence, traced below · "
    f"<span style='color:{ACCENT};font-weight:700'>{INTERP_TAG}</span> "
    f"is inference from that evidence, not a measured fact</div>")

_CARD = ("display:flex;gap:.6rem;align-items:flex-start;padding:.5rem 0;"
         f"border-bottom:1px solid {HAIR}")
_BADGE = (f"flex:none;min-width:1.7rem;text-align:center;font-size:.72rem;font-weight:700;"
          f"color:{ACCENT};border:1px solid {ACCENT};border-radius:6px;padding:.05rem .25rem")
_HEAD = (f"font-size:.66rem;font-weight:800;letter-spacing:.12em;text-transform:uppercase;"
         f"color:{MUTED};margin:.7rem 0 .1rem")


def _example_html(ex: dict | None) -> str:
    """The real post behind a figure: verbatim, attributed, linked."""
    if not ex:
        return ""
    src = SOURCE_NAME.get(ex.get("source", ""), ex.get("source", ""))
    link = (f" · <a href='{html.escape(ex['url'], quote=True)}' target='_blank' "
            f"rel='noopener'>open ↗</a>" if ex.get("url") else "")
    return (f"<div style='margin:.3rem 0 .1rem;padding-left:.6rem;"
            f"border-left:2px solid {HAIR};font-style:italic;line-height:1.45;"
            f"font-size:.9rem'>e.g. “{ex['quote']}”"
            f"<span style='font-style:normal;color:{MUTED};font-size:.76rem'>"
            f" — {src}{link}</span></div>")


def render_reasoning(info: dict | None) -> None:
    """The analyst's steps for this answer, collapsed under it. Every line is
    from the loop's own records (`lib/reasoning.py`); nothing is generated."""
    rows = RSN.steps(info or {})
    if not rows:
        return
    parts = []
    for n, (head, body) in enumerate(rows, 1):
        text = html.escape(body).replace("\n", "<br>")
        parts.append(
            f"<div style='{_CARD}'><span style='{_BADGE}'>{n}</span>"
            f"<div style='min-width:0'><div style='font-weight:650;line-height:1.4'>"
            f"{head}</div><div style='color:{MUTED};font-size:.86rem;line-height:1.5;"
            f"margin-top:.15rem'>{text}</div></div></div>")
    with st.expander("How I answered this"):
        st.html("".join(parts))


def render_references(resolved: list[dict]) -> None:
    if not resolved:
        return
    records = [i for i in resolved if i["kind"] == "record"]
    rows = [i for i in resolved if i["kind"] != "record"]
    title = (f"Where this came from — {len(records)} "
             f"{'quote' if len(records) == 1 else 'quotes'} and {len(rows)} "
             f"{'figure' if len(rows) == 1 else 'figures'}")
    with st.expander(title):
        if records:
            parts = [f"<div style='{_HEAD}'>What people said</div>"]
            for item in records:
                src = SOURCE_NAME.get(item.get("source", ""), item.get("source", ""))
                meta = [m for m in (src, item.get("codes") and f"tagged {item['codes']}") if m]
                link = (f" · <a href='{html.escape(item['url'], quote=True)}' "
                        f"target='_blank' rel='noopener'>open the original ↗</a>"
                        if item.get("url") else "")
                body = (f"<div style='font-style:italic;line-height:1.5'>"
                        f"“{item['quote']}”</div>" if item.get("quote")
                        else f"<div style='color:{MUTED}'>{item.get('detail', '')}</div>")
                parts.append(
                    f"<div style='{_CARD}'><span style='{_BADGE}'>{item['n']}</span>"
                    f"<div style='min-width:0'>{body}<div style='color:{MUTED};"
                    f"font-size:.76rem;margin-top:.2rem'>{' · '.join(meta)}{link}"
                    f"</div></div></div>")
            st.html("".join(parts))
        if rows:
            parts = [f"<div style='{_HEAD}'>The numbers behind it</div>"]
            for item in rows:
                # `row` was the old column dump; transcripts saved before this
                # change still carry it, and it is not shown any more.
                line = item.get("pretty") or item.get("detail", "")
                parts.append(
                    f"<div style='{_CARD}'><span style='{_BADGE}'>{item['n']}</span>"
                    f"<div style='min-width:0'><div style='line-height:1.5'>{line}</div>"
                    f"{_example_html(item.get('example'))}"
                    f"<div style='color:{MUTED};font-size:.76rem;margin-top:.15rem'>"
                    f"{item['label']}</div></div></div>")
            st.html("".join(parts))
        st.caption("Every number is checked against these rows and every quote "
                   "against its record before the answer is shown.")


def _find_api_key() -> tuple[str, str]:
    """(key, where-it-came-from)."""
    import os
    # Match on a NORMALISED name: lowercased, with punctuation removed. The key
    # was added to the deployment as `OpenAIAPI_Key` and an exact-spelling
    # lookup missed it, so a correctly-configured app reported itself
    # unconfigured. Capitalisation and underscores are not a meaningful part of
    # what someone typed into a secrets box, and treating them as significant
    # only creates this failure.
    def norm(name: str) -> str:
        return re.sub(r"[^a-z0-9]", "", str(name).lower())

    wanted = {"openaiapikey", "openaikey", "apikey", "openai"}

    def scan(mapping, path: str) -> tuple[str, str] | None:
        try:
            keys = list(mapping.keys())
        except Exception:                                      # noqa: BLE001
            return None
        for k in keys:
            v = mapping.get(k)
            if isinstance(v, str) and v.strip() and norm(k) in wanted:
                return (v.strip(), f"{path}[{k}]")
        return None

    try:
        sec = st.secrets
        hit = scan(sec, "secrets")
        if hit:
            return hit
        # a nested section, e.g.  [openai]\n api_key = "sk-..."
        for k in list(sec.keys()):
            block = sec.get(k)
            if hasattr(block, "keys"):
                hit = scan(block, f"secrets[{k}]")
                if hit:
                    return hit
    except Exception:                                          # noqa: BLE001
        pass
    v = os.environ.get("OPENAI_API_KEY", "")
    return ((v.strip(), "environment") if v.strip() else ("", ""))


def _secrets_seen() -> str:
    """What the deployment can actually see. Names only, never values."""
    try:
        keys = list(st.secrets.keys())
    except Exception as exc:                                   # noqa: BLE001
        return f"No secrets are readable at all ({type(exc).__name__})."
    if not keys:
        return "Secrets are readable but completely empty."
    hits = [k for k in keys if "openai" in str(k).lower() or "api" in str(k).lower()]
    return (f"The deployment can see {len(keys)} secret entr"
            f"{'y' if len(keys) == 1 else 'ies'}: {', '.join(map(str, keys))}."
            + (f" Nothing among them looks like an OpenAI key."
               if not hits else
               f" `{hits[0]}` looks close — if the key sits under a section "
               f"heading like `[openai]`, move it to the top level."))



# ---------------------------------------------------------------------------
# Threads
# ---------------------------------------------------------------------------
# Held in `st.session_state`, which means they last as long as the browser tab
# and no longer. That is the honest scope for this app: the URL is public and
# shared, so persisting conversations server-side would put one visitor's
# questions in front of the next one. The sidebar says so rather than implying
# a history that will survive a refresh.

def _threads() -> dict:
    st.session_state.setdefault("threads", {})
    st.session_state.setdefault("order", [])
    return st.session_state["threads"]


def _new_thread() -> str:
    tid = uuid.uuid4().hex[:8]
    _threads()[tid] = {"id": tid, "title": "New chat", "messages": []}
    st.session_state["order"].insert(0, tid)
    st.session_state["active"] = tid
    return tid


def _active() -> dict:
    threads = _threads()
    tid = st.session_state.get("active")
    if tid not in threads:
        tid = _new_thread()
    return threads[tid]


def _title_from(question: str) -> str:
    q = " ".join(str(question).split())
    return q[:38] + ("…" if len(q) > 38 else "")


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

st.html(CSS)

# NO JUMPING TO THE BOTTOM
# ------------------------
# A page with `st.chat_input` in it gets Streamlit's stick-to-bottom scroller
# (`stAppScrollToBottomContainer`): whenever the page grows while the reader is
# at the bottom, it animates the scroll down to the new bottom. So a reader who
# had just started on an answer was thrown to the end of it when the evidence
# expander arrived on the closing rerun, and opening the expander threw them to
# the last figure. There is no option to turn it off.
#
# The scroller moves the page by writing `scrollTop`. This script refuses that
# write on the one container when it would move the page DOWN, which leaves the
# reader's own scrolling (wheel, touch, keys, scrollbar — none of them use that
# setter) and any scroll back to the top untouched. In its place it does the one
# scroll a chat page should do: when a new question appears, bring it to the
# top of the view, so the answer streams in below it and nothing moves while it
# is read. Installed once per browser tab; it re-attaches if Streamlit swaps the
# container, and does nothing on a page without one.
SCROLL_JS = """
<style>[data-testid="stChatMessage"]:has(.ask-q){scroll-margin-top:4.5rem}</style>
<script>
(() => {
  if (window.__askNoJump) return;
  window.__askNoJump = true;
  const desc = Object.getOwnPropertyDescriptor(Element.prototype, "scrollTop");
  let seen = -1, lastBox = null;
  const tick = () => {
    const box = document.querySelector('[data-testid="stAppScrollToBottomContainer"]');
    if (!box) { seen = -1; return; }
    if (!box.__noJump) {
      box.__noJump = true;
      Object.defineProperty(box, "scrollTop", {
        configurable: true,
        get() { return desc.get.call(this); },
        set(v) { if (v <= desc.get.call(this)) desc.set.call(this, v); },
      });
    }
    const qs = box.querySelectorAll('[data-testid="stChatMessage"]:has(.ask-q)');
    if (box !== lastBox) { lastBox = box; seen = qs.length; return; }
    if (qs.length > seen && qs.length) {
      qs[qs.length - 1].scrollIntoView({ block: "start", behavior: "smooth" });
    }
    seen = qs.length;
  };
  setInterval(tick, 150);
})();
</script>
"""
st.html(SCROLL_JS, unsafe_allow_javascript=True)


# WHY THERE IS NO PAGE HEADER HERE ANY MORE
# -----------------------------------------
# There were two of them, fighting. A left-aligned `st.title("Ask AI")` with a
# three-line description and a row of pills sat at the top, and then a centred
# "What can I help you with?" sat below it — two headers, two alignments, one
# screen. Arvind: *"the placement of Ask AI and its description at the top left
# doesn't look right — even though the new person should know what it does."*
#
# Both halves of that are true, so the description was not deleted, it was
# MOVED: on an empty thread it belongs to the centred block, where a reader is
# already looking, and once a conversation exists the page identifies itself
# with one slim line instead. The nav has said "Ask AI" the whole time.
IDENTITY = ("An AI research analyst grounded in this study: its <b>1,018 analysed "
            "posts</b> and every finding built from them. It cites every claim and "
            "says when the data can't answer.")

status, detail = db.db_status()
if status != "ok":
    (st.error if status in ("missing", "unreadable") else st.info)(detail)
    st.stop()

api_key, key_source = _find_api_key()
if not api_key:
    st.warning(
        "**The analyst is not configured on this deployment.** It needs an "
        "OpenAI key. Every step of the study reads from the frozen data and "
        "works normally.")
    st.caption(
        f"Diagnostics: {_secrets_seen()} "
        "The key must be a top-level line in **Manage app → Settings → "
        "Secrets**, exactly `OPENAI_API_KEY = \"sk-...\"`, with no section "
        "heading above it. If it is already there, the container is still "
        "running the old process — use **Manage app → Reboot app**, which is "
        "the usual cause when the secret looks right.")
    st.stop()

thread = _active()

# ------------------------------------------------------------- the sidebar
with st.sidebar:
    st.html(f"<div style='margin-top:.4rem;padding-top:.7rem;border-top:1px solid "
            f"{HAIR}'></div>")
    if st.button("✚  New chat", width="stretch", key="newchat"):
        _new_thread()
        st.rerun()

    order = [t for t in st.session_state["order"] if t in _threads()]
    started = [t for t in order if _threads()[t]["messages"]]
    if started:
        st.html(f"<div style='font-size:.66rem;font-weight:800;letter-spacing:.14em;"
                f"color:{MUTED};margin:.9rem 0 .3rem'>THIS SESSION</div>")
        for tid in started:
            t = _threads()[tid]
            current = tid == thread["id"]
            if st.button(("▸ " if current else "  ") + t["title"],
                         key=f"th{tid}", width="stretch",
                         type="secondary", disabled=current):
                st.session_state["active"] = tid
                st.rerun()
        st.html(f"<div style='font-size:.7rem;color:{MUTED};line-height:1.45;"
                f"margin-top:.5rem'>Chats live in this browser tab only — the URL "
                f"is public, so nothing is stored on the server.</div>")

    session_n, _ = A.quota_state()
    st.html(f"<div style='font-size:.7rem;color:{MUTED};line-height:1.45;"
            f"margin-top:.8rem'>{A.SESSION_QUESTION_CAP - session_n} questions "
            f"left this session · a public URL on a personal API budget.</div>")

# ------------------------------------------------------------- transcript
# One slim line of identity above a conversation, where a page header used to
# be a title, a paragraph and a row of pills. A reader mid-conversation needs
# to know what is answering them and on what basis; they do not need it in
# 2rem type.
# Known here, before anything is drawn, so the first answer's run draws the
# same header the finished transcript will. Without it the header appeared
# only after the closing rerun and shoved the whole answer down a line —
# the "jerk" at the end of a first answer.
_in_flight_early = bool(st.session_state.get("pending")
                        or st.session_state.get("ask_first"))
if thread["messages"] or _in_flight_early:
    st.html(f"<div style='display:flex;flex-wrap:wrap;align-items:baseline;"
            f"gap:.5rem;border-bottom:1px solid {HAIR};padding-bottom:.55rem;"
            f"margin:0 0 1.1rem'>"
            f"<span style='font-size:.68rem;font-weight:800;letter-spacing:.18em;"
            f"color:{MUTED}'>ASK AI</span>"
            f"<span style='font-size:.78rem;color:{MUTED};line-height:1.5'>"
            f"grounded in this study: <b>1,018</b> analysed posts and its findings · every claim cited"
            f"</span></div>")

_last_answer = max((i for i, m in enumerate(thread["messages"])
                    if m["role"] == "assistant"), default=-1)
for _i, msg in enumerate(thread["messages"]):
    with st.chat_message(msg["role"], avatar=AVATAR[msg["role"]]):
        if msg["role"] == "user":
            st.html(QUESTION_MARK)
            st.markdown(msg["content"])
            continue
        st.html(ANSWER_MARK)
        # Mirrors the live turn's (by then emptied) status slot, so the element
        # tree is identical before and after the closing rerun and Streamlit
        # updates the answer in place instead of rebuilding it.
        st.empty()
        if msg.get("restated"):
            st.html(f"<div style='color:{MUTED};font-size:.78rem;"
                    f"margin-bottom:.4rem'>Understood as: {msg['restated']}</div>")
        _body, _next_q = split_follow_up(msg["content"])
        st.markdown(present_answer(_body), unsafe_allow_html=True)
        if "Interpretation:" in (msg["content"] or ""):
            st.html(ANSWER_KEY)
        if missing_caveat(msg.get("problems")):
            st.html(CAVEAT_LINE)
        if _i == _last_answer:
            follow_up_button(_next_q, key=f"next_{_i}",
                             disabled=bool(st.session_state.get("pending")
                                           or st.session_state.get("ask_more")))
        render_reasoning(msg.get("reasoning"))
        render_references(msg.get("refs") or [])
        flagged = evidence_problems(msg.get("problems"))
        if flagged:
            st.warning(VERIFY_WARNING + "\n\n"
                       + "\n".join(f"- {x}" for x in flagged[:5]), icon="⚠️")
        if msg.get("foot"):
            st.caption(msg["foot"])

# --------------------------------------------------- the empty-thread state
# An empty chat page is the one screen a first-time reader always sees, and it
# used to be a heading, a paragraph and six wide buttons with the input pinned
# far below at the bottom of the window. The shape everyone already knows puts
# the invitation and the box together, in the middle, with quiet prompts under
# it — so that is the shape.
#
# `st.chat_input` pins itself to the bottom of the window at page level and
# renders INLINE inside a container (checked in the DOM, not assumed), which is
# what lets the same widget be the centrepiece here and the ordinary bottom bar
# once a conversation exists.
# THE TURN THAT ANSWERS THE FIRST QUESTION MUST NOT RENDER THIS.
# `thread["messages"]` is still empty at this point on that run — the question
# is appended below — so the naive test drew the hero, the input and the six
# chips ABOVE the exchange, and the first answer a new reader ever sees arrived
# underneath "What can I help you with?". A submitted chat_input publishes its
# value into `session_state[key]` BEFORE the script body runs (checked, not
# assumed), so the page can know a turn is in flight before it decides what to
# draw.
pending_q = st.session_state.get("pending")
inline_q = st.session_state.get("ask_first")
follow_q = st.session_state.get("ask_more")
in_flight = bool(pending_q or inline_q or follow_q)

typed = None
if thread["messages"] or in_flight:
    # THE BAR IS ALWAYS THERE ONCE A CONVERSATION EXISTS — DISABLED WHILE AN
    # ANSWER IS BEING WRITTEN. It used to be left out of the turn that answers
    # a first question and drawn only by the closing rerun; a bottom-pinned
    # chat_input makes Streamlit add bottom padding to the page, so the page
    # shifted the moment the answer finished. Drawing it from the start keeps
    # the layout still. Disabled, because typing mid-answer starts a rerun
    # that kills the answer being written. The submitted text is read from
    # session state (published before the script runs), not from the widget.
    typed = inline_q or follow_q
    st.chat_input("Ask a follow-up…", key="ask_more", disabled=in_flight)
else:
    st.html("<div style='height:6vh'></div>")
    _, mid, _ = st.columns([1, 8, 1])
    with mid:
        st.html(
            f"<div style='text-align:center;margin:0 0 1.1rem'>"
            f"<div style='font-size:.68rem;font-weight:800;letter-spacing:.18em;"
            f"color:{MUTED}'>ASK AI</div>"
            f"<div style='font-size:1.9rem;font-weight:750;line-height:1.25;"
            f"margin-top:.3rem'>What can I help you with?</div>"
            f"<div style='color:{MUTED};font-size:.9rem;line-height:1.55;"
            f"margin:.5rem auto 0;max-width:56ch'>{IDENTITY} Answers take "
            f"{TYPICAL_SECONDS}.</div></div>")
        with st.container():
            st.chat_input("Ask anything about the corpus…", key="ask_first")
        st.html(f"<div style='color:{MUTED};font-size:.76rem;text-align:center;"
                f"margin:.9rem 0 .3rem'>or start with one of these</div>")
        rows = (SUGGESTED[:3], SUGGESTED[3:])
        for row in rows:
            for col, (chip, q) in zip(st.columns(len(row)), row):
                if col.button(chip, key=f"sugg{q[:18]}"):
                    st.session_state["pending"] = q
                    st.rerun()

question = typed or st.session_state.pop("pending", None)

# ------------------------------------------------------------ a new answer
if question:
    reject = A.screen(question)                  # EC-CHAT-7, before any cost
    blocked = A.quota_blocked()                  # EC-OPS-3
    if reject or blocked:
        # A refusal is a turn like any other and belongs in the thread. It used
        # to be drawn and then forgotten: the next rerun found an empty thread,
        # put the hero back, and the reader's question and the reason it was
        # declined both vanished — which reads as the page having crashed.
        thread["messages"].append({"role": "user", "content": question})
        thread["messages"].append({"role": "assistant",
                                   "content": str(reject or blocked),
                                   "restated": "", "refs": [], "problems": [],
                                   "foot": ""})
        if thread["title"] == "New chat":
            thread["title"] = _title_from(question)
        st.rerun()

    thread["messages"].append({"role": "user", "content": question})
    if thread["title"] == "New chat":
        thread["title"] = _title_from(question)

    with st.chat_message("user", avatar=AVATAR["user"]):
        st.html(QUESTION_MARK)
        st.markdown(question)

    from openai import OpenAI
    # 60 s per request, with the SDK's default two retries. Normal calls finish
    # in 5-15 s; on 2026-12-15 one request hung and, at the old 180 s timeout,
    # the visitor waited 193 s before the retry answered in ~13 s.
    client = OpenAI(api_key=api_key, timeout=60.0, max_retries=2)
    con = db.connection()

    # Only the turns before this one, and only what a follow-up needs: the
    # question and what was answered.
    history = [{"question": m["content"]} if m["role"] == "user"
               else {"answer": m["content"]}
               for m in thread["messages"][:-1]]
    paired, pending_q = [], None
    for h in history:
        if "question" in h:
            pending_q = h["question"]
        elif pending_q is not None:
            paired.append({"question": pending_q, "answer": h["answer"]})
            pending_q = None

    with st.chat_message("assistant", avatar=AVATAR["assistant"]):
        st.html(ANSWER_MARK)
        # A named stage and a stated expectation, not an anonymous spinner. The
        # wait is ~5s of planning and retrieval before the first token, and
        # silence for five seconds is the thing a first-time reader reads as a
        # broken page. `st.status` keeps the label visible and swaps it as the
        # work moves on, so the page is always saying what it is doing.
        # In a slot, so it can be removed once the answer is in: the finished
        # transcript has no status box, and leaving one here made the page
        # jump up by its height on the closing rerun.
        stage_slot = st.empty()
        stage = stage_slot.status(f"Reading your question and pulling the evidence · "
                                  f"usually {TYPICAL_SECONDS} in total", expanded=False)
        answer, stream = A.converse(client, con, question, history=paired)
        A.record_question()
        stage.update(label="Writing the answer…", state="running")

        if answer.error and stream is None:
            stage.update(label="Could not reach the model", state="error")
            st.error(f"{answer.error}\n\nNothing was charged for a failed call. "
                     "Try again, or ask a different question.")
            st.stop()

        if answer.restated:
            st.html(f"<div style='color:{MUTED};font-size:.78rem;"
                    f"margin-bottom:.4rem'>Understood as: {answer.restated}</div>")

        # Streamed by hand rather than with `st.write_stream` so the citation
        # machinery never reaches the screen: `[[analysis_code_prevalence|C1]]`
        # arriving one character at a time is the exact clutter this page was
        # rebuilt to remove.
        holder = st.empty()
        acc = ""
        for delta in stream():
            acc += delta
            visible = _hide_open_marks(_PARTIAL_CITE.sub("", acc))
            holder.markdown(
                present_answer(number_citations(
                    A.own_paragraph_for_interpretation(visible))[0]) + " ▌",
                unsafe_allow_html=True)
        rendered, refs = number_citations(A.own_paragraph_for_interpretation(acc))
        _body, _next_q = split_follow_up(rendered)
        holder.markdown(present_answer(_body), unsafe_allow_html=True)
        if "Interpretation:" in rendered:
            st.html(ANSWER_KEY)
        stage_slot.empty()
        if missing_caveat(answer.report.problems() if answer.report else []):
            st.html(CAVEAT_LINE)
        follow_up_button(_next_q, key="next_live", disabled=True)

        reasoning = RSN.summarise(answer)
        render_reasoning(reasoning)
        resolved = resolve_references(refs, answer, con)
        render_references(resolved)

        problems = (answer.report.problems()[:5]
                    if answer.report and not answer.verified else [])
        flagged = evidence_problems(problems)
        if flagged:
            st.warning(VERIFY_WARNING + "\n\n"
                       + "\n".join(f"- {x}" for x in flagged), icon="⚠️")

        foot = (f"{answer.seconds:.0f}s · ${answer.cost_usd:.3f} · "
                f"{len(answer.rows)} analysis rows and {len(answer.records)} "
                f"records read")
        if answer.slow:
            foot += " · slower than usual: the model was slow to respond"
            if answer.plan_seconds > A.PLANNER_TIMEOUT:
                foot += ", so the request was retried"
        st.caption(foot)

    thread["messages"].append({
        "role": "assistant", "content": rendered, "restated": answer.restated,
        "refs": resolved, "problems": problems, "foot": foot,
        "reasoning": reasoning,
    })
    # The sidebar is drawn BEFORE this block runs, so on the turn that creates a
    # thread the chat list has not seen it yet — the thread stayed invisible
    # until some unrelated interaction redrew the page. Rerunning hands the
    # finished turn to the transcript renderer above, which is what every later
    # rerun would use anyway, so this also makes the two paths identical rather
    # than merely similar.
    st.rerun()
