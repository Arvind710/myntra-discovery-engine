"""Open the live app; press Streamlit's wake button if it is asleep.

Exits non-zero unless the home page's heading renders, so a failed wake shows
up as a red run in the Actions tab rather than passing silently.
"""

import sys

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

URL = "https://myntra-discovery-engine-p62azqwfs4r93yn2rx7qgx.streamlit.app/"
HEADING = "How this engine works"
WAKE_BUTTON = "Yes, get this app back up"


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
        try:
            page.get_by_role("button", name=WAKE_BUTTON).click(timeout=15_000)
            print("app was asleep; wake requested")
        except PWTimeout:
            print("no wake button; app is awake or booting")
        # The app renders inside an iframe on *.streamlit.app; search every frame.
        for _ in range(36):                       # up to ~3 minutes
            for frame in page.frames:
                try:
                    if frame.get_by_text(HEADING).count():
                        print("app is up")
                        browser.close()
                        return 0
                except Exception:                 # noqa: BLE001  frame detached mid-boot
                    pass
            page.wait_for_timeout(5_000)
        page.screenshot(path="keep-awake-failure.png", full_page=True)
        browser.close()
    print(f"heading {HEADING!r} never appeared", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
