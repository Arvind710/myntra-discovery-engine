"""Entrypoint and router.

WHY NAVIGATION IS DECLARED EXPLICITLY
-------------------------------------
This app previously relied on Streamlit's implicit `app/pages/` discovery.
The sections were then reachable only through a sidebar that auto-collapses
on a narrow window, and nothing in the code stated what the app's sections
were — so "are Data Bank and Analysis reachable?" could not be answered by
reading the source, or asserted by a test.

`st.navigation` makes the section list an explicit, testable declaration.
Paths are built from `__file__`, never from a relative string: Streamlit
Cloud runs the process from the repo root while the script lives in `app/`,
so a relative path resolves against a directory that does not contain it.
That mismatch is what took the app down once already, and it did not
reproduce locally because the local run happened to start inside `app/`.
"""

import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
VIEWS = HERE / "views"

# The views import `lib.*` by that name, so `app/` has to be importable no
# matter which directory the process was started from — Cloud starts at the
# repo root, a local run often starts in `app/`.
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from lib import nav  # noqa: E402  (must follow the sys.path line above)

st.set_page_config(page_title="Myntra Discovery Engine", page_icon="🔎",
                   layout="wide", initial_sidebar_state="expanded")

# The study, page by page: the sidebar list lives in lib/nav.py PAGES, and
# this registers the same files. Titles and URL paths come from there, so the
# two cannot disagree.
SECTIONS = [
    st.Page(VIEWS / filename, title=title, icon=icon or None,
            url_path=url_path or None, default=(filename == "overview.py"))
    for filename, title, icon, url_path, _subs in nav.PAGES
]


# The four pages these replaced (until 2026-12-15) were linked from the deck,
# the companion site and the README. Their old addresses still open the page
# that now holds most of their content.
def _redirect(target: str):
    def _go() -> None:
        st.switch_page(VIEWS / target)
    return _go


SECTIONS += [
    st.Page(_redirect("data_collection.py"), title="Data Bank", url_path="data_bank"),
    st.Page(_redirect("journey_mapping.py"), title="Analysis", url_path="analysis"),
    st.Page(_redirect("barriers.py"), title="Insights", url_path="insights"),
    st.Page(_redirect("barriers.py"), title="Pain points", url_path="pain_points"),
    st.Page(_redirect("overview.py"), title="Methods", url_path="methods"),
]

# WHY THE BUILT-IN NAV IS HIDDEN
# ------------------------------
# `position="hidden"` turns off Streamlit's own sidebar list so `lib/nav.py`
# can draw one that does two things the built-in cannot: stay pinned open on a
# wide screen (a collapsed sidebar is a hamburger icon on a page that has just
# said it has four sections), and list the sections WITHIN the open page so a
# reader can jump straight to the records or the checks. The page objects above
# are unchanged and still own the routing — only the rendering moved.
page = st.navigation(SECTIONS, position="hidden")
nav.render(page.url_path, VIEWS)
page.run()
