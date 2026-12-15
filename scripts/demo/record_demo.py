"""Record the under-a-minute demo of the Myntra Discovery Engine: a title card,
a guided walk through the five study steps and Ask AI, then an end card.
Driven by a browser with a visible cursor and numbered pop-ups; page loads and
the Ask AI wait are cut out.

    # 1. Serve the app locally
    .venv/bin/streamlit run app/Home.py --server.port 8642
    # 2. Record (writes Docs/demo/demo.mp4 and Docs/demo/poster.jpg)
    uv run --with playwright==1.55.0 --with numpy --with pillow python scripts/demo/record_demo.py

--skip-ask records everything except the Ask AI step (no API call, $0).
The Ask AI step makes ONE real question (~$0.03).

Adapted from the App Review Pulse demo recorder (github.com/Arvind710/app-review-agent).
"""
import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Docs" / "demo"
W, H = 1440, 900

HELPERS = """
(() => {
  const css = `
    [data-testid="stToolbar"],[data-testid="stStatusWidget"],[data-testid="stDecoration"],
    [data-testid="stHeader"] {visibility:hidden!important}
    #demo-ring {position:fixed;z-index:2147483645;border:2.5px solid #2383E2;border-radius:10px;
      box-shadow:0 0 0 6px rgba(35,131,226,.15);pointer-events:none;transition:all .35s ease;opacity:0}
    #demo-pop {position:fixed;z-index:2147483646;width:380px;background:#fff;border-radius:12px;
      box-shadow:0 12px 40px rgba(15,15,15,.18),0 0 0 1px rgba(15,15,15,.06);padding:16px 18px;
      font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
      opacity:0;transform:translateY(6px);transition:opacity .3s ease,transform .3s ease;pointer-events:none}
    #demo-pop.on,#demo-ring.on {opacity:1;transform:none}
    #demo-pop .k {font-size:12px;color:#787774;letter-spacing:.02em;margin-bottom:6px}
    #demo-pop .t {font-size:17px;font-weight:650;color:#37352F;line-height:1.3;margin-bottom:6px}
    #demo-pop .b {font-size:14px;color:#55534E;line-height:1.45}
    #demo-card {position:fixed;inset:0;z-index:2147483647;background:#fff;display:flex;flex-direction:column;
      align-items:center;justify-content:center;text-align:center;opacity:0;transition:opacity .5s ease;
      font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;color:#37352F;pointer-events:none}
    #demo-card.on {opacity:1}
    #demo-card h1 {font-size:44px;font-weight:700;margin:0 0 14px}
    #demo-card p {font-size:20px;color:#55534E;margin:6px 0;max-width:900px;line-height:1.45}
    #demo-card .s {font-size:16px;color:#787774;margin-top:26px}
    #demo-cursor {position:fixed;z-index:2147483647;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;
      background:rgba(30,30,30,.78);border:2px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,.35);pointer-events:none;
      transition:left .7s cubic-bezier(.4,0,.2,1),top .7s cubic-bezier(.4,0,.2,1),transform .15s ease}
    #demo-cursor.down {transform:scale(.75)}
    .demo-ripple {position:fixed;z-index:2147483646;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;
      border:2px solid #2383E2;pointer-events:none;animation:demoRipple .6s ease-out forwards}
    @keyframes demoRipple {from {transform:scale(.3);opacity:1} to {transform:scale(1.4);opacity:0}}`;
  const install = () => {
    if (!document.head || document.getElementById('demo-style')) return;
    const s = document.createElement('style'); s.id = 'demo-style'; s.textContent = css;
    document.head.appendChild(s);
  };
  document.addEventListener('DOMContentLoaded', install); install();
  // Page loads are covered by a solid marker colour, and those frames are cut
  // afterwards. window.name survives navigation, so a new page starts covered.
  const cover = () => { if (!document.documentElement) { setTimeout(cover, 0); return; }
    if (document.getElementById('demo-cut')) return;
    const c = document.createElement('div'); c.id = 'demo-cut';
    c.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:#FF00FF;pointer-events:none';
    document.documentElement.appendChild(c); };
  if (window.name === 'demo-cut') cover();
  window.demoCutOn = () => { window.name = 'demo-cut'; cover(); };
  window.demoFade = (from, to, ms) => { let f = document.getElementById('demo-fade');
    if (!f) { f = document.createElement('div'); f.id = 'demo-fade'; document.documentElement.appendChild(f); }
    f.style.cssText = 'position:fixed;inset:0;z-index:2147483646;background:#fff;pointer-events:none;opacity:' + from;
    f.offsetHeight; f.style.transition = 'opacity ' + ms + 'ms ease'; f.style.opacity = to; };
  window.demoCutOff = () => { window.name = ''; const c = document.getElementById('demo-cut'); if (c) c.remove(); };
  const mk = (tag, cls, text) => { const n = document.createElement(tag);
    if (cls) n.className = cls; n.textContent = text; return n; };
  const el = (id) => document.getElementById(id) || (() => {
    const d = document.createElement('div'); d.id = id; document.body.appendChild(d); return d; })();
  window.demoShow = (box, step, kicker, title, body) => {
    install();
    const ring = el('demo-ring'), pop = el('demo-pop'), pad = 8;
    Object.assign(ring.style, {left: (box.x - pad) + 'px', top: (box.y - pad) + 'px',
      width: (box.width + 2 * pad) + 'px', height: (box.height + 2 * pad) + 'px'});
    pop.replaceChildren(mk('div', 'k', `${step} / ${window.demoTotal} · ${kicker}`),
                        mk('div', 't', title), mk('div', 'b', body));
    pop.classList.remove('on'); ring.classList.add('on');
    const pw = 380, ph = pop.offsetHeight || 150, vw = innerWidth, vh = innerHeight;
    let left = box.x + box.width + 24, top = box.y;               // right of the target
    if (left + pw > vw - 16) { left = Math.min(Math.max(16, box.x), vw - pw - 16);  // else below / above
      top = box.y + box.height + 24 > vh - ph - 16 ? box.y - ph - 24 : box.y + box.height + 24; }
    pop.style.left = left + 'px'; pop.style.top = Math.max(16, Math.min(top, vh - ph - 16)) + 'px';
    requestAnimationFrame(() => pop.classList.add('on'));
  };
  window.demoHide = () => ['demo-ring', 'demo-pop'].forEach(i => {
    const d = document.getElementById(i); if (d) d.classList.remove('on'); });
  window.demoCard = (title, lines, small) => { install(); const c = el('demo-card');
    c.replaceChildren(mk('h1', '', title), ...lines.map(l => mk('p', '', l)), mk('div', 's', small));
    // Host pages (Google Docs) restyle plain elements: pin the card's look inline
    c.style.setProperty('background', '#ffffff', 'important');
    c.style.setProperty('backdrop-filter', 'none', 'important');
    requestAnimationFrame(() => c.classList.add('on')); };
  window.demoCursor = (x, y, instant) => { install(); const c = el('demo-cursor');
    if (instant) { c.style.transition = 'none'; }
    c.style.left = x + 'px'; c.style.top = y + 'px';
    if (instant) { c.offsetHeight; c.style.transition = ''; } };
  window.demoClick = (x, y) => { const c = el('demo-cursor'); c.classList.add('down');
    const r = document.createElement('div'); r.className = 'demo-ripple'; r.style.left = x + 'px'; r.style.top = y + 'px';
    document.body.appendChild(r); setTimeout(() => { c.classList.remove('down'); r.remove(); }, 600); };
  window.demoCardOff = () => { const c = document.getElementById('demo-card'); if (c) c.classList.remove('on'); };
})();
"""


