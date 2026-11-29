"""estimate_minutes.py: give project lessons an honest time estimate instead of a placeholder.

Phase 20's projects were all set to 480 minutes (8 h), a placeholder. This estimates each from its content:

    minutes = 0.86 x (words / 120  +  0.2 x lines of code  +  10 x tested steps)

words / 120 is careful reading; 0.2 min per code line covers reading, typing or running it and checking the output;
10 min per "Step N" covers running each step's tests. The 0.86 calibrates the formula to the hand-set times of
the Phase 19 capstones, which have the same shape. Results are rounded to 15 minutes and kept between 60 and 480.
Only lessons still at the placeholder are changed; hand-set times are kept.

    python3 tools/estimate_minutes.py            # show
    python3 tools/estimate_minutes.py --apply    # update data/course.json and each lesson's "N min" chip
"""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
PHASES, PLACEHOLDER = {"20"}, 480


def estimate(i):
    s = open(P("lessons", i + ".html"), encoding="utf-8").read()
    code = sum(x.count("\n") + 1 for x in re.findall(r"<pre\b.*?</pre>", s, re.S))
    t = re.sub(r"<(pre|svg|script|style)\b.*?</\1>", "", s, flags=re.S)
    t = re.sub(r'<span class="katex.*?</span></span></span>', "", t, flags=re.S)
    words = len(re.sub(r"<[^>]+>", " ", t).split())
    steps = len(re.findall(r"<h2[^>]*>\s*Step \d", s))
    m = 0.86 * (words / 120 + 0.2 * code + 10 * steps)
    return int(max(60, min(480, round(m / 15) * 15)))


def main():
    course = json.load(open(P("data", "course.json"), encoding="utf-8"))
    n = 0
    for p in course:
        for ch in p["chapters"]:
            if ch["code"] not in PHASES: continue
            for l in ch["lessons"]:
                if l.get("min") != PLACEHOLDER: continue
                new = estimate(l["id"]); print(f"  {l['num']} {l['title'][:55]}: {l['min']} -> {new} min"); n += 1
                if "--apply" in sys.argv:
                    l["min"] = new
                    f = P("lessons", l["id"] + ".html"); s = open(f, encoding="utf-8").read()
                    s = s.replace(f'<span class="chip">{PLACEHOLDER} min</span>', f'<span class="chip">{new} min</span>', 1)
                    open(f, "w", encoding="utf-8").write(s)
    if "--apply" in sys.argv:
        json.dump(course, open(P("data", "course.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(n, "lessons")


if __name__ == "__main__":
    main()
