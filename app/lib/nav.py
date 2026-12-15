"""The navigation shell: a pinned sidebar that shows the whole app at once.

WHY THIS EXISTS
---------------
Two complaints, both from someone opening the app for the first time.

1. **"A new person might not know there is a nav bar."** Streamlit's sidebar
   auto-collapses on a narrower window, and a collapsed sidebar is a hamburger
   icon in a corner — on a page that has just told you it has four sections,
   with no visible way to reach them. So on any screen wide enough to hold it,
   the sidebar is PINNED: the collapse control is hidden and the width is
   fixed. Below 900px the normal toggle comes back, because there a pinned
   sidebar would cover the page it is meant to navigate.

2. **"Let me jump to a sub-section."** A reader who wants the collected
   reviews should not have to load Data Bank and then hunt down a long scroll
   for them. Every page now declares its own sections here, and the nav shows
   them, indented, under whichever page is open.

WHY THE SUB-LINKS ARE SAME-PAGE ONLY
------------------------------------
They are plain `#fragment` links, which the browser resolves against the page
already loaded — no reload, no JavaScript, and nothing that can silently fail.
A cross-page anchor (`/data_bank#browse`) would need the browser to re-apply
the fragment after Streamlit has finished rendering, and `st.html` strips
`<script>`, so there is no way to retry the scroll if it lands early. Rather
than ship a link that works on a fast machine and does nothing on a slow one,
the nav shows the sections of the page you are on, and Home carries the map.

The single source of truth for "what sections does this app have" is `PAGES`
below. A section listed here must have a matching `nav.anchor(slug)` in the
view, or the link scrolls nowhere.
"""

from __future__ import annotations

import streamlit as st

# The app is laid out as the study it is: an overview, the five steps of the
# research in order, the methods and their limits, and the analyst. Titles
# use standard research vocabulary so a recruiter can tell what each page is
# from the sidebar alone. (Until 2026-12-15 these were four pages with
# literary titles — Data Bank, Analysis, Insights — whose sections are now
# distributed across the steps below; the old URLs redirect.)
#
# (module filename, title, icon, url_path, [(slug, label), ...])
PAGES: list[tuple[str, str, str | None, str, list[tuple[str, str]]]] = [
    ("overview.py", "Overview", "🔎", "", []),
    ("data_collection.py", "1 · Data collection", None, "data_collection", [
        ("what-was-read", "Sources"),
        ("how-much-counts", "Relevance filtering"),
        ("the-rule", "Inclusion criteria"),
        ("set-aside", "Exclusions"),
        ("weakest", "Data-quality check"),
        ("browse", "Browse the data"),
    ]),
    ("journey_mapping.py", "2 · Journey mapping", None, "journey_mapping", [
        ("four-steps", "The wishlist journey"),
        ("where-the-talk-is", "Where the talk sits"),
        ("loudness-test", "Prioritisation check"),
    ]),
    ("user_segmentation.py", "3 · User segmentation", None, "user_segmentation", [
        ("six-groups", "Six groups"),
        ("who-its-about", "Who can be converted"),
        ("who-to-build-for", "Target segment"),
    ]),
    ("pain_points.py", "4 · Barrier prioritisation", None, "pain_points", [
        ("barriers", "Barriers at drop-off C"),
        ("what-to-solve", "Prioritisation"),
        ("how-sure", "Sensitivity analysis"),
        ("insights", "Insights"),
        ("other-findings", "Too thin to rank"),
    ]),
    ("hypotheses_validation.py", "5 · Primary research handoff", None, "hypotheses_validation", [
        ("hands-over", "What it hands over"),
        ("hypotheses", "Hypotheses to test"),
        ("survey", "Survey"),
        ("interviews", "Interview guide"),
        ("validation", "Good to know"),
    ]),
    ("methods.py", "Methods & limitations", "🧪", "methods", [
        ("how-each-step-works", "How each step works"),
        ("label-reliability", "Label reliability"),
        ("source-bias", "Source bias check"),
        ("pipeline", "Pipeline, models and cost"),
        ("registered-limits", "Limitations"),
    ]),
    # "Ask AI" rather than "Ask": a first-time reader should be able to tell
    # from the nav that they can talk to something here. No sub-sections — a
    # chat has no fixed sections to jump to, and its own thread list lives
    # underneath this nav.
    ("ask.py", "Ask AI", "💬", "ask", []),
]

