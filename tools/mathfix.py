"""mathfix.py: render maths that the lesson converter left as raw LaTeX.

The converter renders $...$ in running text, but maths inside table cells, callout lists and a few other blocks
was left as source text such as "$\\sqrt{d_k}$". This finds those spans in lessons/*.html (outside code, scripts,
SVG and maths that is already rendered) and replaces them with KaTeX HTML from the same KaTeX version the site
ships (0.16.11, installed under tools/node). It changes no words, only how the maths is drawn.

    python3 tools/mathfix.py            # fix in place, print a summary
    python3 tools/mathfix.py --check    # report only; exit 1 if anything is left

Needs: cd tools/node && npm install   (katex@0.16.11)
"""
import html, json, os, re, subprocess, sys

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = os.path.abspath(ARGS[0] if ARGS else os.path.join(os.path.dirname(__file__), ".."))
NODE_DIR = next((d for d in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "node"), os.path.join(ROOT, "tools", "node"))
                 if os.path.isdir(os.path.join(d, "node_modules", "katex"))), os.path.join(ROOT, "tools", "node"))
SKIP = re.compile(r"<(pre|code|script|style|svg|textarea)\b.*?</\1>", re.S)
TEXT = re.compile(r">([^<]+)<")
MATH = re.compile(r"\$\$(.+?)\$\$|(?<![\\$\w])\$(?!\s)([^$\n]{1,200}?)(?<!\s)\$(?![\w$])")


def is_tex(body):
    """True when a $...$ span is maths, not two prices."""
    return bool(re.search(r"\\[A-Za-z]+|[_^]|[{}]", body) or re.fullmatch(r"[A-Za-z]('|[0-9])?", body))


def spans(segment):
    out = []
    for m in MATH.finditer(segment):
        body = m.group(1) if m.group(1) is not None else m.group(2)
        if is_tex(html.unescape(body)):
            out.append((m.start(), m.end(), html.unescape(body), m.group(1) is not None))
    return out


def render(exprs):
    js = ("const k=require('katex');let d='';process.stdin.on('data',c=>d+=c).on('end',()=>{"
          "const a=JSON.parse(d);console.log(JSON.stringify(a.map(([t,disp])=>{try{return k.renderToString(t,"
          "{output:'html',displayMode:disp,throwOnError:true,strict:'ignore'})}catch(e){return null}})))})")
    r = subprocess.run(["node", "-e", js], input=json.dumps(exprs), capture_output=True, text=True, cwd=NODE_DIR)
    if r.returncode:
        raise SystemExit("mathfix: node/katex failed: " + r.stderr[-400:])
    return json.loads(r.stdout)


def process(path, check):
    s = open(path, encoding="utf-8").read()
    keep = {}
    def mask(m):
        k = f"\x00{len(keep)}\x00"; keep[k] = m.group(0); return k
    masked = SKIP.sub(mask, s)
    found = []
    for m in TEXT.finditer(masked):
        for a, b, body, disp in spans(m.group(1)):
            found.append((m.start(1) + a, m.start(1) + b, body, disp))
    if check or not found:
        return found, 0
    rendered = render([[b, d] for _, _, b, d in found])
    out, last, n = [], 0, 0
    for (a, b, body, disp), h in zip(found, rendered):
        if h is None:
            continue                                      # leave anything KaTeX cannot parse as it was
        out += [masked[last:a], h]; last = b; n += 1
    out.append(masked[last:])
    t = "".join(out)
    for k, v in keep.items():
        t = t.replace(k, v)
    open(path, "w", encoding="utf-8").write(t)
    return found, n


def main():
    check = "--check" in sys.argv
    if not check and not os.path.isdir(os.path.join(NODE_DIR, "node_modules", "katex")):
        print("mathfix: katex not installed in tools/node; skipped (run: cd tools/node && npm install)")
        return 0
    files = sorted(f for f in os.listdir(os.path.join(ROOT, "lessons")) if f.endswith(".html"))
    total = fixed = 0; left = {}
    for f in files:
        found, n = process(os.path.join(ROOT, "lessons", f), check)
        total += len(found); fixed += n
        if len(found) > n:
            left[f] = [x[2] for x in found][:3]
    print(json.dumps({"raw_maths_found": total, "rendered": fixed, "files_with_raw_maths": len(left)}))
    if check and left:
        for f, ex in list(left.items())[:20]:
            print(" ", f, ex)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
