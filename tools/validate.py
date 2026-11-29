"""validate.py: checks that catch the mistakes a course this size slips into, run by tools/build.py.

    python3 tools/validate.py          # print problems; exit 1 if any check fails
    python3 tools/validate.py --json   # the same as JSON

Checks
  crumbs      every lesson's breadcrumb names the phase it really sits in (the interview bank files questions by it)
  numbers     the "Lesson N.M" and "N min" chips on each lesson match the curriculum
  xref-text   a link written "Lesson N.M" points at the lesson that has that number now
  needs       a lesson's "Needs" line asks only for lessons that come before it (a later one is allowed when the
              line says so, e.g. "Lesson 14.4, later, ...")
  named-ref   plain-text "Lesson N.M (Title)" uses the right title for N.M
  raw-maths   no LaTeX left unrendered ($\\sqrt{d}$ and the like; tools/mathfix.py renders it)
  counts      the lesson, phase and part counts written in the README and lesson 0.0 match the curriculum
"""
import json, os, re, sys
from collections import defaultdict

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = os.path.abspath(ARGS[0] if ARGS else os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
sys.path.insert(0, P("tools"))


def load():
    course = json.load(open(P("data", "course.json"), encoding="utf-8"))
    order, info = [], {}
    for p in course:
        for ch in p["chapters"]:
            for l in ch["lessons"]:
                info[l["id"]] = dict(l, ch=ch["id"], code=ch["code"], pos=len(order)); order.append(l["id"])
    return course, order, info


STOP = {"the", "and", "with", "for", "from", "your", "into", "how", "what", "why", "its"}


def stem(w):
    if w.endswith("ies") and len(w) > 4: return w[:-3] + "y"
    if re.search(r"(ch|sh|x|ss)es$", w): return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3: w = w[:-1]
    for suf in ("ing", "ed"):
        if w.endswith(suf) and len(w) - len(suf) >= 4: return w[: -len(suf)]
    return w


def words(t):
    t = t.lower().replace("-", " ").replace("&amp;", " ")
    return {stem(w) for w in re.findall(r"[a-z0-9]+", t) if len(w) > 2 and w not in STOP}


def acronyms(t):
    """Initials of a title's words, and of each run of capitalised words: "Markov Decision Processes" -> mdp."""
    ws = [w for w in re.findall(r"[A-Za-z][\w']*", t) if w.lower() not in STOP]
    out = {"".join(w[0] for w in ws).lower()}
    for k in range(len(ws)):
        for n in range(2, 5):
            out.add("".join(w[0] for w in ws[k:k + n]).lower())
    return out


# "Lesson N.M (Name)" references checked by hand: the short name fits the lesson (MemGPT is virtual context, PF is the
# Preparedness Framework, and so on), keyed by the lesson that names it and the id of the lesson it names, so renumbering
# does not undo the check. Add a pair here only after reading both lessons.
ACCEPT = {
    ("a0610", "a1203"),   # was Lesson 12.3
    ("a1117", "a1116"),   # was Lesson 11.27
    ("a1318", "a1316"),   # was Lesson 13.19
    ("a1408", "a1407"),   # was Lesson 14.22
    ("a1409", "a1407"),   # was Lesson 14.22
    ("a1410", "a1407"),   # was Lesson 14.22
    ("a1418", "a1413"),   # was Lesson 14.50
    ("a1423", "a1413"),   # was Lesson 14.50
    ("a1429", "a1413"),   # was Lesson 14.50
    ("l1105", "l1104"),   # was Lesson 14.138
    ("a1438", "a1433"),   # was Lesson 14.142
    ("a1515", "a1514"),   # was Lesson 15.16
    ("a1518", "a1517"),   # was Lesson 15.19
    ("a1522", "a1520"),   # was Lesson 15.27
    ("a1704", "a1701"),   # was Lesson 17.1
    ("a1802", "a1801"),   # was Lesson 18.1
    ("a1803", "a1801"),   # was Lesson 18.1
    ("a1804", "a1801"),   # was Lesson 18.1
    ("a1805", "a1801"),   # was Lesson 18.1
    ("a1806", "a1801"),   # was Lesson 18.1
}


def same_subject(name, title):
    norm = lambda t: t.replace("isation", "ization").replace("ise", "ize")
    a, b = words(norm(name)), words(norm(title))
    if a & b: return True
    if any(len(x) >= 5 and y.startswith(x) for x in a for y in b): return True
    toks = [stem(x.lower()) for x in re.findall(r"[A-Za-z]{2,}", name) if x.isupper() or x[:-1].isupper()]
    return any(t in acronyms(title) or t in title.lower() for t in toks)


def main():
    course, order, info = load()
    bynum = {v["num"]: k for k, v in info.items() if re.fullmatch(r"\d+\.\d+", str(v.get("num", "")))}
    chap = {ch["id"]: ch for p in course for ch in p["chapters"]}
    out = defaultdict(list)
    for i in order:
        f = P("lessons", i + ".html")
        if not os.path.exists(f):
            out["missing"].append(i); continue
        s = open(f, encoding="utf-8").read(); me = info[i]
        crumb = re.search(r'<nav class="crumbs".*?</nav>', s, re.S)
        ph = re.findall(r'href="#(ph-[^"]+)">Phase ([\w.]+) ·', crumb.group(0)) if crumb else []
        if ph and (ph[0][0] != me["ch"] or ph[0][1] != str(me["code"])):
            out["crumbs"].append(f"{i} ({me.get('num')}): breadcrumb says {ph[0][0]} Phase {ph[0][1]}, curriculum says {me['ch']} Phase {me['code']}")
        mins = re.search(r'<div class="m-meta">.*?<span class="chip">(\d+) min</span>', s, re.S)
        if mins and me.get("min") and int(mins.group(1)) != me["min"]:
            out["numbers"].append(f"{i}: header says {mins.group(1)} min, curriculum says {me['min']}")
        chip = re.search(r'chip-num">Lesson ([\d.]+)<', s)
        if chip and me.get("num") and chip.group(1) != me["num"]:
            out["numbers"].append(f"{i}: chip says {chip.group(1)}, curriculum says {me['num']}")
        body = re.sub(r"<(pre|code|script|style|svg)\b.*?</\1>", "", s, flags=re.S)
        for href, txt in re.findall(r'<a class="xref" href="#([^"]+)">Lesson ([\d.]+)</a>', body):
            if href in info and info[href].get("num") and info[href]["num"] != txt:
                out["xref-text"].append(f"{i}: link text Lesson {txt} points at {href}, which is Lesson {info[href]['num']}")
        needs = re.search(r"<strong>Needs</strong>\s*:(.*?)</li>", body, re.S)
        if needs:
            seg = needs.group(1)
            cut = re.search(r"\.\s+(?=[A-Z<])", seg)          # the opening list; later sentences are notes
            seg = seg[:cut.start()] if cut else seg
            for m in re.finditer(r'href="#([^"]+)"', seg):
                t = m.group(1)
                if t in info and info[t]["pos"] > me["pos"]:
                    tail = re.sub(r"<[^>]+>", "", seg[m.end():m.end() + 160])
                    if not re.match(r"[^.;]{0,40}\b(later|ahead|optional)\b", tail):
                        out["needs"].append(f"{i} ({me.get('num')}): needs {t} ({info[t].get('num')}), which comes later")
            for n in re.findall(r"Lessons? (\d+\.\d+)", re.sub(r"<a\b[^>]*>.*?</a>", "", seg)):
                if n in bynum and info[bynum[n]]["pos"] > me["pos"]:
                    out["needs"].append(f"{i} ({me.get('num')}): needs Lesson {n}, which comes later")
        text = re.sub(r"<[^>]+>", "", body)
        for n, title in re.findall(r"Lesson (\d+\.\d+) \(([^)]{4,80})\)", text):
            if n in bynum and title[:1].isupper():          # a capitalised name; lower-case notes describe, not name
                real = info[bynum[n]]["title"]
                if not same_subject(title, real) and (i, bynum[n]) not in ACCEPT:
                    out["named-ref"].append(f"{i}: 'Lesson {n} ({title})' but {n} is '{real}'")
    try:
        import mathfix
        n = 0
        for f in sorted(os.listdir(P("lessons"))):
            if f.endswith(".html"):
                found, _ = mathfix.process(P("lessons", f), True)
                if found:
                    n += len(found); out["raw-maths"].append(f"{f}: {len(found)} spans, e.g. ${found[0][2][:40]}$")
    except Exception as e:  # noqa: BLE001
        out["raw-maths"].append(f"check could not run: {e}")
    total = len(order); phases = sum(1 for p in course for ch in p["chapters"]); parts = len(course)
    nums = {"lessons": f"{total:,}", "phases": str(phases)}
    for f in ("README.md", "lessons/l0001.html"):
        if not os.path.exists(P(f)):
            continue
        t = re.sub(r"<[^>]+>", "", open(P(f), encoding="utf-8").read())
        for m in re.finditer(r"\b(\d{1,2},\d{3}|\d{3,4}) lessons\b", t):
            if m.group(1) != nums["lessons"] and int(m.group(1).replace(",", "")) > 1000:
                out["counts"].append(f"{f}: says {m.group(1)} lessons, curriculum has {nums['lessons']}")
        for m in re.finditer(r"\b(\d{2}) phases\b", t):
            if int(m.group(1)) > 25 and m.group(1) != nums["phases"]:
                out["counts"].append(f"{f}: says {m.group(1)} phases, curriculum has {phases}")
    result = {k: v for k, v in out.items() if v}
    if "--json" in sys.argv:
        print(json.dumps(result, indent=1))
    else:
        print(json.dumps({"lessons": total, "phases": phases, "parts": parts, **{k: len(v) for k, v in result.items()}}))
        for k, v in result.items():
            for x in v[:12]:
                print(f"  [{k}] {x}")
            if len(v) > 12:
                print(f"  [{k}] ... {len(v) - 12} more")
    return 1 if result else 0


if __name__ == "__main__":
    sys.exit(main())
