"""The app's sections must be reachable — asserted, not assumed.

This file exists because of a live outage. `st.page_link("pages/1_Data_Bank.py")`
resolves its path against the PROCESS working directory. Streamlit Cloud runs
from the repo root while the script lives in `app/`, so the path pointed at a
directory that does not contain it and the whole Home page died with a
KeyError. It passed pre-deploy because the check ran with cwd=`app/`.

The lesson generalises past this one bug: a check that runs in a different
working directory than production is not a check. Every test here chdirs to
the repo root first, because that is where Streamlit Cloud starts the process.

`architecture.md` treats the app as the deliverable and AC-1 / P5-6 require a
stranger to browse it unassisted. "Does the navigation work?" therefore
deserves a test, not a manual click-through that happens once before a demo.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = "app/Home.py"

# The study's pages, in sidebar order, as (page path, title). Since
# 2026-12-15 the app is laid out as the study's steps; the old four pages
# (How it works, Data Bank, Analysis, Insights) survive only as redirects.
SECTIONS = [
    ("views/overview.py", "Overview"),
    ("views/data_collection.py", "1 · Data collection"),
    ("views/journey_mapping.py", "2 · Journey mapping"),
    ("views/user_segmentation.py", "3 · User segmentation"),
    ("views/pain_points.py", "4 · Pain-point prioritisation"),
    ("views/hypotheses_validation.py", "5 · Hypotheses & validation"),
    ("views/methods.py", "Methods & limitations"),
    ("views/ask.py", "Ask AI"),
]
OLD_PATHS = {"data_bank": "data_collection.py", "analysis": "journey_mapping.py",
             "insights": "pain_points.py"}


@pytest.fixture
def at_repo_root():
    """Streamlit Cloud starts the process at the repo root, not in `app/`."""
    prev = os.getcwd()
    os.chdir(ROOT)
    yield
    os.chdir(prev)


def test_entrypoint_declares_every_section(at_repo_root):
    """The section list is a declaration in source, so a reviewer can answer
    'what does this app contain?' by reading one file."""
    import sys
    sys.path.insert(0, str(ROOT / "app"))
    from lib import nav
    src = (ROOT / ENTRYPOINT).read_text()
    assert "st.navigation" in src, "entrypoint must declare navigation explicitly"
    assert "nav.PAGES" in src, "the entrypoint must register the pages nav.PAGES lists"
    declared = [(f"views/{row[0]}", row[1]) for row in nav.PAGES]
    assert declared == SECTIONS, f"sidebar order or titles changed: {declared}"
    for row in nav.PAGES:
        assert (ROOT / "app" / "views" / row[0]).exists(), f"{row[0]} is missing"
    for old, target in OLD_PATHS.items():
        assert f'url_path="{old}"' in src and f'_redirect("{target}")' in src, (
            f"the old address /{old} must still open {target}")


def test_no_relative_page_paths_in_entrypoint(at_repo_root):
    """The exact regression. Page paths must be built from __file__, never from
    a bare relative string, because the process cwd is not the script's dir."""
    src = (ROOT / ENTRYPOINT).read_text()
    assert "Path(__file__)" in src, "page paths must be anchored to __file__"
    for bad in ['st.Page("', "st.Page('", 'st.page_link("pages/', 'st.page_link("views/']:
        assert bad not in src, (
            f"{bad!r} is a cwd-relative page path — it resolves against the "
            "process working directory, which on Streamlit Cloud is the repo root")