# The five steps, for the header every step page opens with and the
# previous/next links it ends with.
STEPS: dict[int, dict] = {
    1: {"name": "Data collection", "file": "data_collection.py",
        "question": "What are shoppers saying in public about saving items and "
                    "not buying them?",
        "method": "Secondary research at scale: public posts from four sources, "
                  "filtered for relevance against criteria fixed before collection."},
    2: {"name": "Journey mapping", "file": "journey_mapping.py",
        "question": "Where between saving an item and buying it do shoppers drop "
                    "off?",
        "method": "Journey mapping: the wishlist journey drawn as five steps with "
                  "four drop-offs between them; every relevant post placed at the "
                  "drop-off it describes, the drop-offs ranked by volume, then a "
                  "check that the busiest one is not just the loudest."},
    3: {"name": "User segmentation", "file": "user_segmentation.py",
        "question": "Who is stuck at that step, and which group should we build for?",
        "method": "Segmentation by three yes/no questions (intent, timing, "
                  "decision), covering every record; target chosen on four tests."},
    4: {"name": "Barrier prioritisation", "file": "pain_points.py",
        "question": "What stops them, and which barrier should be solved first?",
        "method": "Every post at the drop-off coded against 33 barriers fixed "
                  "before any data was read, then a weighted score on five criteria, "
                  "tested with 1,000 random re-weightings."},
    5: {"name": "Primary research handoff", "file": "hypotheses_validation.py",
        "question": "What should primary research test, and how?",
        "method": "Hypotheses written from the barrier evidence, each with the result "
                  "that would disprove it, then turned into a survey and an interview "
                  "guide by template (no model call)."},

}

MUTED = "#8a8a8a"


def anchor(slug: str) -> str:
    """The scroll target for a sidebar sub-link.

    `scroll-margin-top` matters: Streamlit's header floats over the top of the
    scroll container, so an element scrolled exactly into view sits underneath
    it. The margin pushes the landing point down by the header's height.
    """
    return (f"<div id='{slug}' style='position:relative;scroll-margin-top:4.5rem'>"
            f"</div>")


def _css() -> str:
    return (
        "<style>"
        # Pinned, but only where there is room for it. Below 900px Streamlit's
        # sidebar overlays the content, and pinning it open there would hide
        # the page instead of helping anyone find it.
        "@media (min-width: 900px){"
        "[data-testid='stSidebarCollapseButton'],"
        "[data-testid='stSidebarCollapsedControl']{display:none !important}"
        "[data-testid='stSidebar']{min-width:16.5rem !important;"
        "max-width:16.5rem !important;transform:none !important;"
        "visibility:visible !important}"
        "}"
        # Sub-links: quiet by default, legible on hover. They are secondary to
        # the page links above them and should not compete with them.
        ".navsub a{display:block;padding:.16rem 0 .16rem .2rem;font-size:.82rem;"
        "line-height:1.35;color:inherit;opacity:.62;text-decoration:none}"
        ".navsub a:hover{opacity:1;text-decoration:underline}"
        "</style>")


def render(current_url_path: str, views_dir) -> None:
    """Draw the whole nav. `current_url_path` is `''` for Home."""
    with st.sidebar:
        st.html(_css())
        st.html(
            f"<div style='font-size:.66rem;font-weight:800;letter-spacing:.16em;"
            f"color:{MUTED};margin:.2rem 0 .5rem'>THE STUDY</div>")

        for filename, title, icon, url_path, subs in PAGES:
            is_current = (url_path == current_url_path)
            st.page_link(str(views_dir / filename), label=f"**{title}**", icon=icon)
            if is_current and subs:
                # Rendered as one block so the links sit tight together;
                # separate st.markdown calls each get Streamlit's element gap.
                st.html("<div class='navsub' style='margin:.1rem 0 .5rem .95rem;"
                        "border-left:1px solid rgba(128,128,128,.3);"
                        "padding-left:.6rem'>"
                        + "".join(f"<a href='#{slug}'>{label}</a>"
                                  for slug, label in subs)
                        + "</div>")

        st.html(f"<div style='margin-top:1.2rem;padding-top:.7rem;"
                f"border-top:1px solid rgba(128,128,128,.25);font-size:.72rem;"
                f"color:{MUTED};line-height:1.5'>Public data only · authors "
                f"pseudonymised · no personal information in outputs.</div>")
