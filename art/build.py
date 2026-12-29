"""Builds the profile artwork out of blocks.

  python art/build.py          everything (needs fonttools and the Rubik font)
  python art/build.py --live   only the three stats panels (needs only the gh command)

Letter outlines (Rubik, SIL OFL) and logos (Simple Icons, CC0) are stored in shapes.json.
"""
import base64, collections, datetime as dt, json, math, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
OUT = Path(os.environ.get("OUT", HERE))
USER = "Sarthak-47"
SKIP = {"Cassandra", "Cortex", "Synapse-2.0", "TraderDL", "ChupChapCharlie"}    # built on other people's code, so not counted as my languages

BG, EDGE, INK, SUB = "#120E1C", "#2E2542", "#F6F2FC", "#B9AECB"
RAMP = ["#6D3BEB", "#C22FC9", "#FF3D81", "#FF7A2F", "#FFC83D"]
C = dict(v="#8B5CF6", p="#FF4D8D", o="#FF8A2B", y="#FFC83D", b="#45B8F5", g="#37D39A", w="#F4EFFB",
         k="#2B2140", m="#857A9C", n="#B4703C", r="#FF4B4B", d="#1E4D43")

# ---------- colour ----------
def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]
def mix(a, b, t): return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(rgb(a), rgb(b)))
def lit(c, t): return mix(c, "#FFFFFF", t)
def dim(c, t): return mix(c, "#0A0712", t)
def heat(t):
    t = max(0, min(1, t)) * (len(RAMP) - 1); i = min(int(t), len(RAMP) - 2)
    return mix(RAMP[i], RAMP[i + 1], t - i)

# ---------- lettering ----------
SHAPES = HERE / "shapes.json"
shapes = json.loads(SHAPES.read_text()) if SHAPES.exists() else {"glyphs": {}, "logos": {}}
CHARS = "".join(chr(i) for i in range(32, 127))

def load_shapes():
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    for face, path in (("b", "Rubik-Bold"), ("r", "Rubik-Regular")):
        f = TTFont(f"C:/Windows/Fonts/{path}.ttf"); gs = f.getGlyphSet(); cm = f.getBestCmap(); k = 1000 / f["head"].unitsPerEm
        for ch in CHARS:
            pen = SVGPathPen(gs, ntos=lambda v: f"{v:.0f}"); gs[cm[ord(ch)]].draw(TransformPen(pen, (k, 0, 0, -k, 0, 0)))
            shapes["glyphs"][face + ch] = [pen.getCommands(), round(f["hmtx"][cm[ord(ch)]][0] * k)]
    for p in Path(os.environ["ICONS"]).glob("*.svg"):
        shapes["logos"][p.stem] = re.search(r'<path d="([^"]+)"', p.read_text(encoding="utf-8")).group(1)
    f = TTFont(next(p for p in [*Path("C:/Windows/Fonts").glob("*.ttf"), *Path(os.environ["LOCALAPPDATA"], "Microsoft/Windows/Fonts").glob("*.ttf")]
                    if "brands" in p.name.lower())); gs = f.getGlyphSet()
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}"); gs[f.getBestCmap()[0xF0E1]].draw(TransformPen(pen, (.05, 0, 0, -.05, 1, 20.4)))
    shapes["logos"]["linkedin"] = pen.getCommands()
    SHAPES.write_text(json.dumps(shapes, separators=(",", ":")))