@pytest.mark.parametrize("page,title", SECTIONS, ids=[t for _, t in SECTIONS])
def test_section_renders_without_exception(at_repo_root, page, title):
    """Runs the real script through Streamlit's harness from production's cwd.
    An import error, a bad path, or a broken query surfaces here rather than in
    front of an evaluator."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / ENTRYPOINT), default_timeout=180)
    at.switch_page(page)
    at.run()
    assert not at.exception, f"{title} raised: {at.exception[0].value}"
    # AppTest finds a page by URL path; when it cannot, it silently renders the
    # default page instead, and the test passed for four pages that never ran.
    # Every page but Overview must therefore show something other than
    # Overview's title.
    if page != "views/overview.py" and at.title:
        assert at.title[0].value != "Why don't Myntra shoppers buy what they wishlist?", (
            f"{title} rendered the Overview: its file name and url_path disagree")
    # A page that renders nothing is "not crashing", which is not the same as
    # working. Every section must actually put something on screen.
    #
    # The element list is wider than markdown+dataframe because the app now
    # draws most of its furniture through `st.html`, which AppTest cannot see
    # at all -- there is no `at.html`. Narrowing the check to markdown would
    # therefore fail a page that renders perfectly well, which is what it did
    # when Ask moved to st.html. Title and button are still real, observable
    # evidence that the script produced output.
    drawn = (len(at.markdown) + len(at.dataframe)
             + len(at.title) + len(at.button))
    assert drawn > 0, f"{title} rendered nothing"


def test_label_tool_is_not_a_public_section(at_repo_root):
    """§0.5 pins the public nav to the project sections. The gold labeller is an
    operator tool that writes to the DB; it must not be discoverable by, or
    reachable from, the deployed app."""
    src = (ROOT / ENTRYPOINT).read_text()
    assert "label" not in src.lower().replace("labelled", ""), \
        "the labelling tool must not appear in the public navigation"
    assert not (ROOT / "app" / "pages").exists(), (
        "app/pages/ is auto-discovered by Streamlit and would re-introduce an "
        "implicit second navigation alongside the declared one")
    assert (ROOT / "tools" / "label_app.py").exists(), "labeller should live in tools/"


# --------------------------------------------------------------------------
# Labelling tool — the gate must actually open, and must say when it doesn't
# --------------------------------------------------------------------------
def _labeller(pw: str = "correct-horse"):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "tools" / "label_app.py"), default_timeout=180)
    at.secrets["LABEL_PASSWORD"] = pw
    return at.run()


def _unlocked(at) -> bool:
    try:
        return bool(at.session_state["label_ok"])
    except Exception:                                          # noqa: BLE001
        return False


def test_correct_password_opens_the_gate(at_repo_root):
    """This shipped broken: st.rerun() was called INSIDE the `with st.form`
    block, so submitting the right password did nothing at all. The failure was
    invisible to every check that only asserted the page renders — the gate
    rendered perfectly, it just never opened."""
    at = _labeller()
    at.text_input[0].input("correct-horse").run()
    at.button[0].click().run()
    assert _unlocked(at), "correct password did not unlock the labeller"
    assert not at.exception, at.exception[0].value
    labels = [b.label for b in at.button]
    assert any("Save and next" in b for b in labels), labels
    assert any("Skip" in b for b in labels), "skip control missing"


def test_wrong_password_says_so_rather_than_doing_nothing(at_repo_root):
    """A silent rejection and a broken gate look identical to the user, which
    is exactly how the bug above went unreported for a build."""
    at = _labeller()
    at.text_input[0].input("wrong").run()
    at.button[0].click().run()
    assert not _unlocked(at)
    assert at.error, "a wrong password must produce a visible message"


def test_gate_reports_are_published_in_the_app(at_repo_root):
    """B-5: the exit-gate report must be readable IN THE APP, not only in the
    repository. This shipped as a claim rather than a feature — the P2 write-up
    said the report was "published to the Validation tab" when that tab held a
    hard-coded limitations list and nothing else. Asserting the proxy (a tab
    exists) instead of the property (the report is readable there)."""
    reports = sorted((ROOT / "evals" / "reports").glob("gate_P*.md"))
    assert reports, "no gate reports exist to publish"
    src = (ROOT / "app" / "views" / "methods.py").read_text()
    assert 'glob("gate_P*.md")' in src, (
        "the app does not read the gate reports — a reader cannot see what the "
        "gate found without cloning the repo")


def test_no_markdown_emphasis_inside_html_helpers(at_repo_root):
    """Markdown passed to `st.html` prints its own asterisks.

    This defect shipped four times before it was worth a test: the Insights
    price callout, the Data Bank authors caption, a Home blurb, and the Data
    Bank step-2 subtitle. Each was found by eye on a rendered page, which is
    the wrong way to find a mechanical mistake.

    The views render their furniture through helpers that wrap `st.html`, so a
    `*word*` or `**word**` in one of their arguments is always a bug — the fix
    is `<i>` / `<b>`. Asserted over the AST rather than by regexing the file,
    so a string that merely mentions an asterisk elsewhere cannot trip it.
    """
    import ast
    import re

    html_helpers = {"section", "note", "verdict", "heading"}
    emphasis = re.compile(r"(?<!\w)\*\*?[^*\n]+\*\*?(?!\w)")

    offenders = []
    for path in sorted((ROOT / "app" / "views").glob("*.py")):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in html_helpers):
                continue
            for arg in node.args + [kw.value for kw in node.keywords]:
                try:
                    value = ast.literal_eval(arg)
                except (ValueError, TypeError, SyntaxError):
                    continue
                if isinstance(value, str) and emphasis.search(value):
                    offenders.append(
                        f"{path.name}:{node.lineno} {node.func.id}() "
                        f"{emphasis.findall(value)}")

    assert not offenders, (
        "Markdown emphasis passed to an st.html helper — it will render as "
        "literal asterisks. Use <b>/<i>:\n  " + "\n  ".join(offenders))


def test_a_stored_chat_turn_renders_without_a_paid_call(at_repo_root):
    """The Ask AI transcript path, exercised with no OpenAI call at all.

    Every element a finished turn produces — the numbered answer, the
    references expander, the verification warning, the cost footer, and the
    thread in the sidebar — is rendered from `st.session_state`, so it can be
    driven by seeding that state directly. Worth a test precisely because the
    alternative way to reach this code is to pay for an answer, which meant it
    was the least-exercised path in the app: a bug here would only ever have
    been found by a user who had already waited twenty seconds for it.

    It also pins the rerun fix. The sidebar is drawn before a new turn is
    stored, so the thread list only ever shows what a PREVIOUS run committed —
    if the assistant message is not in session_state by the time the sidebar
    renders, the chat never appears in the list.
    """
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / ENTRYPOINT), default_timeout=180)
    at.switch_page("views/ask.py")
    at.session_state["threads"] = {"t1": {
        "id": "t1", "title": "Do people mean to buy?",
        "messages": [
            {"role": "user", "content": "Do savers mean to buy?"},
            {"role": "assistant",
             "content": "Mostly yes.<sup>[1]</sup>",
             "restated": "Do savers intend to purchase?",
             "refs": [
                 {"n": 1, "kind": "analysis_addressable", "label": "who is winnable",
                  "detail": "addressable", "row": "n 892 · share 0.876"},
                 {"n": 2, "kind": "record", "label": "what someone said",
                  "source": "reddit", "url": "https://example.com/x",
                  "codes": "Collector", "quote": "i just save stuff i like"},
             ],
             "problems": ["unsupported number: 42"],
             "foot": "21s · $0.028 · 88 analysis rows and 7 records read"},
        ]}}
    at.session_state["order"] = ["t1"]
    at.session_state["active"] = "t1"
    at.run()

    assert not at.exception, f"stored transcript raised: {at.exception[0].value}"
    labels = [b.label for b in at.button]
    assert any("New chat" in x for x in labels), labels
    assert any("Do people mean to buy?" in x for x in labels), (
        f"the thread never reached the sidebar chat list: {labels}")
    assert at.expander, "the references expander did not render"
    assert at.warning, "the verification flag did not render"
    assert any("$0.028" in c.value for c in at.caption), \
        "the per-answer cost footer did not render"


@pytest.mark.parametrize(
    "problem,expect_warning",
    [("unsupported number: 42 appears in no cited row", True),
     ("unverifiable quote: “i never said this”", True),
     ("missing section: a stated limitation — cite a registered method flag", False)],
    ids=["number", "quote", "missing-caveat"])
def test_only_evidence_failures_are_shown_to_the_reader(at_repo_root, problem,
                                                       expect_warning):
    """A number that no row supports and a caveat written in the wrong shape are
    not the same kind of failure, and the page must not present them as one.

    The first says the answer may be WRONG and belongs on screen. The second
    says the answer did not carry its caveat in the form the contract asks for
    — a defect in the writing, with the evidence untouched — and showing it
    under a red heading taught first-time readers to distrust answers that were
    fine. It is handled instead: the app appends the standing caveat in its own
    words. Both are still recorded on the turn and still counted by the eval
    suite; only what reaches the screen changed.
    """
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / ENTRYPOINT), default_timeout=180)
    at.switch_page("views/ask.py")
    at.session_state["threads"] = {"t1": {
        "id": "t1", "title": "q",
        "messages": [
            {"role": "user", "content": "why?"},
            {"role": "assistant", "content": "Because.", "restated": "why?",
             "refs": [], "problems": [problem], "foot": "9s"},
        ]}}
    at.session_state["order"] = ["t1"]
    at.session_state["active"] = "t1"
    at.run()

    assert not at.exception, at.exception[0].value
    if expect_warning:
        assert at.warning, f"an evidence failure must be shown: {problem}"
    else:
        assert not at.warning, (
            "a presentation-only failure must not be shown as a verification "
            f"warning: {problem}")
