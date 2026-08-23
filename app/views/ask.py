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
"""

import html
import re
import time
import uuid

import streamlit as st

from lib import analyst as A
from lib import db, nav, story as S, verify as V

MUTED = "#8a8a8a"
HAIR = "rgba(128,128,128,.28)"
ACCENT = "#0072B2"          # the app's default series colour, Okabe-Ito
WARN = "#E69F00"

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
/* the question: a quiet accented line, not a card competing with the answer */
[data-testid="stChatMessage"]:has(.ask-q) {{
  background: transparent;
  border: none;
  border-left: 3px solid {ACCENT};
  border-radius: 0;
  padding: .1rem 0 .1rem .9rem;
  margin: 1.6rem 0 .1rem;
}}
[data-testid="stChatMessage"]:has(.ask-q) > div:first-child {{ display: none; }}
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
  font-size: 1.06rem; font-weight: 650; line-height: 1.45; margin-bottom: 0;
}}
/* suggestions read as cards you pick, not as controls you operate */
.stButton button {{
  text-align: left;
  justify-content: flex-start;
  white-space: normal;
  line-height: 1.4;
  min-height: 3.6rem;
  padding: .7rem .9rem;
  border-radius: 11px;
  border: 1px solid {HAIR};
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
[data-testid="stChatInput"] {{ border-radius: 12px; }}
</style>
"""

