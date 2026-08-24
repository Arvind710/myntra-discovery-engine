# The app's design language

Written 2026-08-23, after all five pages were rebuilt into one shape. This is
the **vocabulary**, not the narrative — `DECISIONS.md` records why each page
changed; this records what to build with so the next change looks like it
belongs. If you are about to add a page or restyle one, read this first.

---

## 1. The one structural idea

**Every section page is a chain of numbered parts, and each part is a
conclusion with one visual under it.**

```
Title + one-line subtitle
Standing caveat (PROXY_WARNING)
Chain strip        ← all N conclusions in one row, before any scrolling
PART 1  headline conclusion → one visual → one-sentence verdict
PART 2  …
Closing block(s)   ← "Take it to interviews", "If you want to attack this"
```

Rules that hold across all four section pages:

- **Parts are numbered and the number is visible.** A bare heading cannot tell
  a reader where they are in an argument.
- **A part has ONE visual.** Two charts of nearly the same thing is the defect
  that produced the old Insights page.
- **The verdict is a sentence, not a paragraph.** A reader who skims only the
  verdicts must come away with the whole case.
- **No tabs anywhere.** Tabs hide the evidence that makes a conclusion
  credible behind a click most readers never make. This was the single
  correction applied to every page.
- **Prose that states a number is a failure — draw it.** Every substantive
  number on these pages is a chart, a bar, a matrix or a tree.

`Ask AI` is the exception and deliberately so: it is a tool, not an argument,
so it is a chat window with no parts at all.

### The word "step" is spent, and not on the page furniture

These were `STEP 1..5` until 2026-08-23, when a reader pointed out that
Analysis also calls the four things a saved item must survive "steps" — so
*"almost all conversations are about one step"* could mean either, and two
consecutive headings used the word both ways. **"Step" now means one thing
app-wide: one of the four steps of the shopper's journey.** Everything else
gives the word up — page scaffolding is a PART, the five method cards on Home
are MOVES. A heading that names a journey step should also name *which* one
("Almost all the talk is about one of those steps — Deciding on the item")
rather than leaving the reader to infer it.

---

## 2. Colour

**Okabe-Ito, chosen for colour-blind safety** (FR-2.6) and enforced in
`app/lib/charts.py::PALETTE`. Never introduce a colour outside it.

| Token | Value | Used for |
|---|---|---|
| `PALETTE[0]` / `BLUE` | `#0072B2` | default series, Data Bank accent, Stage A |
| `#56B4E9` | light blue | Stage B, Insights "who to build for" |
| `#E69F00` | amber | Stage C, `WARN`, Data Bank step 2 |
| `#009E73` | green | Stage D, `OK` |
| `#CC79A7` | pink | `ACCENT` on Insights, Analysis step 4 |
| `#D55E00` | vermilion | `BAD` — fragility, refusal, disagreement |
| `#8C8C8C` | grey | Stage Z (residual) |
| `#BBBBBB` | grey | **under the n≥30 floor** — shown, never ranked |

Two greys do different jobs and must not be swapped: `#BBBBBB` means *this
number exists but cannot be ranked*; `MUTED` means *this text is secondary*.

**Per-page accent.** Each page picks one accent for its `section()` rules so
the pages are distinguishable at a glance: Data Bank `BLUE`, Analysis per-stage
colour, Insights `ACCENT`, Ask none.

**Stage colours are fixed** in `story.STAGE_COLOUR` and must be identical
everywhere a stage appears — chart, card, tree, chip.

---

## 3. Neutral tokens

Declared at the top of every view. Identical values; duplicated rather than
shared because each page also declares its own accent.

```python
MUTED = "#8a8a8a"                    # all secondary text
HAIR  = "rgba(128,128,128,.28)"      # every border, rule and divider
OK, WARN, BAD = "#009E73", "#E69F00", "#D55E00"
```

Both work unchanged in light and dark, which is why they are set in grey rather
than in a theme colour. **Never hardcode a foreground text colour** — let it
inherit so the viewer's theme decides.

In Plotly, `HAIR` must be rewritten as `rgba(128,128,128,0.35)`: Plotly rejects
bare-dot alpha and 8-digit hex. See §7.

---

## 4. Type scale

There is no CSS framework; sizes are literals in `rem`. These are the ones in
use — reuse them rather than inventing neighbours.

