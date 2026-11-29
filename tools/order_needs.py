"""order_needs.py: put lessons that a lesson needs before it, within each phase.

Reads every lesson's "Needs" line. Where a lesson needs another lesson of the same phase that comes after it, the
needed lesson (and anything it needs in turn) moves to just before the first lesson that needs it, so the original
order is otherwise kept. Lessons in other phases are not moved; validate.py reports those, and they are written
as "later in the course" in the Needs line.

    python3 tools/order_needs.py            # show what would move
    python3 tools/order_needs.py --apply    # rewrite data/course.json numbering; then run tools/renumber.py and tools/build.py
"""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
LATER = re.compile(r"later in the course", re.I)


def needs_of(seg, info, bynum):
    seg = LATER.split(seg)[0]
    out = [x for x in re.findall(r'href="#([^"]+)"', seg) if x in info]
    plain = re.sub(r"<a\b[^>]*>.*?</a>", "", seg)
    out += [bynum[a] for a in re.findall(r"Lessons? (\d+\.\d+)", plain) if a in bynum]
    return list(dict.fromkeys(out))


def main():
    course = json.load(open(P("data", "course.json"), encoding="utf-8"))
    info = {l["id"]: dict(l, ch=ch["id"]) for p in course for ch in p["chapters"] for l in ch["lessons"]}
    bynum = {v["num"]: k for k, v in info.items() if re.fullmatch(r"\d+\.\d+", str(v.get("num", "")))}
    moved = []
    for p in course:
        for ch in p["chapters"]:
            ids = [l["id"] for l in ch["lessons"]]
            dep = {}
            for i in ids:
                s = open(P("lessons", i + ".html"), encoding="utf-8").read()
                m = re.search(r"<strong>Needs</strong>\s*:(.*?)</li>", s, re.S)
                dep[i] = [t for t in needs_of(m.group(1), info, bynum) if t in ids] if m else []
            def reach(a, b, seen=None):                 # does a need b, directly or through others?
                seen = seen or set()
                if a == b: return True
                seen.add(a)
                return any(reach(t, b, seen) for t in dep[a] if t not in seen)
            # two lessons that each need the other keep the order their authors gave them; validate.py then asks for
            # the later one to be written as "later in the course"
            dep = {i: [t for t in ts if not reach(t, i)] for i, ts in dep.items()}
            out, seen, stack = [], set(), set()
            def visit(i):
                if i in seen or i in stack: return
                stack.add(i)
                for t in dep[i]:
                    visit(t)                      # anything it needs that is not placed yet goes first
                stack.discard(i); seen.add(i); out.append(i)
            for i in ids: visit(i)
            if out != ids:
                byid = {l["id"]: l for l in ch["lessons"]}
                for k, i in enumerate(out):
                    if ids.index(i) != k and i not in [x for x, _ in moved]:
                        pass
                moved += [(i, (byid[i].get("num"), ids.index(i), out.index(i))) for i in out if ids.index(i) > out.index(i) and any(ids.index(i) > ids.index(d) for d in ids if i in dep.get(d, []))]
                ch["lessons"] = [byid[i] for i in out]
                n = 0
                for l in ch["lessons"]:
                    if re.fullmatch(r"\d+\.\d+", str(l.get("num", ""))):
                        n += 1; l["num"] = f"{ch['code']}.{n}"
    for i, (old, a, b) in moved:
        print(f"  {old} {info[i]['title'][:60]}  -> {[l['num'] for p in course for ch in p['chapters'] for l in ch['lessons'] if l['id']==i][0]}")
    print(len(moved), "lessons moved earlier")
    if "--apply" in sys.argv:
        json.dump(course, open(P("data", "course.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("course.json updated")


if __name__ == "__main__":
    main()
