"""Ask — the research analyst.

WHAT THIS PAGE HAS TO MAKE VISIBLE
----------------------------------
Three things, none of which are the answer text:

1. **What the question was understood to be.** A misread question answered
   confidently is the worst failure this engine can produce, because nothing
   about the output looks wrong. The restatement is printed ABOVE the answer,
   where it can still be caught (AR-6).

2. **Whether the engine answered, half-answered, or declined** — and that this
   was decided by code before any writing happened, not by the model's mood.
   The three routes are the distinguishing feature (FR-4.3); hiding them would
   throw away the thing worth showing.

3. **Where every claim came from.** Citations are rendered as numbered
   references rather than left inline: `[[analysis_code_prevalence|C1]]` in the
   middle of a sentence is machinery, and a reader who has to step over it
   stops reading. Numbered markers keep the prose readable and put the row and
   the source link one click away (AC-2).

The verification banner is shown only when verification did NOT fully pass.
A green tick on every answer trains a reader to ignore it; a banner that
appears rarely means something when it does.
"""

import html
import re

import streamlit as st

from lib import analyst as A
from lib import db, nav, retrieval as R, story as S, verify as V

# The canonical ten (FR-4.4), in the reader's words rather than the codebook's.
SUGGESTED = [
    "What stops people from buying the things they have saved?",
    "Why do people save items to a wishlist in the first place?",
    "How much does fit and size uncertainty matter compared with price?",
    "What do people go looking for outside the app before they buy?",
    "Are people who wishlist actually intending to buy, or just bookmarking?",
    "Do different kinds of shoppers get stuck in different ways?",
]

ROUTE_LABEL = {
    "FULL":    ("✅ Answered from the corpus",
                "Everything this question needed was found in the analysed data."),
    "PARTIAL": ("⚠️ Partly answerable",
                "Some of what this question needs is in the corpus and some is not. "
                "The answer says which is which."),
    "NONE":    ("⛔ Outside this corpus",
                "This question needs data this engine does not hold. It declines "
                "rather than assembling a plausible-looking answer from adjacent "
                "records."),
}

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