| Size | Weight | Role |
|---|---|---|
| `st.title()` | — | page title, once |
| `1.5rem` | 750 | step heading |
| `1.3rem` | 750 | closing-block heading |
| `1.15rem` | 700 | sub-block heading |
| `1.02rem` | — | page subtitle, verdict text |
| `.95rem` | — | chain-card headline, card body |
| `.93rem` | — | step subtitle (`MUTED`, `max-width:70ch`) |
| `.86–.88rem` | — | body text in cards |
| `.82rem` | — | `note()` — the standard small caption |
| `.76–.79rem` | — | card footers, metadata |
| `.68rem` | 800, `letter-spacing:.16em` | STEP eyebrow |
| `.62–.66rem` | 700–800, `letter-spacing:.1–.14em` | chips, badges, column labels |

**`max-width:70ch`** on any block of prose. Long measure is the single biggest
readability regression available on a wide screen.

---

## 5. The four helpers

Duplicated per view rather than shared, because each tunes its accent. If a
fifth page appears, lift them into `lib/`.

```python
section(num, title, sub="", colour=ACCENT, slug="")   # numbered step header
verdict(text, colour)                                  # 4px left rule, 1.02rem
note(text)                                             # MUTED .82rem, 80ch
heading(text, top="1.4rem")                            # bold sub-block label
nav.anchor(slug)                                       # scroll target
```

`section()` emits: eyebrow `STEP n` in the accent, a 2px rule at `opacity:.3`
filling the row, the title, then the subtitle. `slug` emits `nav.anchor()`
first so the sidebar can jump to it.

**All four take HTML, not Markdown.** Passing `*italics*` or `**bold**` prints
the asterisks. This shipped four times; `test_no_markdown_emphasis_inside_html_helpers`
now walks the AST of every view and fails on it.

---

## 6. Recurring components

**Chain strip** — the whole argument as N cards with `›` between them, above the
fold. Each card: `border-top:4px solid <colour>`, an index in `.64rem` `MUTED`,
a conclusion in `.95rem`, a stat in `.76rem` `MUTED`. `flex` with
`min-width:150px` so it wraps rather than squashing. The arrows are content —
they say *these are steps in sequence*, not parallel features.

**Bordered card** — `1px solid HAIR`, `border-radius:7px`, `padding:.75rem .9rem`.
Add `border-left:4px solid <colour>` to give it a verdict's weight.

**Chip** — `.65rem`, `1px solid HAIR`, `border-radius:3px`, `MUTED`.

**Stat block** — number at `1.4–2rem` weight 750 `line-height:1`, label under it
at `.9rem`, denominator at `.76rem` `MUTED`. **Never put a share in Streamlit's
`delta` slot** — it draws an arrow and asserts a change that never happened.

**Small multiples** — must share ONE explicit row order with labels on the left
chart only (`showticklabels=field == <first>`). Sorting each by its own field
under shared labels is the bug that made Stuck Deciders read as 11.4×.

**The chat page has two states, and only one header** (Ask AI, 2026-08-23).
An empty thread is a single centred column — a `.68rem` letterspaced `ASK AI`
kicker, the question at `1.9rem`, one line saying what the page does, the
input, the prompt chips, then the standing caveat closing the block. A thread
with messages gets one slim identity line above the transcript instead
(`ASK AI · grounded in 1,018 analysed records · …`), rendered BEFORE the loop —
the script runs top to bottom, and a header under the conversation is not a
header. Never both: a left-aligned page title above a centred hero is two
headers fighting, and the eye does not know where to start.

**Question left, answer right** — `width: 76%` / `92%` with `margin: auto`
doing the aligning, both full width below 800px. **Width, not margin**:
Streamlit gives a chat message a full-width block, so a margin cannot narrow it
— it pushes the box out of its own container instead.

**`Interpretation:` always starts its own paragraph.** It is the boundary
between what the rows say and what the analyst reads into them, so it has to be
visible. `analyst.own_paragraph_for_interpretation()` guarantees it at render
time, moving a line break and nothing else.

---

## 7. Streamlit and Plotly traps

All found the hard way; all cost a deploy or a silent wrong render.

- **Raw HTML goes through `st.html()`**, never `st.markdown(unsafe_allow_html=True)`
  — 1.61 strips nested markup and renders an empty box, silently.