class Art:
    def __init__(s, w, h, label, panel=True):
        s.w, s.h, s.label, s.body, s.css = w, h, label, [], ""
        if panel: s.add(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18" fill="{BG}" stroke="{EDGE}" stroke-width="2"/>')
    def add(s, x): s.body.append(x)
    def width(s, t, size, face="r"): return sum(shapes["glyphs"][face + ch][1] for ch in t) * size / 1000
    def text(s, x, y, t, size, fill=INK, face="r", anchor="start", matrix=None):
        w = s.width(t, size, face); dx = {"start": 0, "middle": -w / 2, "end": -w}[anchor]; k = size / 1000; out = []; at = 0
        for ch in t:
            d, adv = shapes["glyphs"][face + ch]; out.append(shift(d, at)); at += adv
        m = f"translate({x+dx:.1f} {y:.1f})" if not matrix else f"translate({x:.1f} {y:.1f}) matrix({matrix}) translate({dx:.1f} 0)"
        s.add(f'<g transform="{m} scale({k:.4f})" fill="{fill}"><path d="{"".join(out)}"/></g>')
    def save(s, name):
        (OUT / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" viewBox="0 0 {s.w} {s.h}" role="img" aria-label="{s.label}">'
            f'<style>{s.css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{"".join(s.body)}</svg>', encoding="utf-8")

def shift(d, dx):
    """Move a glyph right. A line of text is one path, because browsers can drop tiny separate letters."""
    out = []
    for c, args in re.findall(r"([A-Z])([^A-Z]*)", d):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", args)]
        if c != "V": n = [v + dx if c == "H" or i % 2 == 0 else v for i, v in enumerate(n)]
        out.append(c + " ".join(f"{v:g}" for v in n))
    return "".join(out)

# ---------- blocks ----------
def cube(x, y, s, d, c, top=True, side=True):
    """One block seen from the front, with its lid and right side showing."""
    e = dim(c, .55); o = ""
    if side: o += f'<path d="M{x+s:.1f} {y:.1f}l{d} {-d}v{s}l{-d} {d}Z" fill="{dim(c, .42)}"/>'
    if top: o += f'<path d="M{x:.1f} {y:.1f}l{d} {-d}h{s}l{-d} {d}Z" fill="{lit(c, .42)}"/>'
    return o + f'<rect x="{x:.1f}" y="{y:.1f}" width="{s}" height="{s}" fill="{c}" stroke="{e}" stroke-width=".9"/>'

FONT = {"S": "#### |#    |#    | ### |    #|    #|#### ", "A": " ### |#   #|#   #|#####|#   #|#   #|#   #", "R": "#### |#   #|#   #|#### |# #  |#  # |#   #",
        "T": "#####|  #  |  #  |  #  |  #  |  #  |  #  ", "H": "#   #|#   #|#   #|#####|#   #|#   #|#   #", "K": "#   #|#  # |# #  |##   |# #  |#  # |#   #",
        "I": "###| # | # | # | # | # |###", "N": "#   #|##  #|# # #|#  ##|#   #|#   #|#   #", "G": " ####|#    |#    |#  ##|#   #|#   #| ### "}
FONT["S"] = " ####|#    |#    | ### |    #|    #|#### "

def banner():
    a = Art(880, 386, "Sarthak Singh. I build AI systems, security tools and developer tools."); s, d = 19, 8
    for word, y, start in (("SARTHAK", 48, 0), ("SINGH", 212, 3)):
        rows = [" ".join(FONT[ch].split("|")[j] for ch in word).replace(" ", ".") for j in range(7)]
        for i in range(len(rows[0])):
            col = [r[i] for r in rows]; g = ""
            for j in range(6, -1, -1):
                if col[j] != ".":
                    side = not (i + 1 < len(rows[0]) and rows[j][i + 1] != ".")
                    g += cube(46 + i * s, y + j * s, s, d, heat(i / 40 * .92 + j * .012), not (j and col[j - 1] != "."), True)
            a.add(f'<g class="h" style="animation-delay:{(i+start)*.055-6:.2f}s">{g}</g>')
    x = 46 + 27 * s + 36
    for i, t in enumerate(("I build AI systems,", "security tools and", "developer tools.")): a.text(x, 268 + i * 34, t, 25.5)
    a.css = ".h{animation:h 6s cubic-bezier(.3,0,.3,1) infinite}@keyframes h{0%,14%,100%{transform:translateY(0)}6%{transform:translateY(-15px)}}"
    a.save("banner")

def key(name, label, logo, c):
    w = 212; a = Art(w, 84, label, False); d = 10
    a.add(f'<path d="M3 {d+9}L{d+3} 9H{w-3}V{62+9-d+2}L{w-3-d} 81H3Z" fill="{dim(c,.55)}" stroke="{dim(c,.55)}" stroke-width="4" stroke-linejoin="round"/>')
    a.add('<g class="k">')
    a.add(f'<path d="M4 {d+4}L{d+4} 4H{w-4}L{w-4-d} {d+4}Z" fill="{lit(c,.45)}"/><path d="M{w-4-d} {d+4}L{w-4} 4V60L{w-4-d} 70Z" fill="{dim(c,.4)}"/>'
          f'<rect x="4" y="{d+4}" width="{w-8-d}" height="56" fill="{c}"/><path transform="translate(24 28) scale(1.17)" fill="#fff" d="{shapes["logos"][logo]}"/>')
    a.text(66, 50, label, 23, "#fff", "b"); a.add("</g>")
    a.css = f".k{{animation:k 5s ease-out infinite;animation-delay:{-1.2 if name=='email' else 0}s}}@keyframes k{{0%,12%,100%{{transform:translate(0,0)}}5%{{transform:translate(0,7px)}}}}"
    a.save(name)

# ---------- projects: accent colour, name, blurb, tags ----------
PROJECTS = {
    "argus": ("y", "ARGUS", ["Reads your code, then", "attacks the running app", "to prove what breaks."], ["Python", "TypeScript", "Tauri"]),
    "cartographer": ("b", "Cartographer", ["Draws your architecture", "from the code and catches", "drift in CI."], ["Electron", "React", "ELK"]),
    "converge": ("p", "Converge", ["People and coding agents", "edit the same files", "at the same time."], ["Spring Boot", "React", "Yjs"]),
    "openchalk": ("g", "OpenChalk", ["A free AI tutor that", "talks to you and draws", "on a chalkboard."], ["Next.js", "Python", "Ollama"]),
    "dross": ("o", "Dross", ["Skims the junk out of", "AI-written diffs. No model", "calls anywhere."], ["Rust", "Tree-sitter", "Tauri"]),
    "orion": ("v", "Orion", ["A private voice assistant", "for Windows that runs", "on your own PC."], ["Python", "Ollama", "Whisper"]),
}

def logo(pid):
    """(face colour, drawing) on a 100 x 100 face. The first four are the projects' own logos."""
    if pid == "argus":
        data = base64.b64encode((HERE / "argus-logo.jpg").read_bytes()).decode()
        return "#000000", f'<image width="100" height="100" href="data:image/jpeg;base64,{data}"/>'
    if pid == "cartographer":
        return "#121A2E", ('<linearGradient id="q" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4CBCF2"/><stop offset="1" stop-color="#7FA0F7"/></linearGradient>'
                           '<path fill="url(#q)" fill-rule="evenodd" d="M50 12L88 50L50 88L12 50ZM50 33L33 50L50 67L67 50Z"/><path fill="#65AFF4" d="M50 42L58 50L50 58L42 50Z"/>')
    if pid == "converge":
        return "#FFD400", ('<g transform="translate(-7.6 -6.6) scale(.236)" stroke="#111214"><path d="M334.4 168.2A118 118 0 1 0 334.4 319.8" fill="none" stroke-width="58" stroke-linecap="round"/>'
                           '<circle cx="334" cy="168" r="44" fill="#FF512E" stroke-width="12"/><rect x="294" y="284" width="80" height="80" rx="20" fill="#2952FF" stroke-width="12"/>'
                           '<path d="M388 214L396 236L418 244L396 252L388 274L380 252L358 244L380 236Z" fill="#F7F6EF" stroke-width="8" stroke-linejoin="round"/></g>')
    if pid == "openchalk":
        return "#17382F", '<path transform="translate(-6 -3) scale(3.5)" d="M7 19c4-9 7-9 8-4s3 6 5 1 3-5 5-5" fill="none" stroke="#F6D565" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    if pid == "dross":        # a clean pour with the top layer skimmed off
        return "#2A1A12", ('<path d="M17.6 54A33 33 0 0 0 82.4 54Z" fill="#F5893F"/><path d="M17.6 54A33 33 0 0 0 82.4 54Z" fill="#E0692A" transform="translate(50 54) scale(.66) translate(-50 -54)"/>'
                           '<path class="sk" d="M19.5 43A33 33 0 0 1 80.5 43Z" fill="none" stroke="#F5893F" stroke-width="5" stroke-linejoin="round"/>')
    return "#17142E", ('<circle cx="50" cy="50" r="33" fill="none" stroke="#8B7BFF" stroke-width="5"/>'      # a listening orb with Orion's belt inside
                       '<g fill="#F4EFFB"><circle class="o1" cx="36" cy="59" r="6"/><circle class="o1 o2" cx="50" cy="50" r="7.5"/><circle class="o1 o3" cx="64" cy="41" r="6"/></g>')

def project(pid):
    c, name, blurb, tags = PROJECTS[pid]; col = C[c]; a = Art(440, 232, f"{name}: {' '.join(blurb)}")
    face, mark = logo(pid); x, y, s, d = 27, 41, 108, 12; edge = {"argus": "#C98A22", "converge": "#FFD400"}.get(pid, mix(face, col, .45))
    a.add(f'<path d="M{x} {y+s+4}L{x+d} {y+s-d+4}H{x+s+d}L{x+s} {y+s+4}Z" fill="#07050C"/>'
          f'<g class="t"><path d="M{x} {y}l{d} {-d}h{s}l{-d} {d}Z" fill="{lit(edge,.3)}"/><path d="M{x+s} {y}l{d} {-d}v{s}l{-d} {d}Z" fill="{dim(edge,.4)}"/>'
          f'<rect x="{x}" y="{y}" width="{s}" height="{s}" fill="{face}"/><g transform="translate({x} {y}) scale({s/100})">{mark}</g></g>')
    a.text(174, 60, name, 30, INK, "b")
    for i, t in enumerate(blurb): a.text(175, 92 + i * 25, t, 18.5, "#DAD2E8")
    x = 27
    for t in tags:
        w = a.width(t, 16) + 26; a.add(f'<rect x="{x}" y="177" width="{w:.0f}" height="32" rx="6" fill="{mix(BG, col, .16)}" stroke="{mix(BG, col, .55)}"/>')
        a.text(x + w / 2, 198.5, t, 16, lit(col, .45), "r", "middle"); x += w + 9
    a.css = (f".t{{animation:t 6s ease-in-out infinite;animation-delay:{-list(PROJECTS).index(pid)*.9:.1f}s}}@keyframes t{{0%,24%,100%{{transform:translate(0,0)}}12%{{transform:translate(0,-9px)}}}}"
             ".sk{animation:sk 3.6s ease-in-out infinite}@keyframes sk{50%{transform:translateY(-6px)}}.o1{animation:o1 2.4s ease-in-out infinite}.o2{animation-delay:-.6s}.o3{animation-delay:-1.2s}@keyframes o1{50%{opacity:.35}}")
    a.save(pid)

# ---------- isometric ----------
def slab(ox, oy, a, x0, y0, x1, y1, z0, z1, c, extra="", top=None):
    P = lambda x, y, z: f"{ox+(x-y)*a:.1f} {oy+(x+y)*a/2-z:.1f}"
    return (f'<path d="M{P(x0,y1,z1)}L{P(x1,y1,z1)}L{P(x1,y1,z0)}L{P(x0,y1,z0)}Z" fill="{dim(c,.28)}"/>'
            f'<path d="M{P(x1,y1,z1)}L{P(x1,y0,z1)}L{P(x1,y0,z0)}L{P(x1,y1,z0)}Z" fill="{dim(c,.52)}"/>'
            f'<path {extra} d="M{P(x0,y0,z1)}L{P(x1,y0,z1)}L{P(x1,y1,z1)}L{P(x0,y1,z1)}Z" fill="{top or lit(c,.18)}"/>')

STACK = [("languages", "Languages", "v", "python:Python typescript:TypeScript javascript:JavaScript rust:Rust go:Go openjdk:Java cplusplus:C++ c:C"),
         ("ai", "AI and data", "p", "pytorch:PyTorch tensorflow:TensorFlow keras:Keras scikitlearn:scikit-learn huggingface:Hugging_Face ollama:Ollama pandas:pandas numpy:NumPy"),
         ("apps", "Apps and APIs", "o", "react:React nextdotjs:Next.js nodedotjs:Node.js tauri:Tauri electron:Electron fastapi:FastAPI springboot:Spring_Boot express:Express"),
         ("storage", "Storage and shipping", "y", "postgresql:PostgreSQL mysql:MySQL redis:Redis mongodb:MongoDB sqlite:SQLite docker:Docker kubernetes:Kubernetes githubactions:GitHub_Actions")]
STACK = [(i, n, c, [t.replace("_", " ").split(":") for t in tools.split()]) for i, n, c, tools in STACK]
BRAND = dict(python="#6CB4F0", typescript="#5AA2F0", javascript="#F7DF1E", rust="#F2A17B", go="#3CCBEE", openjdk="#FF9D4D", cplusplus="#6FA8E8", c="#B4C6DC", pytorch="#FF6A4D",
             tensorflow="#FF9A2E", keras="#FF5A5A", scikitlearn="#F9A03F", huggingface="#FFD21E", ollama="#FFFFFF", pandas="#B49BFF", numpy="#6FC3F0", react="#61DAFB", nextdotjs="#FFFFFF",
             nodedotjs="#7CC76A", tauri="#FFC131", electron="#8FE0EE", fastapi="#2BD0B4", springboot="#7FD04B", express="#FFFFFF", postgresql="#7FA9F5", mysql="#6FB3D6", mongodb="#58C06A",
             sqlite="#6DB9EA", redis="#FF5B4F", docker="#4AA8FF", kubernetes="#6D97FF", githubactions="#5AA9FF")

def keyboard():
    count = sum(len(t) for *_, t in STACK); a = 65; ox, oy = 304, 62
    A = Art(880, 506, f"A keyboard with {count} keys, one logo on each")
    A.add(slab(ox, oy, a, -.2, -.2, 8.2, 4.2, -34, -6, "#3A2F52"))
    for r, (_, _, c, tools) in enumerate(STACK):
        for i, (l, _) in enumerate(tools):
            cx, cy = ox + (i - r) * a, oy + (i + r + 1) * a / 2 - 26; delay = f'style="animation-delay:{(i+r)*.13-7:.2f}s"'
            A.add(f'<g class="p" {delay}>' + slab(ox, oy, a, i + .045, r + .045, i + .955, r + .955, 0, 26, C[c], top="#241B36")
                  + slab(ox, oy, a, i + .045, r + .045, i + .955, r + .955, 26, 26, C[c], f'class="g" {delay}', BRAND[l])
                  + f'<path transform="translate({cx:.1f} {cy:.1f}) matrix(1.72 .86 -1.72 .86 0 0) translate(-12 -12)" fill="{BRAND[l]}" d="{shapes["logos"][l]}"/></g>')
    A.text(846, 80, f"{count} tools", 54, INK, "b", "end"); A.text(846, 110, "I build with", 21, "#D8D0E6", "r", "end")
    for r, (_, name, c, _) in enumerate(STACK): A.add(cube(32, 366 + r * 33, 17, 6, C[c])); A.text(66, 381 + r * 33, name, 21, INK, "b")
    A.css = (".p{animation:p 7s ease-out infinite}@keyframes p{0%,11%,100%{transform:translateY(0)}5%{transform:translateY(19px)}}"
             ".g{opacity:0;animation:g 7s ease-out infinite}@keyframes g{0%,16%,100%{opacity:0}5%{opacity:.42}}")
    A.save("stack-keyboard")

def tools(sid, name, c, items):
    A = Art(440, 236, f"{name}: {', '.join(n for _, n in items)}"); col = C[c]
    A.add(cube(27, 27, 18, 6, col)); A.text(62, 44, name, 25, INK, "b"); x, y, h, size = 27, 66, 42, 17
    for l, n in items:
        w = A.width(n, size) + 53
        if x + w > 415: x = 27; y += h + 9
        A.add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="7" fill="{mix(BG, BRAND[l], .1)}" stroke="{mix(BG, BRAND[l], .42)}" stroke-width="1.2"/>'
              f'<path transform="translate({x+12:.1f} {y+10.5}) scale(.875)" fill="{BRAND[l]}" d="{shapes["logos"][l]}"/>')
        A.text(x + 41, y + 27, n, size, "#F0EAF8"); x += w + 8
    assert y + h < 226, (name, y)
    A.save(f"stack-{sid}")