def number_citations(text: str) -> tuple[str, list[dict]]:
    """Replace `[[table|key]]` with `[n]`, returning the reference list.

    Numbering follows first appearance, the way a paper does, so a reader
    scanning down the references meets them in the order the argument used
    them.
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
        return "a record in the Data Bank"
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


def render_references(refs: list[dict], answer: "A.Answer") -> None:
    if not refs:
        return
    by_record = {r.get("record_id"): r for r in answer.records}
    rows = {(r["_cite"]["table"], str(r["_cite"]["key"])): r
            for r in answer.rows if r.get("_cite")}

    st.markdown("##### Where this came from")
    st.caption("Every numbered claim above, traced to the row or the record it "
               "rests on. Record links open the original public post.")
    for ref in refs:
        label = TABLE_LABEL.get(ref["table"], ref["table"])
        if ref["table"] == "record":
            rec = by_record.get(ref["key"])
            if rec is None:
                st.markdown(f"**[{ref['n']}]** {label} — record not in this answer's evidence")
                continue
            src = rec.get("source", "")
            url = rec.get("source_url") or ""
            span = rec.get("_span") or ""
            codes = ", ".join(S.name(c) for c in (rec.get("_codes") or []) if c)
            head = f"**[{ref['n']}]** {src}"
            if codes:
                head += f" · coded as {codes}"
            st.markdown(head + (f" · [open the original]({url})" if url else ""))
            body = span or (rec.get("text_raw") or "")[:300]
            st.markdown(f"> {html.escape(body)[:400]}")
        else:
            st.markdown(f"**[{ref['n']}]** {label} — {_describe_key(ref['table'], ref['key'])}")
            row = rows.get((ref["table"], ref["key"]))
            if row:
                shown = {k: v for k, v in row.items()
                         if not str(k).startswith("_") and k != "run_id" and v is not None}
                st.caption(" · ".join(f"{k} {v}" for k, v in list(shown.items())[:9]))


# ---------------------------------------------------------------------------

MUTED = "#8a8a8a"
HAIR = "rgba(128,128,128,.28)"
OK_C, WARN_C, BAD_C = "#009E73", "#E69F00", "#D55E00"

st.title("Ask the analyst")
st.html(f"<div style='color:{MUTED};font-size:1.02rem;margin:-.5rem 0 .4rem;"
        f"max-width:74ch;line-height:1.55'>Ask anything about why people do not buy "
        f"what they save. Answers come only from the analysed corpus — with counts, "
        f"quotes, the evidence against, and a plain statement of what the data cannot "
        f"show.</div>")

# ------------------------------------------------------------ how it answers
# This was five numbered sentences inside a collapsed expander, which is where
# the rest of the app stopped putting its method. The split that matters -- two
# steps use a model, three are ordinary code -- is what makes the guarantees
# guarantees rather than instructions, and it is drawn rather than asserted.
st.html(nav.anchor("how-it-answers"))
PIPELINE = [
    ("Read the question", "and decide what evidence would settle it, including the "
     "questions you did not ask", "model"),
    ("Retrieve", "counted results, verbatim records, evidence <b>against</b> the "
     "emerging answer, the method's known biases, published research", "code"),
    ("Check it is enough", "two lists compared — so refusing is a mechanical outcome, "
     "not a judgement call", "code"),
    ("Write", "under a fixed contract: counts with denominators, quotes, "
     "counter-evidence, confidence, limitations", "model"),
    ("Verify", "every number matched to a retrieved row and every quote to a record, "
     "<b>after</b> writing. Untraceable numbers are rejected and it rewrites", "code"),
]
TONE = {"model": ("#CC79A7", "language model"), "code": ("#0072B2", "ordinary code")}
cards = []
for i, (title, line, kind) in enumerate(PIPELINE, 1):
    colour, kindlabel = TONE[kind]
    cards.append(
        f"<div style='flex:1;min-width:158px;border-top:4px solid {colour};"
        f"padding:.55rem .5rem .1rem 0'>"
        f"<div style='font-size:.62rem;letter-spacing:.1em;color:{colour};"
        f"font-weight:700'>{i} · {kindlabel.upper()}</div>"
        f"<div style='font-weight:700;font-size:.95rem;margin:.15rem 0 .25rem'>{title}</div>"
        f"<div style='font-size:.78rem;color:{MUTED};line-height:1.4'>{line}</div></div>")
arrow = (f"<div style='align-self:center;color:{MUTED};font-size:1.3rem;"
         f"padding:0 .25rem'>&rsaquo;</div>")
st.html("<div style='display:flex;flex-wrap:wrap;gap:.25rem;margin:.9rem 0 .3rem'>"
        + arrow.join(cards) + "</div>")
st.html(f"<div style='color:{MUTED};font-size:.82rem;line-height:1.5;max-width:80ch'>"
        f"Three of the five are ordinary code. That is the point: whether an answer is "
        f"given at all, and whether its numbers survive checking, is decided by "
        f"program logic rather than by the model's willingness to oblige.</div>")

# The three routes, stated before any answer arrives rather than discovered
# when one does. Declining is the feature most worth advertising.
st.html("<div style='display:flex;flex-wrap:wrap;gap:.5rem;margin:1rem 0 .2rem'>"
        + "".join(
            f"<div style='flex:1;min-width:210px;border:1px solid {HAIR};"
            f"border-left:4px solid {c};border-radius:7px;padding:.6rem .8rem'>"
            f"<div style='font-weight:700;font-size:.88rem'>{t}</div>"
            f"<div style='font-size:.79rem;color:{MUTED};line-height:1.4;"
            f"margin-top:.2rem'>{d}</div></div>"
            for c, t, d in (
                (OK_C, "✅ Answered",
                 "everything the question needed was in the analysed data"),
                (WARN_C, "⚠️ Partly answerable",
                 "some of it is in the corpus and some is not — the answer says which"),
                (BAD_C, "⛔ Outside this corpus",
                 "it declines rather than assembling something plausible from adjacent "
                 "records")))
        + "</div>")
st.html(f"<div style='color:{MUTED};font-size:.82rem;line-height:1.5;max-width:80ch;"
        f"margin-top:.35rem'>Which route a question takes is decided <b>before</b> any "
        f"writing happens. Shares here are shares of <b>discussion</b> — never drop-off "
        f"or conversion rates, because the engine has no user-level data at all.</div>")

status, detail = db.db_status()
if status != "ok":
    (st.error if status in ("missing", "unreadable") else st.info)(detail)
    st.stop()

# EC-OPS-4 / S4-OPS-4: a missing key degrades to a message, never a stack trace.
# The rest of the app is read-only and must stay fully usable without one.
#
# WHY THIS IS TOLERANT AND WHY IT DIAGNOSES ITSELF
# ------------------------------------------------
# The first attempt read exactly one spelling, `OPENAI_API_KEY` at the top
# level, and said only "not set here" when it missed. The key WAS added to the
# deployment and the page still said that, which left nothing to act on: a
# reader cannot tell a key entered under a section from a key not entered at
# all from a container that has not restarted. Those have different fixes.
#
# So it accepts the spellings a person actually types — mirroring the alias
# handling `pipeline/common/env.py` already does for `.env` — and when it still
# finds nothing it reports WHAT IT CAN SEE. Names only, never values: enough to
# tell the three cases apart, and nothing that would matter if read by a
# stranger on a public URL.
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


api_key, key_source = _find_api_key()
if not api_key:
    st.warning(
        "**The analyst is not configured on this deployment.** It needs an "
        "OpenAI key. Everything else — the Data Bank, the Analysis and the "
        "Insights — reads from the frozen artifacts and works normally.")
    st.caption(
        f"Diagnostics: {_secrets_seen()} "
        "The key must be a top-level line in **Manage app → Settings → "
        "Secrets**, exactly `OPENAI_API_KEY = \"sk-...\"`, with no section "
        "heading above it. If it is already there, the container is still "
        "running the old process — use **Manage app → Reboot app**, which is "
        "the usual cause when the secret looks right.")
    st.stop()

st.html(nav.anchor("ask-it"))
st.html(f"<div style='margin:2rem 0 .3rem'><div style='height:1px;background:{HAIR}'>"
        f"</div><div style='font-size:1.3rem;font-weight:750;margin-top:1rem'>"
        f"Ask it something</div></div>")

session_n, day_n = A.quota_state()
st.html(f"<div style='color:{MUTED};font-size:.82rem;line-height:1.5'>"
        f"{A.SESSION_QUESTION_CAP - session_n} questions left this session — a public "
        f"URL on a personal API budget, so the engine is rate-limited.</div>")

if "chat" not in st.session_state:
    st.session_state["chat"] = []

if not st.session_state["chat"]:
    st.html("<div style='font-weight:700;margin:.8rem 0 .2rem'>Try one of these</div>")
    cols = st.columns(2)
    for i, q in enumerate(SUGGESTED):
        if cols[i % 2].button(q, key=f"sugg{i}", width="stretch"):
            st.session_state["pending"] = q
            st.rerun()

for turn in st.session_state["chat"]:
    with st.chat_message("user"):
        st.markdown(turn["question"])
    with st.chat_message("assistant"):
        st.markdown(turn["rendered"], unsafe_allow_html=True)

typed = st.chat_input("Ask about the corpus…")
question = typed or st.session_state.pop("pending", None)

if question:
    with st.chat_message("user"):
        st.markdown(question)

    reject = A.screen(question)                      # EC-CHAT-7, before any cost
    blocked = A.quota_blocked()                      # EC-OPS-3
    if reject or blocked:
        with st.chat_message("assistant"):
            st.info(reject or blocked)
        st.stop()

    from openai import OpenAI
    client = OpenAI(api_key=api_key, timeout=180.0)
    con = db.connection()

    with st.chat_message("assistant"):
        with st.spinner("Planning the question, retrieving, checking the answer…"):
            history = [{"question": t["question"], "restated": t.get("restated", "")}
                       for t in st.session_state["chat"][-A.HISTORY_TURNS:]]
            answer = A.ask(client, con, question, history=history)
        A.record_question()

        if answer.error:
            st.error(f"{answer.error}\n\nNothing was charged for a failed call. "
                     "Try again, or ask a different question.")
            st.stop()

        # The restatement leads. A misread question is visible here or nowhere.
        st.markdown(f"**Understood as:** {answer.restated}")
        label, blurb = ROUTE_LABEL.get(answer.route, (answer.route, ""))
        st.caption(f"{label} — {blurb}")

        if not answer.verified:
            st.warning(
                "**Some of this answer could not be fully verified.** The "
                "engine checks every number against the rows it retrieved and "
                "every quote against the records it read; the items below did "
                "not match, and the answer is shown anyway rather than "
                "silently dropped. Treat the flagged parts as unconfirmed.\n\n"
                + "\n".join(f"- {p}" for p in (answer.report.problems()[:6]
                                               if answer.report else [])))

        rendered, refs = number_citations(answer.text)
        st.markdown(rendered, unsafe_allow_html=True)

        with st.expander(f"Evidence — {len(refs)} references", expanded=False):
            render_references(refs, answer)

        if answer.verdict and answer.verdict.caveats:
            st.caption("Too thin to rank: " + "; ".join(answer.verdict.caveats))
        st.caption(f"Two model calls · ${answer.cost_usd:.3f} · "
                   f"{answer.seconds:.0f}s · {len(answer.rows)} analysis rows and "
                   f"{len(answer.records)} records read"
                   + (" · rewritten once after verification"
                      if answer.regenerated else ""))

    st.session_state["chat"].append({
        "question": question, "restated": answer.restated,
        "rendered": (f"**Understood as:** {answer.restated}\n\n"
                     + number_citations(answer.text)[0]),
    })
