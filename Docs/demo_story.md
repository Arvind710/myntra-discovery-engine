# Demo video: story (draft for review)

**Target: 55 seconds, strictly under 60.** Same style as the App Review Pulse demo: a browser driven by a script, a visible cursor, numbered pop-ups beside the thing they explain, page loads cut out, a title card at the start and an end card.

The arc follows the study itself: **where** shoppers drop off → **who** to build for → **what** to fix first → **what primary research tests next** → **ask it anything**.

Every number below is read from the app as it stands today.

---

## 0 · Title card (0:00–0:07, 7 s)

> **🔎 Myntra Discovery Engine**
>
> Why don't Myntra shoppers buy what they wishlist?
>
> An AI pipeline read 12,002 public posts from Reddit, YouTube and app reviews, and kept the 1,018 about saving and not buying.
>
> It finds where shoppers drop off, who to build for and which barrier to fix first, then hands primary research what to test.
>
> *small:* AI-powered product discovery · no Myntra data · every number traces back to a public post

## 1 · Overview: key findings (0:07–0:10, 3 s)

Ring around the five finding cards.

> **1 / 7 · Overview — Five findings, in the order the study narrows**
> Each is read live from the table that produced it.

## 2 · Journey mapping (0:10–0:16, 6 s)

Click "2 · Journey mapping" → ring the to-scale drop-off bar.

> **2 / 7 · Journey mapping — Where shoppers stop**
> 80% of the talk is about one drop-off: they saw the item and did not add it to bag. It stays first even if quieter drop-offs are heavily under-reported.

## 3 · User segmentation (0:16–0:22, 6 s)

Click "3 · User segmentation" → ring the decision tree, landing on the TARGET box.

> **3 / 7 · User segmentation — Who to build for**
> Three yes/no questions split every wishlister into six groups. Target: Undecided Buyers, 392 people who want it, could buy today, and have one doubt in the way.

## 4 · Barriers (0:22–0:29, 7 s)

Click "4 · Barriers" → ring the bar chart, then the "Material truth" card.

> **4 / 7 · Barriers — What to fix first**
> 33 barriers fixed before any data was read, scored on five criteria. Material truth ranks first: "Will the fabric and colour actually look like the photos?" 241 records, first in all 1,000 re-weightings, and fixable without a discount.

## 5 · Primary research handoff (0:29–0:34, 5 s)

Click "5 · Primary research handoff" → ring the hypotheses list.

> **5 / 7 · Handoff — What primary research tests next**
> 8 hypotheses, each with the result that would disprove it, turned into a survey and an interview guide.

## 6 · Ask AI (0:34–0:47, 13 s)

Click "Ask AI" → click the suggested question **"Fit or price — which matters more?"** → the wait is cut → the answer appears.

> **6 / 7 · Ask AI — Ask the study anything**
> Answers come from the study's own tables and posts, and every claim is cited.

Then ring one citation / the verified line:

> **7 / 7 · Checked in code, not trusted**
> Every number and quote is matched against the evidence before it is shown. Questions the data can't answer are refused, with the reason.

## 7 · End card (0:47–0:53, 6 s)

> Tested on 64 questions: 0 invented numbers, 0 invented quotes, 0 injected instructions obeyed. Usefulness of answers doubled after two rounds of fixes.
>
> github.com/Arvind710/myntra-discovery-engine
>
> *small:* Live app: myntra-discovery-engine-p62azqwfs4r93yn2rx7qgx.streamlit.app

---

## Notes

- **Cost:** recording runs one real Ask AI question per take, about $0.03 each, and nothing else. I'll do at most 3 takes (≤ $0.10) and check the OpenAI dashboard afterwards. Your project limit currently leaves about $0.33.
- **Where it's recorded:** the local app (same data as the live site), so a sleeping live site can't spoil a take.
- **Output:** `Docs/demo/demo.mp4` + `Docs/demo/poster.jpg`, embedded at the top of the README as a play-button thumbnail; the script goes in `scripts/demo/record_demo.py` so it can be re-recorded after app changes.
- **Not shown, on purpose:** Data collection (the title card says it) and the failing checks (they're in the README, not a 1-minute video).