- **`st.html()` strips `<svg>` and `<script>`**, keeps `<style>` and `id`.
  Anything vector is a **Plotly figure** (`shapes` + `annotations`), which also
  inherits the viewer's theme. Anything needing JS cannot be done.
- **Never write an HTML tag inside a CSS comment.** `st.html()` sanitises what
  it is given, sees the tag inside `/* … */`, and **silently drops the entire
  `<style>` block** — every rule in it, with no error and no warning. A comment
  reading `left-aligning the <button> alone does nothing` cost the whole Ask AI
  stylesheet once; it was only found by dumping `document.querySelectorAll(
  'style')` in the browser and bisecting rule by rule. Say "the button element".
- **Streamlit puts `margin-bottom: -1rem` on the markdown container inside
  `st.chat_message`.** Invisible under its own 1rem padding; it eats the bottom
  of any tighter box and collapses the message to a sliver with the text hanging
  out below. Zero it before restyling a chat bubble.
- **Style hooks are `data-testid` and the `.stFoo` classes** — `stChatMessage`,
  `stButton`, `stElementContainer`, `stVerticalBlock`, `stSidebar`. The
  `st-emotion-cache-*` classes beside them are build hashes: never select on
  one. Tell a chat question from an answer with a **marker element the view
  renders itself** (`.ask-q` + `:has()`), not with Streamlit's internal classes,
  so an upgrade cannot silently swap the two styles.
- **A selector that matches nothing fails silently**, which makes CSS the
  easiest place in this app to ship a change that does nothing. Check it in the
  browser — `getComputedStyle` on the element you meant to style — before
  calling it done.
- **Plotly colour is stricter than CSS**: no 8-digit hex (`#E69F0022`), no
  bare-dot alpha (`rgba(…,.28)`). Use `rgba(r,g,b,0.14)`. Use `<b>` markup
  rather than `font.weight`.
- **`layer="below"` on any shape you want behind the bars** — Plotly draws
  shapes above traces by default.
- **No `st.dataframe` inside a tab or collapsed container that is not open** —
  column widths measure to zero and stay collapsed. Use a Markdown table.
- **`scroll-margin-top:4.5rem`** on every anchor, or Streamlit's floating header
  covers the element you scrolled to.
- **AppTest cannot see `st.html` at all** — there is no `at.html`. A test
  asserting "the page rendered" must count `title`/`button`, not `markdown`.
- **Cloud does not reload `app/lib/`** — bump the `rebuild-token` line in
  `requirements.txt` on every push.

---

## 8. Navigation

`app/lib/nav.py::PAGES` is the **single source of truth for app structure**:
page, title, icon, url path, and its list of `(slug, label)` sections. Home
renders it as a map, the sidebar renders it as navigation, the views take their
anchor slugs from it. Change a step in one place.

- Sidebar is **pinned above 900px** — collapse control hidden, width fixed at
  `16.5rem`. Below that the normal toggle returns, or it covers the page.
- Sub-links are **same-page fragments only**. Cross-page anchors land
  approximately: the browser applies the fragment before Streamlit finishes
  rendering. There is no fix, because `st.html` strips `<script>`.
- The front door is titled **"How it works"**, not "Home": it carries the five
  moves, what the engine found, and the technique inside each move. It is the
  only page allowed to describe the pipeline; every number on it is still read
  from the same tables the sections read.

---

## 9. Words

- **The plain name leads; the code follows in small type, or not at all.**
  `codebook/plain_language.yaml` holds `voice` (the barrier in the user's own
  words) and `plain` (the mechanism). `lib/story.py` is the only place a view
  gets a label from. Never hardcode one in a view.
- **No internal requirement ids on screen** (`AC-12`, `EC-INS-8`, `T-6`). They
  are an audit trail for the repo and noise on a page.
- **Every metric carries its own explanation** — `story.explain(key)`.
- **Say what a number is NOT before saying what it is**, wherever it is easy to
  misread. This corpus is unusually easy to misread as a funnel.
- **Caveats come from `analysis_method_flags`**, not from prose, so they cannot
  drift from what the analysis did.
- **A callout that states a number must read it from the same row the chart
  reads.** Three numeric overclaims survived review because they were prose
  sitting next to a chart rather than derived from it.