class Demo:
    def __init__(self, page):
        self.page = page
        self.step = 0
        self.total = 0
        self.xy = (W // 2, H // 2)

    def cut(self):
        """Cover the screen (and any page that loads next) until resume(); those frames are cut."""
        self.page.evaluate("demoCutOn()")

    def resume(self):
        self.page.evaluate("demoCutOff()")
        self.wait(0.1)

    def wait(self, s):
        self.page.wait_for_timeout(int(s * 1000))

    def place_cursor(self):
        """Put the visible cursor back after a full page load."""
        self.page.evaluate("([x, y]) => demoCursor(x, y, true)", list(self.xy))

    def move(self, locator, dx=0.5, dy=0.5):
        locator.scroll_into_view_if_needed()
        b = locator.bounding_box()
        x, y = b["x"] + b["width"] * dx, b["y"] + b["height"] * dy
        self.page.evaluate("([x, y]) => demoCursor(x, y)", [x, y])
        self.page.mouse.move(x, y, steps=12)
        self.xy = (x, y)
        self.wait(0.5)
        return x, y

    def click(self, locator, dx=0.5, dy=0.5):
        x, y = self.move(locator, dx, dy)
        self.page.evaluate("([x, y]) => demoClick(x, y)", [x, y])
        self.wait(0.15)
        self.page.mouse.click(x, y)

    def scroll_to(self, locator, block="start"):
        locator.evaluate(f"e => e.scrollIntoView({{behavior: 'smooth', block: '{block}'}})")
        self.wait(0.65)

    def show(self, locator, kicker, title, body, hold, box=None):
        self.step += 1
        box = box or locator.bounding_box()
        self.page.evaluate("([b, s, k, t, d]) => demoShow(b, s, k, t, d)", [box, self.step, kicker, title, body])
        self.wait(hold)
        self.page.evaluate("demoHide()")
        self.wait(0.35)

    def ready(self, text):
        self.page.get_by_text(text, exact=False).first.wait_for(timeout=60_000)
        self.page.evaluate("demoTotal = %d" % self.total)
        self.wait(1.2)



def card(page, lines, small):
    page.evaluate("([l, s]) => demoCard('🔎 Myntra Discovery Engine', l, s)", [lines, small])


def story(d: Demo, base: str, skip_ask: bool, title_only: bool = False):
    """Under a minute: where shoppers stop, who to build for, what to fix first,
    what primary research tests next, then Ask AI."""
    d.total = 7
    p = d.page
    side = p.locator("[data-testid='stSidebar']")
    main = p.locator("[data-testid='stMain']")

    def go(label, wait_text):
        d.click(side.get_by_text(label, exact=True).first)
        d.cut()
        main.get_by_text(wait_text, exact=False).first.wait_for(timeout=30_000)
        d.wait(1.0)
        p.evaluate("window.scrollTo(0,0)")
        d.resume()
        d.place_cursor()

    def box(*locs, pad=0):
        return _union_many([l.bounding_box() for l in locs])

    # ── Title card over the Overview
    p.evaluate("window.name = 'demo-cut'")
    p.goto(base + "/")
    d.ready("Key findings")
    d.place_cursor()
    card(p, ["Why don't Myntra shoppers buy what they wishlist?",
             "An AI pipeline read 12,002 public posts from Reddit, YouTube and app reviews.",
             "It finds where shoppers drop off, who to build for and which barrier to fix first, "
             "then tells primary research what to test."],
         "AI-powered product discovery · no Myntra data · every number traces back to a public post")
    d.wait(0.8)
    d.resume()
    d.wait(6.2)
    p.evaluate("demoCardOff()")
    d.wait(0.6)
    if title_only:
        return

    # 1 · Overview
    first = main.get_by_text(re.compile(r"^\s*drop-off where shoppers stop\s*$", re.I)).first
    last = main.get_by_text("turned into a survey and an interview guide", exact=False).first
    first.evaluate("e => e.scrollIntoView({block: 'center'})")
    d.wait(0.4)
    d.move(first, 0.3, 0.5)
    d.show(first, "Overview", "Five findings, in the order the study narrows",
           "Each is read live from the table that produced it.", 2.6, box=box(first, last))

    # 2 · Journey mapping
    go("2 · Journey mapping", "Where the talk sits")
    head = main.get_by_text("Where the talk sits: 80%", exact=False).first
    foot = main.get_by_text("More than the other three drop-offs combined", exact=False).first
    d.scroll_to(head, "start")
    d.move(foot, 0.3)
    d.show(foot, "Journey mapping", "Where shoppers stop",
           "80% of the talk is about one drop-off: they saw the item and did not add it to bag. "
           "It stays first even if quieter drop-offs are heavily under-reported.", 4.0, box=box(head, foot))

    # 3 · User segmentation
    go("3 · User segmentation", "Is there an intent to purchase?")
    q1 = main.get_by_text("Is there an intent to purchase?", exact=True).first
    target = main.get_by_text("They want it, could buy it today", exact=False).first
    q1.evaluate("e => e.scrollIntoView({block: 'start'})")
    p.evaluate("window.scrollBy(0, -60)")
    d.wait(0.5)
    d.move(target, 0.5)
    d.show(target, "User segmentation", "Who to build for",
           "Three yes/no questions split every wishlister into six groups. Target: Undecided Buyers, "
           "392 people who want it, could buy today, and have one doubt in the way.", 4.3,
           box=box(q1, target, main.get_by_text(re.compile(r"^\W*Collectors\s*$")).first))

    # 4 · Barriers
    go("4 · Barriers", "Material truth ranks first")
    chart = main.locator("[data-testid='stPlotlyChart']").first
    card241 = main.get_by_text("226 different people", exact=False).first
    why = main.get_by_text("Photographs cannot carry weight", exact=False).first
    chart.evaluate("e => e.scrollIntoView({block: 'start'})")
    p.evaluate("window.scrollBy(0, -40)")
    d.wait(0.5)
    d.move(card241, 0.3)
    d.show(card241, "Barriers", "What to fix first",
           "33 barriers fixed before any data was read, scored on five criteria. Material truth ranks first: "
           "241 records, first in all 1,000 re-weightings, and fixable without a discount.", 5.0,
           box=box(card241, why))

    # 5 · Primary research handoff
    go("5 · Primary research handoff", "Hypotheses to test: 8")
    h = main.get_by_text("Hypotheses to test: 8", exact=False).first
    hyp = main.get_by_text("HYP-02", exact=False).first
    tested = main.get_by_text("TESTED BY", exact=False).first
    d.scroll_to(h, "start")
    d.move(hyp, 0.3)
    d.show(hyp, "Primary research handoff", "What primary research tests next",
           "8 hypotheses, each with the result that would disprove it, "
           "turned into a survey and an interview guide.", 3.6, box=box(hyp, tested))

    # 6-7 · Ask AI
    if not skip_ask:
        go("Ask AI", "What can I help you with?")
        chip = main.get_by_role("button", name="Fit or price — which matters more?")
        d.click(chip)
        d.wait(0.6)
        d.cut()
        try:
            p.wait_for_function(
                "() => document.body.innerText.includes('records read')", timeout=90_000)
        except Exception:
            p.evaluate("demoCutOff()")
            p.screenshot(path=str(OUT / "_debug.png"), full_page=True)
            (OUT / "_debug.txt").write_text(p.evaluate("document.body.innerText"))
            raise
        d.wait(1.0)
        try:
            ans = p.locator("[data-testid='stChatMessage']").last
            if ans.count() == 0:
                ans = p.get_by_text("Understood as:", exact=False).last.locator("xpath=..")
            ans.evaluate("e => e.scrollIntoView({block: 'start'})")
            p.evaluate("window.scrollBy(0, -70)")
            d.wait(0.4)
            d.resume()
            d.place_cursor()
            body = ans.locator("[data-testid='stMarkdownContainer']").first
            if body.count() == 0:
                body = ans
            d.move(body, 0.4, 0.3)
            d.show(body, "Ask AI", "Ask the study anything",
                   "Answers come from the study's own tables and posts, and every claim is cited.", 4.2)
            how = p.get_by_text("How I answered this", exact=False).last
            foot = p.get_by_text("records read", exact=False).last
            foot.evaluate("e => e.scrollIntoView({block: 'center'})")
            d.wait(0.5)
            d.move(how, 0.2)
            d.show(how, "Ask AI", "Checked in code, not trusted",
                   "Every number and quote is matched against the evidence before it is shown. "
                   "Questions the data can't answer are refused, with the reason.", 4.2, box=box(how, foot))
        except Exception:
            p.evaluate("demoCutOff()")
            p.screenshot(path=str(OUT / "_debug.png"), full_page=True)
            (OUT / "_debug.txt").write_text(p.content())
            raise
    else:
        d.step += 2

    p.evaluate("([l, s]) => demoCard('How it was tested', l, s)", [[
        "AI tagging: checked against 108 posts labelled by a human · agreement measured per label "
        "(Cohen's κ), with weak labels flagged in the app · every quote checked word-for-word against "
        "its source · top result unchanged in 1,000 of 1,000 re-weightings",
        "Ask AI: 64 test questions across 9 types, including attacks · 98.4% correctly answered, partly "
        "answered or refused · 0 made-up numbers or quotes · 0 of 8 prompt-injection attempts worked"],
        "github.com/Arvind710/myntra-discovery-engine"])
    d.wait(6.5)


def _union_many(boxes):
    boxes = [b for b in boxes if b]
    left = min(b["x"] for b in boxes); top = min(b["y"] for b in boxes)
    right = max(b["x"] + b["width"] for b in boxes); bottom = max(b["y"] + b["height"] for b in boxes)
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def _union(a, b):
    x, y = a.bounding_box(), b.bounding_box()
    left, top = min(x["x"], y["x"]), min(x["y"], y["y"])
    right = max(x["x"] + x["width"], y["x"] + y["width"])
    bottom = max(x["y"] + x["height"], y["y"] + y["height"])
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def cut_marker_frames(src: Path, dst: Path, fps: int = 30):
    """Drop every frame covered by the magenta page-load marker, then encode."""
    import numpy as np
    cfr = src.with_suffix(".cfr.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"fps={fps},format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-an", str(cfr)], check=True)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(cfr), "-vf", "scale=16:10", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 10, 16, 3).astype(int)
    magenta = ((frames[..., 0] > 170) & (frames[..., 1] < 140) & (frames[..., 2] > 170)).mean(axis=(1, 2)) > 0.3
    # Frames still tinted by the cover as it clears (pink cast over the whole frame)
    tint = ((frames[..., 0] + frames[..., 2]) / 2 - frames[..., 1]).mean(axis=(1, 2)) > 6
    magenta = magenta | tint
    # The recording opens covered; anything before the first cover ends is a page still loading
    first = int(np.argmax(magenta)) if magenta.any() else 0
    magenta[:first] = True
    # Blended frames either side of a cover (the encoder smears colour across a cut)
    magenta = magenta | np.roll(magenta, 1) | np.roll(magenta, -1)
    keep, run_start = [], None
    for i, bad in enumerate(list(magenta) + [True]):
        if not bad and run_start is None:
            run_start = i
        elif bad and run_start is not None:
            keep.append((run_start, i - 1))
            run_start = None
    expr = "+".join(f"between(n,{a},{b})" for a, b in keep)
    print(f"{len(frames)} frames, {int(magenta.sum())} cut, {len(keep)} parts")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cfr),
                    "-vf", f"select='{expr}',setpts=N/FRAME_RATE/TB,format=yuv420p",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "22", "-movflags", "+faststart", "-an",
                    str(dst)], check=True)
    cfr.unlink()


