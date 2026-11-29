"""fix_named_refs.py: correct plain-text references such as "Lesson 3.10 (CNNs)" whose number is stale.

For each "Lesson N.M (Name)" where lesson N.M has a different subject, finds the lesson whose title matches Name
best and, when the match is clear, rewrites the reference as a link to it: <a class="xref" href="#id">Lesson X.Y</a> (Name).
The name the author wrote is kept.

    python3 tools/fix_named_refs.py           # show proposals
    python3 tools/fix_named_refs.py --apply
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from validate import load, words, P

ALIAS = {"backprop": "backpropagation", "cnn": "convolutional", "vlm": "vision language", "asr": "speech recognition",
         "ddpm": "diffusion", "vit": "vision transformer", "rnn": "recurrent", "lstm": "lstm", "gan": "adversarial"}


def main():
    course, order, info = load()
    bynum = {v["num"]: k for k, v in info.items() if re.fullmatch(r"\d+\.\d+", str(v.get("num", "")))}
    tw = {i: words(v["title"]) for i, v in info.items()}
    fixes, unsure = 0, []
    for i in order:
        f = P("lessons", i + ".html"); s = open(f, encoding="utf-8").read(); orig = s
        def repl(m):
            nonlocal fixes
            n, name = m.group(1), m.group(2)
            if n not in bynum or not name[:1].isupper() or (words(name) & tw[bynum[n]]):
                return m.group(0)
            q = words(" ".join(ALIAS.get(w.lower().rstrip("s"), w) for w in re.findall(r"[\w-]+", name.replace("&amp;", "and"))))
            scored = sorted(((len(q & tw[c]) / max(1, len(q)), -abs(info[c]["pos"] - info[bynum[n]]["pos"]), c) for c in order
                             if c != i and not c.startswith("cs-") and q & tw[c]), reverse=True)
            if not scored or scored[0][0] < 0.5 or (len(scored) > 1 and scored[1][0] == scored[0][0] and abs(scored[1][1]) < abs(scored[0][1]) * 0 + 0 and False):
                unsure.append(f"{i}: Lesson {n} ({name}) -> no clear match" + (f" (best {info[scored[0][2]]['num']} {info[scored[0][2]]['title'][:50]})" if scored else ""))
                return m.group(0)
            c = scored[0][2]
            tie = [x for x in scored[1:] if x[0] == scored[0][0]]
            fixes += 1
            print(f"  {i}: Lesson {n} ({name}) -> {info[c]['num']} {info[c]['title'][:60]}" + (f"   [tie with {len(tie)}]" if tie else ""))
            return f'<a class="xref" href="#{c}">Lesson {info[c]["num"]}</a> ({name})'
        # only plain text outside tags, links and code
        parts = re.split(r"(<a\b.*?</a>|<code\b.*?</code>|<pre\b.*?</pre>|<[^>]+>)", s, flags=re.S)
        for k in range(0, len(parts), 2):
            parts[k] = re.sub(r"Lesson (\d+\.\d+) \(([^)]{3,80})\)", repl, parts[k])
        s = "".join(parts)
        if s != orig and "--apply" in sys.argv:
            open(f, "w", encoding="utf-8").write(s)
    print(json.dumps({"fixed": fixes, "unsure": len(unsure)}))
    for u in unsure: print("  unsure:", u)


if __name__ == "__main__":
    main()