# ---------- live stats ----------
def gql(q): return json.loads(subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True, encoding="utf-8", check=True).stdout)["data"]["user"]

def city():
    cal = gql('{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}}}}' % USER)["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]; days = [d for w in weeks for d in w["contributionDays"]]; peak = max(days, key=lambda d: d["contributionCount"]); top = max(peak["contributionCount"], 1)
    run = best = 0
    for d in days: run = run + 1 if d["contributionCount"] else 0; best = max(best, run)
    active = sum(d["contributionCount"] > 0 for d in days); total = f'{cal["totalContributions"]:,}'
    months = collections.Counter()
    for d in days: months[d["date"][:7]] += d["contributionCount"]
    month, most = months.most_common(1)[0]
    A = Art(880, 520, f"{total} contributions in the past year, drawn as a city. Longest streak {best} days."); a = 13.55; ox, oy = 128, 92
    A.add(slab(ox, oy, a, -.5, -.5, len(weeks) + .5, 7.5, -12, 0, "#33284A")); seen = None
    for x, w in enumerate(weeks):
        g = ""
        for d in w["contributionDays"]:
            y, n = d["weekday"], d["contributionCount"]; t = math.sqrt(n / top)
            g += slab(ox, oy, a, x + .07, y + .07, x + .93, y + .93, 0, 6 + 104 * t if n else 2, heat(t * 1.05) if n else "#2A2140")
        A.add(f'<g class="c" style="animation-delay:{x*.07-8:.2f}s">{g}</g>')
        m = w["contributionDays"][0]["date"][:7]
        if m != seen and x < len(weeks) - 2 and w["contributionDays"][0]["date"][8:] <= "07":
            A.text(ox + (x - 8.6) * a, oy + (x + 8.6) * a / 2 + 14, dt.date.fromisoformat(w["contributionDays"][0]["date"]).strftime("%b"), 17, SUB, "r", matrix="1 .5 -1 .5 0 0")
        seen = m
    A.text(846, 78, total, 62, INK, "b", "end"); A.text(846, 108, "contributions in the past year", 19, "#D2C9E2", "r", "end")
    for i, (n, t) in enumerate(((f"{best} days", "longest streak"), (f"{active} days", "active this year"), (f"{most} in {dt.date.fromisoformat(month + '-01'):%B}", "best month"))):
        y = 362 + i * 54; A.add(cube(32, y - 17, 17, 6, RAMP[[0, 2, 4][i]])); A.text(66, y, n, 25, INK, "b"); A.text(66, y + 21, t, 17.5, "#D8D0E6")
    A.css = ".c{animation:c 8s cubic-bezier(.3,0,.3,1) infinite}@keyframes c{0%,12%,100%{transform:translateY(0)}5%{transform:translateY(-11px)}}"
    A.save("city")

DIGITS = {"0": " ### |#   #|#   #|#   #|#   #|#   #| ### ", "1": " # |## | # | # | # | # |###", "2": " ### |#   #|    #|   # |  #  | #   |#####", "3": "#### |    #|    #| ### |    #|    #|#### ",
          "4": "#   #|#   #|#   #|#####|    #|    #|    #", "5": "#####|#    |#### |    #|    #|#   #| ### ", "6": " ### |#    |#    |#### |#   #|#   #| ### ", "7": "#####|    #|   # |   # |  #  |  #  |  #  ",
          "8": " ### |#   #|#   #| ### |#   #|#   #| ### ", "9": " ### |#   #|#   #| ####|    #|    #| ### ", ",": "  |  |  |  |  | #|# ", "K": FONT["K"]}
# My own projects, counted for lines and tests. Team work and code built on other projects is left out.
MINE = "ARGUS crtgrphr Converge OpenChalk Dross Orion Kerberon Mimir Taper-Razorpay Apex-Workspace".split()
CODE = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".rs", ".go", ".java"}
TEST = re.compile(r"^\s*(?:async )?def test_|^\s*(?:it|test)(?:\.each\([^\n]*\))?\(|#\[(?:tokio::)?test\]|^func Test|@Test\b", re.M)

