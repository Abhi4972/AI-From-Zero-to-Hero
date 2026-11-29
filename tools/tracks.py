"""tracks.py: turn the routes in lesson 0.0 ("Choose your path") into learning tracks the site can follow.

Reads the route table in lessons/l0001.html (rows A to H: who it is for, and which phases, lesson ranges and lessons
it covers), works out each route's lessons, and writes:
  data/course.json      each lesson's "paths": the tracks it belongs to
  engine/course.js      the track names, between the /*TRACKS*/ markers
The site counts progress, hours and "next lesson" on the chosen track and shows other lessons faded.

    python3 tools/tracks.py          then tools/build.py
"""
import json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)


# How each route is shown: role name, what you will be able to do, colour, icon. The route's lessons and "who it is
# for" come from lesson 0.0. ORDER is the order of the cards, from first steps to specialist roles.
ROLES = {
    "all": ["Whole course", "Browse freely; progress counts every lesson", "#8a8175", "grid"],
    "B": ["Complete beginner", "Write Python, read the maths and train your first models; then move on to the full path", "#4f9a5e", "sprout"],
    "A": ["AI engineer: the full path", "Build AI systems end to end, from the maths to agents in production", "#d9774a", "route"],
    "I": ["Data scientist", "Build, explain and ship models on tabular data, including recommenders and MLOps", "#3f7cc9", "chart"],
    "J": ["Model researcher", "Understand models from the inside: architectures, training, RL, interpretability, GPU kernels", "#8a5cc2", "flask"],
    "C": ["Software engineer moving to LLMs", "Understand transformers, then build, serve and secure LLM applications", "#c2507a", "switch"],
    "D": ["Agent builder", "Ship tool-using agents with retrieval, LangGraph and MCP, ready for production", "#e0a32e", "bolt"],
    "G": ["ML platform and MLOps engineer", "Run models and LLM applications reliably: pipelines, serving, monitoring, cost", "#2b9aa0", "gear"],
    "F": ["Forward deployed engineer", "Scope, build and roll out Claude-based systems inside a customer's organisation", "#b5543a", "rocket"],
    "H": ["Snowflake data and AI engineer", "Build governed AI on Snowflake: Cortex functions, Search, Agents, ML and operations", "#29a3d6", "snow"],
    "E": ["Leader or non-coder", "Decide well about AI: what it can do, what it costs, where it fails, how to govern it", "#6b7a8f", "compass"],
}
ORDER = ["B", "A", "I", "J", "C", "D", "G", "F", "H", "E"]


def main():
    course = json.load(open(P("data", "course.json"), encoding="utf-8"))
    order = [(i, ch, l) for i, p in enumerate(course, 1) for ch in p["chapters"] for l in ch["lessons"]]
    pos = {l["id"]: k for k, (_, _, l) in enumerate(order)}
    s = open(P("lessons", "l0001.html"), encoding="utf-8").read()
    tracks, names = {}, {}
    for row in re.finditer(r"<tr>\n<td>([A-Z]) · (.*?)</td>\n<td>(.*?)</td>\n<td>(.*?)</td>", s, re.S):
        key, name, who, how = row.groups()
        ids = set()
        if key == "A":                                         # phases 0 to 21, with their cheat sheets
            ids = {l["id"] for _, ch, l in order if str(ch["code"]).isdigit() and int(ch["code"]) <= 21}
        for a, b in re.findall(r'href="#([^"]+)"[^>]*>[^<]*</a> to <a[^>]*href="#([^"]+)"', how):
            if a in pos and b in pos:                           # lesson ranges; "Phase 3 to Phase 10" is handled below
                ids |= {l["id"] for _, _, l in order[pos[a]:pos[b] + 1]}
        for ph in re.findall(r'href="#(ph-[\w-]+)"', how):
            ids |= {l["id"] for _, ch, l in order if ch["id"] == ph}
        ids |= {x for x in re.findall(r'href="#([^"]+)">Lesson', how) if x in pos}
        m = re.match(r"Phases (\d+) to (\d+)", re.sub(r"<[^>]+>", "", how))   # route J: "Phases 3 to 10 in order"
        if m and key != "A":
            lo, hi = int(m.group(1)), int(m.group(2))
            ids |= {l["id"] for _, ch, l in order if str(ch["code"]).isdigit() and lo <= int(ch["code"]) <= hi}
        m = re.search(r"Parts (\d+) to (\d+)", how)                # route C: "then Parts 4 to 6"
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            ids |= {l["id"] for part, _, l in order if lo <= part <= hi}
        if key == "B":                                         # the on-ramp is the beginner lessons inside those ranges
            ids = {i for i in ids if re.match(r"l2[1-4]", i)}
        tracks[key] = ids
        names[key] = re.sub(r"<[^>]+>", "", who).strip()
    for _, _, l in order:
        l["paths"] = [k for k in tracks if l["id"] in tracks[k]] or ["-"]
    json.dump(course, open(P("data", "course.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    js = open(P("engine", "course.js"), encoding="utf-8").read()
    out = {"all": ROLES["all"][:1] + ["You would rather choose your own way through every phase"] + ROLES["all"][1:]}
    for k in ORDER:
        if k in names:
            out[k] = ROLES[k][:1] + [names[k]] + ROLES[k][1:]
    lit = "/*TRACKS*/ " + json.dumps(out, ensure_ascii=False) + " /*END TRACKS*/"
    js = re.sub(r"/\*TRACKS\*/.*?/\*END TRACKS\*/", lambda _: lit, js, flags=re.S)
    open(P("engine", "course.js"), "w", encoding="utf-8").write(js)
    mins = {l["id"]: l["min"] for _, _, l in order}
    print(json.dumps({k: [len(v), round(sum(mins[i] for i in v) / 60)] for k, v in tracks.items()}))


if __name__ == "__main__":
    main()