def make_poster(mp4: Path, at: float):
    """README thumbnail: a frame from the tour with a play button and its length."""
    from PIL import Image, ImageDraw, ImageFont
    frame = OUT / "_frame.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at}", "-i", str(mp4), "-frames:v", "1",
                    str(frame)], check=True)
    seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                    "csv=p=0", str(mp4)], capture_output=True, text=True, check=True).stdout)
    img = Image.open(frame).convert("RGBA")
    shade = Image.new("RGBA", img.size, (15, 15, 15, 70))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    cx, cy, r = img.width // 2, img.height // 2, 62
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 240))
    d.polygon([(cx - 20, cy - 30), (cx - 20, cy + 30), (cx + 32, cy)], fill=(35, 131, 226, 255))
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    except OSError:
        font = ImageFont.load_default()
    label = f"Watch the demo  ·  {int(seconds) // 60}:{int(seconds) % 60:02d}"
    w = d.textlength(label, font=font)
    pad = 16
    box = [cx - w / 2 - pad, cy + r + 24, cx + w / 2 + pad, cy + r + 24 + 30 + 2 * pad - 6]
    d.rounded_rectangle(box, radius=10, fill=(255, 255, 255, 240))
    d.text((cx - w / 2, cy + r + 24 + pad - 3), label, font=font, fill=(55, 53, 47, 255))
    img.convert("RGB").resize((img.width * 2 // 3, img.height * 2 // 3), Image.LANCZOS).save(
        OUT / "poster.jpg", quality=88)
    frame.unlink()



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8642")
    ap.add_argument("--skip-ask", action="store_true", help="No Ask AI step: no API call, $0")
    ap.add_argument("--out", default="demo.mp4")
    ap.add_argument("--title-only", action="store_true",
                    help="Record only the title card (to splice onto an existing take; $0)")
    ap.add_argument("--poster-at", type=float, default=14.0)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                                  record_video_dir=str(tmp), record_video_size={"width": W, "height": H},
                                  locale="en-GB")
        ctx.add_init_script(HELPERS)
        page = ctx.new_page()
        d = Demo(page)
        story(d, args.base, args.skip_ask, args.title_only)
        video = page.video.path()
        ctx.close()
        browser.close()
    mp4 = OUT / args.out
    cut_marker_frames(Path(video), mp4)
    if args.out == "demo.mp4":
        make_poster(mp4, at=args.poster_at)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"wrote {mp4}")


if __name__ == "__main__":
    main()