def measure():
    """(non-blank lines of code, tests) across MINE, from fresh shallow clones."""
    def one(repo):
        d = Path(tmp, repo); subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{USER}/{repo}.git", str(d)], check=True)
        n = t = 0
        for f in subprocess.run(["git", "-C", str(d), "ls-files"], capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines():
            if Path(f).suffix in CODE and not re.search(r"node_modules|/dist/|vendor|\.min\.|\.gen\.|generated", f) and (d / f).is_file():
                x = (d / f).read_text(encoding="utf-8", errors="ignore"); n += sum(1 for l in x.splitlines() if l.strip()); t += len(TEST.findall(x))
        return n, t
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, ThreadPoolExecutor(5) as pool:
        got = list(pool.map(one, MINE))
    return sum(n for n, _ in got), sum(t for _, t in got)

def numbers():
    code, tests = measure()
    releases = sum(r["releases"]["totalCount"] for r in gql('{user(login:"%s"){repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{name releases{totalCount}}}}}' % USER)["repositories"]["nodes"] if r["name"] not in SKIP)
    cells = [(f"{code // 1000}K", "lines of code", 0, .3), (f"{tests:,}", "tests written", .36, .68), (f"{releases:,}", "releases shipped", .74, 1)]
    A = Art(880, 176, ", ".join(f"{n} {t}" for n, t, _, _ in cells)); s, d = 11, 5
    grids = [[".".join(DIGITS[ch].split("|")[j].replace(" ", ".") for ch in n) for j in range(7)] for n, _, _, _ in cells]
    widths = [max(len(g[0]) * s + d, A.width(t, 21)) for g, (_, t, _, _) in zip(grids, cells)]; gap = (812 - sum(widths)) / (len(cells) - 1); x = 34; at = 0
    for g, w, (_, label, h0, h1) in zip(grids, widths, cells):
        for i in range(len(g[0])):
            c = heat(h0 + (h1 - h0) * i / len(g[0])); o = ""
            for j in range(6, -1, -1):
                if g[j][i] != ".": o += cube(x + i * s, 33 + j * s, s, d, c, not (j and g[j - 1][i] != "."), True)
            A.add(f'<g class="h" style="animation-delay:{at*.06-6:.2f}s">{o}</g>'); at += 1
        A.text(x, 143, label, 21, "#E4DDF0"); x += w + gap
    A.css = ".h{animation:h 6s cubic-bezier(.3,0,.3,1) infinite}@keyframes h{0%,14%,100%{transform:translateY(0)}6%{transform:translateY(-10px)}}"
    A.save("numbers")

LANG = {"TypeScript": "#4C9BF5", "Python": "#FFC83D", "JavaScript": "#FF8A2B", "Java": "#FF4B4B", "Rust": "#C22FC9", "Go": "#37D3C5", "Other": "#857A9C"}
def languages():
    c = collections.Counter()
    for r in gql('{user(login:"%s"){repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{name languages(first:20){edges{size node{name}}}}}}}' % USER)["repositories"]["nodes"]:
        if r["name"] in SKIP: continue
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            if n != "Jupyter Notebook": c[n if n in LANG else "Other"] += e["size"]     # notebooks store their output, which drowns out real code
    total = sum(c.values()); N = 50; order = [n for n, _ in c.most_common() if n != "Other"] + ["Other"]
    share = {n: c[n] / total * N for n in order}; blocks = {n: int(share[n]) for n in order}
    for n in sorted(order, key=lambda n: share[n] % 1, reverse=True)[:N - sum(blocks.values())]: blocks[n] += 1
    A = Art(880, 156, "Languages in my public repos: " + ", ".join(f"{n} {c[n]/total:.0%}" for n in order)); x = 34; s = 16
    for i, n in enumerate(sum(([n] * blocks[n] for n in order), [])):
        A.add(f'<g class="l" style="animation-delay:{i*.05-5:.2f}s">{cube(x+i*s, 60, s, 7, LANG[n])}{cube(x+i*s, 44, s, 7, LANG[n]) }</g>')
    w = [A.width(f"{n} {c[n]/total:.0%}", 16.5) + 21 for n in order]; gap = (812 - sum(w)) / (len(w) - 1)
    for n, wi in zip(order, w):
        A.add(f'<rect x="{x:.1f}" y="107" width="13" height="13" fill="{LANG[n]}"/>'); A.text(x + 21, 119, f"{n} {c[n]/total:.0%}", 16.5, "#E4DDF0"); x += wi + gap
    A.css = ".l{animation:l 5s ease-in-out infinite}@keyframes l{0%,14%,100%{transform:translateY(0)}7%{transform:translateY(-10px)}}"
    A.save("languages")

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if "--live" not in sys.argv:
        if "ICONS" in os.environ: load_shapes()
        banner(); keyboard(); [tools(*x) for x in STACK]; key("linkedin", "LinkedIn", "linkedin", "#2B7BE4"); key("email", "Email", "gmail", "#F0523D")
        for p in PROJECTS: project(p)
    numbers(); city(); languages()
