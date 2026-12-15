"""Page furniture shared by every step of the study.

The app is laid out as the study it is: Overview, five numbered steps, Methods
& limitations, and Ask AI. Every step page opens with the same header —
which step this is, the question it answers, its result in one line, the
method by its standard name — and ends with links to the step before and
after, so a reader who has never seen the project can walk it in order
without the sidebar.

`section`, `verdict`, `note` and `heading` were defined separately, and
identically, at the top of each old page; they live here once.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from lib import nav

MUTED = "#8a8a8a"
HAIR = "rgba(128,128,128,.28)"
OK, WARN, BAD = "#009E73", "#E69F00", "#D55E00"
BLUE = "#0072B2"

VIEWS = Path(__file__).resolve().parents[1] / "views"


def section(kicker: str, title: str, sub: str = "", colour: str = BLUE,
            slug: str = "") -> None:
    """A titled part of a step. `kicker` is its number within the study,
    e.g. "2.3" — the third part of step 2."""
    if slug:
        st.html(nav.anchor(slug))
    st.html(
        f"<div style='margin:2.4rem 0 .5rem'>"
        f"<div style='display:flex;align-items:center;gap:.7rem'>"
        f"<span style='font-size:.68rem;font-weight:800;letter-spacing:.16em;"
        f"color:{colour}'>{kicker}</span>"
        f"<span style='flex:1;height:2px;background:{colour};opacity:.3'></span></div>"
        f"<div style='font-size:1.5rem;font-weight:750;line-height:1.25;"
        f"margin:.4rem 0 .2rem'>{title}</div>"
        + (f"<div style='color:{MUTED};font-size:.93rem;line-height:1.55;"
           f"max-width:70ch'>{sub}</div>" if sub else "")
        + "</div>")


def sectioner(step: int, colour: str = BLUE):
    """`section` for one step page: `section(2, "...")` on step 4 prints 4.2."""
    def _section(num: int, title: str, sub: str = "", colour: str = colour,
                 slug: str = "") -> None:
        section(f"{step}.{num}", title, sub, colour, slug)
    return _section


def verdict(text: str, colour: str) -> None:
    """A part's conclusion, on a coloured rule: skim only these and you have
    the argument."""
    st.html(
        f"<div style='border-left:4px solid {colour};padding:.6rem 0 .6rem .85rem;"
        f"margin:.9rem 0 .2rem;font-size:1.02rem;line-height:1.5'>{text}</div>")


def note(text: str) -> None:
    st.html(f"<div style='color:{MUTED};font-size:.82rem;line-height:1.5;"
            f"margin:.35rem 0 0;max-width:80ch'>{text}</div>")


def heading(text: str, top: str = "1.4rem") -> None:
    st.html(f"<div style='font-weight:700;margin:{top} 0 .1rem'>{text}</div>")


def more(label: str, text: str) -> None:
    """Explanation that a first reader can skip, kept one click away."""
    with st.expander(label):
        note(text)


# ------------------------------------------------------------ the step header
def step_header(step: int, title: str, result: str) -> None:
    """Step N of 5 · question · result · method, then the page title."""
    info = nav.STEPS[step]
    st.html(
        f"<div style='font-size:.7rem;font-weight:800;letter-spacing:.16em;"
        f"color:{BLUE};margin:0 0 .3rem'>STEP {step} OF {len(nav.STEPS)} · "
        f"{info['name'].upper()}</div>")
    st.title(title)
    rows = [("Question", info["question"]), ("Result", result),
            ("Method", info["method"])]
    st.html(
        "<div style='display:grid;grid-template-columns:max-content 1fr;"
        f"gap:.35rem 1rem;margin:.2rem 0 .6rem;max-width:80ch;line-height:1.5;"
        f"border-left:4px solid {BLUE};padding:.5rem 0 .5rem .9rem'>"
        + "".join(f"<div style='color:{MUTED};font-size:.78rem;font-weight:700;"
                  f"letter-spacing:.08em;text-transform:uppercase;padding-top:.15rem'>"
                  f"{k}</div><div>{v}</div>" for k, v in rows)
        + "</div>")


def step_footer(step: int) -> None:
    """Previous / next step, so the study can be read in order."""
    st.html(f"<div style='height:1px;background:{HAIR};margin:2.6rem 0 .8rem'></div>")
    left, _, right = st.columns([2, 1, 2])
    if step - 1 in nav.STEPS:
        p = nav.STEPS[step - 1]
        left.page_link(str(VIEWS / p["file"]), label=f"← Step {step - 1} · {p['name']}")
    else:
        left.page_link(str(VIEWS / "overview.py"), label="← Overview")
    st.html("<style>.st-key-next_step [data-testid='stPageLink']{display:flex;"
            "justify-content:flex-end}</style>")
    box = right.container(key="next_step")
    if step + 1 in nav.STEPS:
        n = nav.STEPS[step + 1]
        box.page_link(str(VIEWS / n["file"]), label=f"Step {step + 1} · {n['name']} →")
    else:
        box.page_link(str(VIEWS / "methods.py"), label="Methods & limitations →")