# The canonical ten (FR-4.4), in the reader's words rather than the codebook's.
SUGGESTED = [
    "What stops people from buying the things they have saved?",
    "How much does fit and size uncertainty matter compared with price?",
    "Are people who wishlist actually intending to buy, or just bookmarking?",
    "What do people go looking for outside the app before they buy?",
    "Do different kinds of shoppers get stuck in different ways?",
    "What should we build first, and what would prove it wrong?",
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

# The engine gets the same face it wears in the nav; the reader keeps
# Streamlit's default. An avatar is the cheapest way to tell two voices apart
# on a long page, and it survives any theme.
AVATAR = {"user": None, "assistant": "🔎"}

# Zero-height, invisible, and the only thing the stylesheet needs in order to
# tell a question from an answer. See the note above CSS for why this is not
# done with Streamlit's own class names.
QUESTION_MARK = "<span class='ask-q' style='display:none'></span>"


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


def resolve_references(refs: list[dict], answer) -> list[dict]:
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
                item["row"] = " · ".join(f"{k} {v}"
                                         for k, v in list(shown.items())[:9])
        out.append(item)
    return out


def render_references(resolved: list[dict]) -> None:
    if not resolved:
        return
    with st.expander(f"Where this came from — {len(resolved)} references"):
        st.caption("Every numbered claim above, traced to the row or the record "
                   "it rests on. Record links open the original public post.")
        for item in resolved:
            if item["kind"] == "record":
                head = f"**[{item['n']}]** {item.get('source', '')}"
                if item.get("codes"):
                    head += f" · coded as {item['codes']}"
                if item.get("url"):
                    head += f" · [open the original]({item['url']})"
                st.markdown(head)
                if item.get("quote"):
                    st.markdown(f"> {item['quote']}")
                elif item.get("detail"):
                    st.caption(item["detail"])
            else:
                st.markdown(f"**[{item['n']}]** {item['label']} — "
                            f"{item.get('detail', '')}")
                if item.get("row"):
                    st.caption(item["row"])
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

st.title("Ask AI")
st.html(f"<div style='color:{MUTED};font-size:1rem;margin:-.5rem 0 .2rem;"
        f"max-width:70ch;line-height:1.55'>A conversation with this project's "
        f"corpus. Ask in your own words — it answers from the analysed records, "
        f"cites every claim, and says so plainly when the data cannot answer.</div>")


def _pill(text: str, dot: str = "") -> str:
    """One fact about what this page is, small enough to read at a glance.

    Three stacked muted paragraphs used to sit here — a description, a
    limitation and a caveat — and a reader skipped all three. The standing
    caveat is the one with a coloured dot, because it is the one that changes
    how every answer on this page should be read.
    """
    mark = (f"<span style='display:inline-block;width:.45rem;height:.45rem;"
            f"border-radius:50%;background:{dot};margin-right:.4rem;"
            f"vertical-align:middle'></span>" if dot else "")
    return (f"<span style='display:inline-block;font-size:.75rem;line-height:1.4;"
            f"color:{MUTED};border:1px solid {HAIR};border-radius:999px;"
            f"padding:.2rem .65rem;margin:.3rem .35rem 0 0'>{mark}{text}</span>")


st.html("<div style='margin:.7rem 0 .3rem'>"
        + _pill("<b>1,018</b> analysed records")
        + _pill("every claim cited, back to a row or a record")
        + _pill("shares of <b>discussion</b> — never drop-off or conversion", WARN)
        + "</div>")

status, detail = db.db_status()
if status != "ok":
    (st.error if status in ("missing", "unreadable") else st.info)(detail)
    st.stop()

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
for msg in thread["messages"]:
    with st.chat_message(msg["role"], avatar=AVATAR[msg["role"]]):
        if msg["role"] == "user":
            st.html(QUESTION_MARK)
            st.markdown(msg["content"])
            continue
        if msg.get("restated"):
            st.html(f"<div style='color:{MUTED};font-size:.78rem;"
                    f"margin-bottom:.4rem'>Understood as: {msg['restated']}</div>")
        st.markdown(msg["content"], unsafe_allow_html=True)
        render_references(msg.get("refs") or [])
        if msg.get("problems"):
            st.warning(
                "**Some of this could not be fully verified.** The engine checks "
                "every number against the rows it retrieved and every quote "
                "against the records it read; these did not match, and the answer "
                "is shown anyway rather than silently dropped.\n\n"
                + "\n".join(f"- {x}" for x in msg["problems"][:5]), icon="⚠️")
        if msg.get("foot"):
            st.caption(msg["foot"])

# --------------------------------------------------- the empty-thread state
if not thread["messages"]:
    st.html(
        f"<div style='margin:1.8rem 0 .5rem'>"
        f"<div style='font-size:1.08rem;font-weight:700'>Start anywhere</div>"
        f"<div style='color:{MUTED};font-size:.88rem;line-height:1.5;max-width:66ch;"
        f"margin-top:.15rem'>These six are the questions the engine was graded on, "
        f"so they are the ones with a known-good answer. Anything else is fair game "
        f"— and where the corpus cannot answer, it will tell you that rather than "
        f"improvise.</div></div>")
    cols = st.columns(2)
    for i, q in enumerate(SUGGESTED):
        if cols[i % 2].button(q, key=f"sugg{i}", width="stretch"):
            st.session_state["pending"] = q
            st.rerun()

typed = st.chat_input("Ask about the corpus…")
question = typed or st.session_state.pop("pending", None)

# ------------------------------------------------------------ a new answer
if question:
    reject = A.screen(question)                  # EC-CHAT-7, before any cost
    blocked = A.quota_blocked()                  # EC-OPS-3
    if reject or blocked:
        with st.chat_message("user", avatar=AVATAR["user"]):
            st.html(QUESTION_MARK)
            st.markdown(question)
        with st.chat_message("assistant", avatar=AVATAR["assistant"]):
            st.info(reject or blocked)
        st.stop()

    thread["messages"].append({"role": "user", "content": question})
    if thread["title"] == "New chat":
        thread["title"] = _title_from(question)

    with st.chat_message("user", avatar=AVATAR["user"]):
        st.html(QUESTION_MARK)
        st.markdown(question)

    from openai import OpenAI
    client = OpenAI(api_key=api_key, timeout=180.0)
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
        with st.spinner("Reading the question and pulling the evidence…"):
            answer, stream = A.converse(client, con, question, history=paired)
        A.record_question()

        if answer.error and stream is None:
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
            visible = _PARTIAL_CITE.sub("", acc)
            holder.markdown(number_citations(visible)[0] + " ▌",
                            unsafe_allow_html=True)
        rendered, refs = number_citations(acc)
        holder.markdown(rendered, unsafe_allow_html=True)

        resolved = resolve_references(refs, answer)
        render_references(resolved)

        problems = (answer.report.problems()[:5]
                    if answer.report and not answer.verified else [])
        if problems:
            st.warning(
                "**Some of this could not be fully verified.** The engine checks "
                "every number against the rows it retrieved and every quote "
                "against the records it read; these did not match, and the answer "
                "is shown anyway rather than silently dropped.\n\n"
                + "\n".join(f"- {x}" for x in problems), icon="⚠️")

        foot = (f"{answer.seconds:.0f}s · ${answer.cost_usd:.3f} · "
                f"{len(answer.rows)} analysis rows and {len(answer.records)} "
                f"records read")
        st.caption(foot)

    thread["messages"].append({
        "role": "assistant", "content": rendered, "restated": answer.restated,
        "refs": resolved, "problems": problems, "foot": foot,
    })
    # The sidebar is drawn BEFORE this block runs, so on the turn that creates a
    # thread the chat list has not seen it yet — the thread stayed invisible
    # until some unrelated interaction redrew the page. Rerunning hands the
    # finished turn to the transcript renderer above, which is what every later
    # rerun would use anyway, so this also makes the two paths identical rather
    # than merely similar.
    st.rerun()
