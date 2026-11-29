"""later_needs.py: keep a lesson's "Needs" line to lessons that come before it.

Some lessons list as prerequisites lessons that sit later in the course (they come from different source courses,
or the MLOps lessons were folded into Phase 2). A learner going in order cannot have read those yet. This moves each
such reference, word for word, from "Needs" into a new line under it:

    Builds on, later in the course: <the same references>. Read them first if the ideas are new to you.

Nothing is removed. Items that mix an earlier and a later lesson stay in "Needs" and are listed for a person to fix.

    python3 tools/later_needs.py            # show what would change
    python3 tools/later_needs.py --apply
"""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
LABEL = "Builds on, later in the course"


def top_split(s, seps):
    """Split s at separators outside tags, links and brackets. Returns (pieces, separators between them)."""
    out, gaps, depth, i, start = [], [], 0, 0, 0
    while i < len(s):
        if s.startswith("<a ", i) or s.startswith("<a>", i) or s.startswith("<code", i): depth += 1
        elif s.startswith("</a>", i) or s.startswith("</code>", i): depth -= 1
        elif s[i] == "(": depth += 1
        elif s[i] == ")": depth = max(0, depth - 1)
        if depth == 0:
            hit = next((x for x in seps if s.startswith(x, i)), None)
            # "Lessons 14.26 and 5.23" is one item
            if hit and not (hit == " and " and re.match(r"\s*Lessons\b", s[start:i])):
                out.append(s[start:i]); gaps.append(hit); i += len(hit); start = i; continue
        i += 1
    out.append(s[start:])
    return out, gaps


def main():
    course = json.load(open(P("data", "course.json"), encoding="utf-8"))
    order = [l["id"] for p in course for ch in p["chapters"] for l in ch["lessons"]]
    pos = {i: k for k, i in enumerate(order)}
    bynum = {l["num"]: l["id"] for p in course for ch in p["chapters"] for l in ch["lessons"] if re.fullmatch(r"\d+\.\d+", str(l.get("num", "")))}

    def targets(item):
        t = [x for x in re.findall(r'href="#([^"]+)"', item) if x in pos]
        plain = re.sub(r"<a\b[^>]*>.*?</a>", "", item)
        t += [bynum[n] for n in re.findall(r"Lessons? (\d+\.\d+)", plain) if n in bynum]
        return t

    changed, mixed = 0, []
    for i in order:
        f = P("lessons", i + ".html"); s = open(f, encoding="utf-8").read()
        m = re.search(r"(<li><strong>Needs</strong>\s*:)(.*?)(</li>)", s, re.S)
        if not m or LABEL in s:
            continue
        seg = m.group(2)
        cut = re.search(r"\.\s+(?=[A-Z<])", seg)            # only the opening list; later sentences are notes
        head, tail = (seg[:cut.start()], seg[cut.start():]) if cut else (seg.rstrip(), "")
        dot = head.endswith(".")
        head = head.rstrip(".")
        seps = ["; "] if "·" in head else ["; ", ", ", " and "]
        items, gaps = top_split(head, seps)
        late = []
        for k, it in enumerate(items):
            t = targets(it)
            lt = [x for x in t if pos[x] > pos[i]]
            if t and len(lt) == len(t): late.append(k)
            elif lt: mixed.append(f"{i}: {re.sub('<[^>]+>', '', it)[:90]}")
        if not late:
            continue
        keep = [k for k in range(len(items)) if k not in late]
        if keep:
            # rebuild from the kept pieces, reusing the separator that originally preceded each one
            lead = items[keep[0]].strip()
            for n, k in enumerate(keep[1:], 1):
                sep = gaps[k - 1] if (k - 1) not in [x for x in late] or k - 1 == 0 else gaps[k - 1]
                if n == len(keep) - 1 and " and " in gaps and sep == ", ": sep = " and "
                lead += sep + items[k].strip()
        else:
            lead = "nothing before this point"
        moved = [items[k].strip() for k in late]
        needs = " " + lead.strip() + ("." if dot else "") + tail
        add = f'</li>\n<li><strong>{LABEL}</strong>: ' + "; ".join(moved) + ". Read them first if the ideas are new to you.</li>"
        new = m.group(1) + needs + add
        if "--apply" in sys.argv:
            s = s[:m.start()] + new + s[m.end():]
            open(f, "w", encoding="utf-8").write(s)
        else:
            print(i, "::", re.sub("<[^>]+>", "", new)[:300].replace("\n", " | "))
        changed += 1
    print(json.dumps({"lessons_changed": changed, "mixed_items": len(mixed)}))
    for x in mixed:
        print("  mixed:", x)


if __name__ == "__main__":
    main()
