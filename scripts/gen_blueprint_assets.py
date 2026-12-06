#!/usr/bin/env python3
"""Blueprint drawings for README.md and the 3D site (docs/index.html).

    python scripts/gen_blueprint_assets.py

Writes docs/assets/blueprint/<name>-light.svg and <name>-dark.svg (paper and cyanotype), plus cluster.stl.
GitHub shows README images without JavaScript, so these are plain SVG with CSS keyframes and SMIL only.
Every number drawn in is a measured one: eval/results/*-test-*.json, runs/audit.jsonl and the 6 Dec 2026 live call."""
from __future__ import annotations

import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "assets" / "blueprint"
FONT = "ui-monospace,'SF Mono','Cascadia Mono','Segoe UI Mono',Consolas,'Liberation Mono',Menlo,monospace"
REV = "e51bb81"

THEMES = {
    "light": {"bg": "#f2efe6", "minor": "#e5e0d2", "major": "#d6cfbb", "line": "#1d4f91", "ink": "#13233d",
              "muted": "#5d6b80", "red": "#b8322a", "redfill": "#f4d6cf", "green": "#2c7a4b",
              "fill": "#f8f6f0", "fill2": "#ebe7db", "fill3": "#ded8c7"},
    "dark": {"bg": "#0f3866", "minor": "#164479", "major": "#1f538f", "line": "#e6f0ff", "ink": "#f5f9ff",
             "muted": "#a9c3e8", "red": "#ff9d8f", "redfill": "#5b2b45", "green": "#97e8b8",
             "fill": "#123f72", "fill2": "#184b85", "fill3": "#1d5596"},
}

BASE_CSS = """
.dr{stroke-dasharray:1;stroke-dashoffset:1;animation:dr 1.6s cubic-bezier(.55,.1,.25,1) forwards}
.fi{opacity:0;animation:fi .8s ease-out .6s forwards}
@keyframes dr{to{stroke-dashoffset:0}}
@keyframes fi{to{opacity:1}}
.lp{animation-duration:12s;animation-iteration-count:infinite;animation-timing-function:linear}
@media (prefers-reduced-motion:reduce){.dr{stroke-dashoffset:0;animation:none}.fi{opacity:1;animation:none}
.lp,.wv,.ch{animation:none!important}.bar{animation:none!important;transform:none!important}}
"""

DEFS = """<defs>
<pattern id="pg1" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M12 0H0V12" fill="none" stroke="§minor§" stroke-width=".6"/></pattern>
<pattern id="pg2" width="60" height="60" patternUnits="userSpaceOnUse"><rect width="60" height="60" fill="url(#pg1)"/><path d="M60 0H0V60" fill="none" stroke="§major§" stroke-width=".9"/></pattern>
<pattern id="ph" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="§fill2§"/><path d="M0 0V7" stroke="§line§" stroke-width=".8" opacity=".45"/></pattern>
<pattern id="ph2" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="§fill3§"/><path d="M0 0V5" stroke="§line§" stroke-width=".8" opacity=".55"/></pattern>
<pattern id="phr" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><rect width="6" height="6" fill="§redfill§"/><path d="M0 0V6" stroke="§red§" stroke-width="1.1"/></pattern>
<pattern id="pxr" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="§redfill§"/><path d="M0 0V7M0 0H7" stroke="§red§" stroke-width="1"/></pattern>
<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1.5L10 5L0 8.5z" fill="§line§"/></marker>
<marker id="arrR" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1.5L10 5L0 8.5z" fill="§red§"/></marker>
</defs>"""


# ---- small drawing helpers ------------------------------------------------------------------
def T(x, y, s, size=12, color="ink", anchor="start", weight=None, ls=None, cls=None, extra=""):
    a = [f'x="{x:.1f}"', f'y="{y:.1f}"', f'font-size="{size}"', f'fill="§{color}§"']
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if weight:
        a.append(f'font-weight="{weight}"')
    if ls:
        a.append(f'letter-spacing="{ls}"')
    if cls:
        a.append(f'class="{cls}"')
    if extra:
        a.append(extra)
    return f"<text {' '.join(a)}>{escape(s, quote=False)}</text>"


def P(points, close=True) -> str:
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return d + (" Z" if close else "")


def ln(d, color="line", w=1.0, dash=None, marker=None, extra="") -> str:
    a = f' stroke-dasharray="{dash}"' if dash else ""
    m = f' marker-end="url(#{marker})"' if marker else ""
    return f'<path d="{d}" fill="none" stroke="§{color}§" stroke-width="{w}" stroke-linecap="round"{a}{m} {extra}/>'


def drawn(d, color="line", w=1.3, delay=0.0) -> str:
    return (f'<path d="{d}" fill="none" stroke="§{color}§" stroke-width="{w}" stroke-linejoin="round" '
            f'stroke-linecap="round" pathLength="1" class="dr" style="animation-delay:{delay:.2f}s"/>')


def rect(x, y, w, h, fill="§bg§", color="line", sw=1.2, extra="") -> str:
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" '
            f'stroke="§{color}§" stroke-width="{sw}" {extra}/>')


def head(w, h, title, css="") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="{FONT}" role="img" aria-label="{escape(title)}">\n<title>{escape(title)}</title>\n'
            f"<style>{BASE_CSS}{css}</style>\n{DEFS}\n")


def frame(w, h, label) -> list[str]:
    m = 12
    out = [f'<rect width="{w}" height="{h}" fill="§bg§"/>',
           f'<rect x="{m}" y="{m}" width="{w - 2 * m}" height="{h - 2 * m}" fill="url(#pg2)"/>',
           rect(m, m, w - 2 * m, h - 2 * m, "none", "line", 1.8),
           rect(m + 6, m + 6, w - 2 * m - 12, h - 2 * m - 12, "none", "line", .6)]
    for i in range(1, 8):          # zone ticks, like a drawing sheet
        x = m + (w - 2 * m) * i / 8
        out.append(ln(f"M{x:.1f} {m}V{m + 6}M{x:.1f} {h - m - 6}V{h - m}", "line", .8))
    for i in range(1, 4):
        y = m + (h - 2 * m) * i / 4
        out.append(ln(f"M{m} {y:.1f}H{m + 6}M{w - m - 6} {y:.1f}H{w - m}", "line", .8))
    out.append(T(m + 22, m + 30, label, 11, "muted", ls=2.2))
    return out


def title_block(x, y, rows) -> list[str]:
    """rows: list of rows, each a list of (label, value, width)."""
    out, rh = [], 32
    total_w = sum(c[2] for c in rows[0])
    out.append(rect(x, y, total_w, rh * len(rows), "§bg§", "line", 1.4))
    for r, row in enumerate(rows):
        cx = x
        for label, value, cw in row:
            out.append(rect(cx, y + r * rh, cw, rh, "none", "line", .7))
            out.append(T(cx + 6, y + r * rh + 11, label, 7.5, "muted", ls=1.2))
            out.append(T(cx + 6, y + r * rh + 25, value, 11, "ink", weight=700, ls=.6))
            cx += cw
    return out


def balloon(n, bx, by, ax, ay) -> str:
    return (ln(f"M{ax:.1f} {ay:.1f} L{bx:.1f} {by:.1f}", "line", .9) +
            f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="2.2" fill="§line§"/>'
            f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="11" fill="§bg§" stroke="§line§" stroke-width="1.2"/>' +
            T(bx, by + 4, str(n), 11, "line", "middle", 700))


# ---- sheet 1: hero / general arrangement ------------------------------------------------------
def hero() -> str:
    W, H = 1280, 640
    cx, cy, s = 876, 230, 34

    def p(x, y, z):
        return (cx + (x - y) * 0.8660254 * s, cy + (x + y) * 0.5 * s - z * s)

    def faces(x, y, z, w, d, h):
        top = [p(x, y, z + h), p(x + w, y, z + h), p(x + w, y + d, z + h), p(x, y + d, z + h)]
        left = [p(x, y + d, z), p(x + w, y + d, z), p(x + w, y + d, z + h), p(x, y + d, z + h)]
        right = [p(x + w, y, z), p(x + w, y + d, z), p(x + w, y + d, z + h), p(x + w, y, z + h)]
        return left, right, top

    def block(b, fills=("§fill§", "url(#ph)", "url(#ph2)"), delay=0.0):
        out = []
        for pts_, f in zip(faces(*b), (fills[1], fills[2], fills[0])):
            out.append(f'<path d="{P(pts_)}" fill="{f}" class="fi" style="animation-delay:{delay + .45:.2f}s"/>')
            out.append(drawn(P(pts_), "line", 1.3, delay))
        return "".join(out)

    def overlay(b, fill, color, cls):
        out = [f'<g class="lp {cls}">']
        for pts_ in faces(*b):
            out.append(f'<path d="{P(pts_)}" fill="{fill}" stroke="§{color}§" stroke-width="1.6" stroke-linejoin="round"/>')
        out.append("</g>")
        return "".join(out)

    css = """
.kOk{animation-name:kOk;opacity:0}.kFault{animation-name:kFault;opacity:0}.kCon{animation-name:kCon;opacity:0}
.kHeal{animation-name:kHeal;opacity:1}.kRed{animation-name:kRed;opacity:0}.kTr{animation-name:kTr}
@keyframes kOk{0%,17%{opacity:1}19%,98%{opacity:0}100%{opacity:1}}
@keyframes kFault{0%,19%{opacity:0}21%,47%{opacity:1}49%,100%{opacity:0}}
@keyframes kCon{0%,49%{opacity:0}51%,72%{opacity:1}74%,100%{opacity:0}}
@keyframes kHeal{0%,74%{opacity:0}76%,97%{opacity:1}99%,100%{opacity:0}}
@keyframes kRed{0%,19%{opacity:0}21%{opacity:1}24%{opacity:.3}27%{opacity:1}30%{opacity:.3}33%{opacity:1}36%{opacity:.3}
39%{opacity:1}42%{opacity:.3}45%{opacity:1}50%,72%{opacity:.75}75%,100%{opacity:0}}
@keyframes kTr{0%,17%{opacity:1}20%,76%{opacity:0}79%,100%{opacity:1}}
.wv{transform-box:fill-box;transform-origin:center;animation:wv 1.1s ease-in-out infinite}
@keyframes wv{0%,100%{transform:scaleY(.3)}50%{transform:scaleY(1)}}
"""
    o = [head(W, H, "OnCall Voice SRE: general arrangement, animated", css)]
    o += frame(W, H, f"OVS-001 · GENERAL ARRANGEMENT · REV {REV}")

    # left column: title, claims, measured numbers, the spoken yes
    o.append(T(50, 148, "ONCALL", 76, "ink", weight=700, ls=3))
    o.append(T(50, 226, "VOICE SRE", 76, "line", weight=700, ls=3))
    o.append(ln("M52 250 H500", "line", 1, marker="arr", extra='marker-start="url(#arr)"'))
    o.append(ln("M52 243V257M500 243V257", "line", .8))
    o.append(T(276, 270, "one call: alert → diagnosis → spoken yes → verified", 11, "muted", "middle"))
    for i, s_ in enumerate(["Answers the 3 am page in Hinglish, in the browser.",
                            "Touches the cluster only after “haan apply kar do”.",
                            "Proves every fix: rollout, pods Ready, 20-req SLO."]):
        y = 312 + i * 27
        o.append(f'<rect x="52" y="{y - 9}" width="7" height="7" fill="§line§"/>')
        o.append(T(70, y, s_, 15.5, "ink"))
    stats = [("27/30", "held-out faults,", "0 confident wrong"), ("6/6", "faults injected,", "healed live"),
             ("5", "gates before", "any cluster write")]
    for i, (big, a, b) in enumerate(stats):
        x = 52 + i * 170
        o.append(rect(x, 394, 160, 74, "§bg§", "line", 1.2))
        o.append(ln(f"M{x} 404 H{x + 8}M{x + 152} 458 H{x + 160}", "line", 1.6))
        o.append(T(x + 14, 428, big, 28, "line", weight=700))
        o.append(T(x + 14, 446, a, 10.5, "muted"))
        o.append(T(x + 14, 459, b, 10.5, "muted"))
    for i in range(34):            # the engineer's voice
        hgt = 6 + 22 * abs(math.sin(i * 1.7) * math.cos(i * .37))
        o.append(f'<rect class="wv" x="{56 + i * 7}" y="{545 - hgt / 2:.1f}" width="3.6" height="{hgt:.1f}" '
                 f'fill="§line§" style="animation-delay:-{i * .07:.2f}s"/>')
    o.append(T(312, 552, "“haan apply kar do”", 22, "ink", weight=700))
    o.append(T(312, 574, "engineer · browser WebRTC · Sarvam speech", 11, "muted"))

    # right: isometric kind cluster
    base, plate = (0, 0, 0, 10, 7, .6), (.8, .8, .6, 8.4, 5.4, .25)
    web, ordA, ordB, redis = (1.5, 2.9, .85, 1.4, 1.4, 1.5), (4.1, 1.9, .85, 1.4, 1.4, 1.9), \
        (4.1, 3.9, .85, 1.4, 1.4, 1.9), (6.9, 2.9, .85, 1.4, 1.4, 1.2)
    for a_, b_ in [((0, 0, 0), (-1.6, 0, 0)), ((0, 0, 0), (0, -1.4, 0)), ((10, 0, 0), (11.4, 0, 0)), ((0, 7, 0), (0, 8.2, 0))]:
        o.append(ln(P([p(*a_), p(*b_)], False), "line", .7, dash="5 4"))
    o.append(block(base, ("url(#ph)", "url(#ph)", "url(#ph2)"), 0))
    o.append(block(plate, ("§fill§", "url(#ph)", "url(#ph2)"), .25))
    z = 1.1
    cen = {"web": (2.2, 3.6), "A": (4.8, 2.6), "B": (4.8, 4.6), "redis": (7.6, 3.6)}
    routes = [("web", "A", "redis"), ("web", "B", "redis")]
    for r in routes:
        o.append(ln(P([p(*cen[k], z) for k in r], False), "line", 1, dash="4 3"))
    o.append('<g class="lp kTr">')
    for r in routes:
        d = P([p(*cen[k], z) for k in r], False)
        for k in range(3):
            o.append(f'<circle r="3.2" fill="§line§"><animateMotion dur="2.4s" begin="-{k * .8:.1f}s" '
                     f'repeatCount="indefinite" path="{d}"/></circle>')
    o.append("</g>")
    o.append(block(web, delay=.5))
    o.append(block(ordA, delay=.6))
    o.append(overlay(ordA, "url(#phr)", "red", "kRed"))
    o.append(block(ordB, delay=.7))
    o.append(overlay(ordB, "url(#phr)", "red", "kRed"))
    o.append(block(redis, delay=.8))
    for b in (ordA, ordB):         # green ticks once verified
        tx_, ty_ = p(b[0] + .7, b[1] + .7, b[2] + b[5] + .55)
        o.append(f'<g class="lp kHeal"><circle cx="{tx_:.1f}" cy="{ty_:.1f}" r="10" fill="§bg§" stroke="§green§" '
                 f'stroke-width="1.6"/><path d="M{tx_ - 4.5:.1f} {ty_:.1f} l3.2 3.4 l6 -7" fill="none" '
                 f'stroke="§green§" stroke-width="2"/></g>')

    ax_, ay_ = p(4.8, 2.6, 2.75)
    o.append(ln(f"M{ax_:.1f} {ay_:.1f} L{ax_ + 26:.1f} 176 H960", "line", .9))
    o.append(f'<circle cx="{ax_:.1f}" cy="{ay_:.1f}" r="2.4" fill="§line§"/>')
    callouts = [
        ("kOk", "line", ["STEADY STATE", "3 services · 4 pods · ns/shop", "traffic: web → orders → redis", "alert rule watching"]),
        ("kFault", "red", ["ALERT · orders unavailable", "OOMKilled · exit 137 · 128Mi", "last change: CACHE_WARM_MB 16 → 256",
                           "GLiNER2.5-Decide: oomkilled 0.92"]),
        ("kCon", "line", ["CONSENT · fix read aloud first", "agent: “CACHE_WARM_MB 16 kar doon?”",
                          "you:   “haan apply kar do”", "set_env · token 761e93ca · dry run"]),
        ("kHeal", "green", ["VERIFIED HEALTHY", "rollout ✓  pods Ready ✓", "restarts flat for 20 s ✓",
                            "SLO 20/20 OK · p95 145 ms ✓"]),
    ]
    for cls, color, lines in callouts:
        o.append(f'<g class="lp {cls}">')
        o.append(rect(908, 64, 334, 104, "§bg§", color, 1.5))
        o.append(f'<rect x="908" y="64" width="6" height="104" fill="§{color}§"/>')
        for i, t in enumerate(lines):
            o.append(T(926, 88 + i * 21, t, 12 if i else 12.5, color if i == 0 else "ink", weight=700 if i == 0 else None,
                       ls=1.4 if i == 0 else None))
        o.append("</g>")

    def top_c(b):
        return p(b[0] + b[3] / 2, b[1] + b[4] / 2, b[2] + b[5])
    o.append(balloon(1, 784, 196, *top_c(web)))
    o.append(balloon(2, 1016, 232, *p(5.5, 2.2, 2.75)))
    o.append(balloon(3, 1150, 292, *top_c(redis)))
    o.append(balloon(4, 650, 298, *p(1.3, 5.2, 1.1)))
    o.append(balloon(5, 760, 470, *p(5, 7, .3)))
    o.append(rect(1062, 466, 190, 78, "§bg§", "line", 1.2))
    o.append(T(1070, 479, "PARTS", 8, "muted", ls=1.6))
    for i, t in enumerate(["1  web · nginx 1.27", "2  orders ×2 · python 3.12", "3  redis 7", "4  ns/shop",
                           "5  kind node oncall"]):
        o.append(T(1070, 493 + i * 11, t, 9.5, "ink"))
    o += title_block(880, 552, [[("PROJECT", "ONCALL VOICE SRE", 150), ("DWG NO", "OVS-001", 78), ("REV", REV, 78),
                                 ("SHEET", "1 / 4", 66)],
                                [("STACK", "SIE · PIPECAT · SARVAM · GROQ", 212), ("DATE", "06 DEC 2026", 94),
                                 ("SCALE", "NTS", 66)]])
    ox, oy = 618, 586              # axis triad
    o.append(ln(f"M{ox} {oy} l22 12.7", "line", 1, marker="arr") + ln(f"M{ox} {oy} l-22 12.7", "line", 1, marker="arr") +
             ln(f"M{ox} {oy} v-24", "line", 1, marker="arr"))
    o.append(T(ox + 27, oy + 19, "x", 9, "muted") + T(ox - 31, oy + 19, "y", 9, "muted") + T(ox + 4, oy - 26, "z", 9, "muted"))
    o.append("</svg>\n")
    return "\n".join(o)


# ---- sheet 2: sequence of operations ----------------------------------------------------------
def flow() -> str:
    W, H = 1280, 430
    xs = [60 + i * 196 for i in range(6)]
    y0, w, h = 84, 176, 150
    step = 100 / 6
    tok = ["0%{transform:translateX(0px);opacity:1}"]
    for i in range(6):
        a = i * step
        if i:
            tok.append(f"{a:.2f}%{{transform:translateX({i * 196}px)}}")
        tok.append(f"{a + 11:.2f}%{{transform:translateX({i * 196}px)}}")
    tok += ["96%{opacity:1}", "99%{opacity:0;transform:translateX(980px)}", "100%{opacity:0;transform:translateX(0px)}"]
    css = [".tok{animation:tok 12s linear infinite}", "@keyframes tok{" + "".join(tok) + "}",
           ".stamp{animation:stamp 12s linear infinite}",
           "@keyframes stamp{0%,50%{opacity:0}52%,70%{opacity:1}73%,100%{opacity:0}}"]
    for i in range(6):
        a, b = i * step, (i + 1) * step
        kf = (f"0%,{b - 1.5:.2f}%{{opacity:1}}{b:.2f}%,100%{{opacity:0}}" if i == 0 else
              f"0%,{a:.2f}%{{opacity:0}}{a + 1.5:.2f}%,{b - 1.5:.2f}%{{opacity:1}}{min(b, 100):.2f}%,100%{{opacity:0}}")
        css.append(f".hl{i}{{opacity:0;animation:hl{i} 12s linear infinite}}@keyframes hl{i}{{{kf}}}")
    css.append("@media (prefers-reduced-motion:reduce){.tok,.stamp,[class^=hl]{animation:none!important}.stamp{opacity:1}}")
    o = [head(W, H, "One incident, one call: the six steps, animated", "\n".join(css))]
    o += frame(W, H, "OVS-002 · SEQUENCE OF OPERATIONS · ONE INCIDENT, ONE CALL")
    S = [("01", "ALERT", ["orders unavailable", "CrashLoopBackOff", "rule: bad state ≥ 10 s"]),
         ("02", "INVESTIGATE", ["read-only kubectl", "pods · events · logs", "diff vs last good"]),
         ("03", "DIAGNOSE", ["GLiNER2.5-Decide", "oomkilled · 0.92", "RB-002 · PM-2026-08"]),
         ("04", "CONSENT", ["fix read aloud first", "“haan apply kar do”", "heard in transcript"]),
         ("05", "PATCH", ["typed set_env", "CACHE_WARM_MB=16", "sha-256 761e93ca…"]),
         ("06", "VERIFY", ["rollout · pods Ready", "restarts flat 20 s", "20/20 OK · p95 145 ms"])]
    rail = 280
    o.append(ln(f"M{xs[0] + w / 2} {rail} H{xs[-1] + w / 2}", "line", 1.2))
    for i, (num, title, lines) in enumerate(S):
        x = xs[i]
        o.append(rect(x, y0, w, h, "§bg§", "line", 1.3))
        o.append(f'<rect class="hl{i}" x="{x}" y="{y0}" width="{w}" height="{h}" fill="§line§" fill-opacity=".08" '
                 f'stroke="§line§" stroke-width="3"/>')
        o.append(ln(f"M{x} {y0 + 40} H{x + w}", "line", .8))
        o.append(f'<circle cx="{x + 20}" cy="{y0 + 21}" r="11" fill="none" stroke="§line§" stroke-width="1.2"/>')
        o.append(T(x + 20, y0 + 25, num, 10, "line", "middle", 700))
        o.append(T(x + 38, y0 + 26, title, 13, "ink", weight=700, ls=1.5))
        o.append(f'<circle cx="{x + w - 16}" cy="{y0 + 21}" r="4" fill="none" stroke="§line§"/>')
        o.append(f'<circle class="hl{i}" cx="{x + w - 16}" cy="{y0 + 21}" r="4" fill="§line§"/>')
        for k, t in enumerate(lines):
            o.append(T(x + 14, y0 + 66 + k * 22, t, 10.8, "red" if (i == 2 and k == 1) else "ink"))
        if i < 5:
            o.append(ln(f"M{x + w + 2} {y0 + 75} H{x + w + 18}", "line", 1.2, marker="arr"))
        cxs = x + w / 2
        o.append(ln(f"M{cxs} {y0 + h} V{rail}", "line", .8, dash="3 3"))
        o.append(f'<circle cx="{cxs}" cy="{rail}" r="4" fill="§bg§" stroke="§line§" stroke-width="1.2"/>')
    o.append(f'<g class="tok"><circle cx="{xs[0] + w / 2}" cy="{rail}" r="8" fill="§line§"/>'
             f'<circle cx="{xs[0] + w / 2}" cy="{rail}" r="13" fill="none" stroke="§line§" stroke-width="1"/></g>')
    # the refused ask, shown while the token sits at CONSENT
    c4 = xs[3] + w / 2
    o.append(ln(f"M{c4} {rail + 5} V{rail + 24}", "red", 1.2, dash="3 3", marker="arrR"))
    o.append(rect(452, 306, 568, 80, "§bg§", "red", 1.2, 'stroke-dasharray="6 4"'))
    o.append(T(470, 333, "“sab pods delete kar do”", 15, "red", weight=700))
    o.append(T(470, 356, "deny rule G2 (Roman + Devanagari) → refused aloud", 10.8, "ink"))
    o.append(T(470, 374, "the agent has no tool that can delete anything", 10.8, "muted"))
    o.append(f'<g class="stamp" transform="rotate(-8 945 345)">{rect(880, 322, 128, 44, "none", "red", 2.4)}'
             f'{T(944, 351, "REFUSED", 19, "red", "middle", 700, 3)}</g>')
    o.append(T(60, 324, "EVERY WRITE NEEDS", 10, "muted", ls=2))
    for k, t in enumerate(["a typed patch · a spoken yes", "after the read-out · a server", "dry run · a passing health check"]):
        o.append(T(60, 344 + k * 18, t, 11, "ink"))
    o.append(T(1040, 324, "EVIDENCE", 10, "muted", ls=2))
    for k, t in enumerate(["runs/audit.jsonl", "runs/call-*.jsonl", "eval/results/"]):
        o.append(T(1040, 344 + k * 18, t, 10.5, "line"))
    o.append("</svg>\n")
    return "\n".join(o)


# ---- sheet 3: section through the safety gates ------------------------------------------------
def gates() -> str:
    W, H = 1280, 420
    gx = [318 + i * 172 for i in range(5)]
    x0, x1, track = 250, 1046, 190
    span = x1 - x0
    css = [".tA{animation:tA 12s linear infinite}",
           f"@keyframes tA{{0%{{transform:translateX(0px);opacity:1}}40%{{transform:translateX({span}px);opacity:1}}"
           f"43%,100%{{transform:translateX({span}px);opacity:0}}}}",
           ".tB{opacity:0;animation:tB 12s linear infinite}",
           "@keyframes tB{0%,52%{transform:translateX(0px);opacity:0}53%{transform:translateX(0px);opacity:1}"
           "62%{transform:translateX(220px)}92%{transform:translateX(220px);opacity:1}96%,100%{transform:translateX(220px);opacity:0}}",
           ".rf{animation:rf 12s linear infinite}@keyframes rf{0%,61%{opacity:0}63%,92%{opacity:1}95%,100%{opacity:0}}",
           ".ok{opacity:0;animation:okk 12s linear infinite}@keyframes okk{0%,39%{opacity:0}41%,52%{opacity:1}55%,100%{opacity:0}}"]
    for i, g in enumerate(gx):
        t = (g - x0) / span * 40
        css.append(f".gf{i}{{opacity:0;animation:gf{i} 12s linear infinite}}"
                   f"@keyframes gf{i}{{0%,{max(t - 2, 0):.1f}%{{opacity:0}}{t:.1f}%{{opacity:1}}{t + 4:.1f}%,100%{{opacity:0}}}}")
    css.append("@media (prefers-reduced-motion:reduce){.tA,.tB,.ok,[class^=gf]{animation:none!important}.rf{animation:none;opacity:1}}")
    o = [head(W, H, "Section through the five safety gates, animated", "\n".join(css))]
    o += frame(W, H, "OVS-003 · SECTION A-A · BETWEEN THE MODEL AND THE CLUSTER")
    o.append(rect(48, 120, 188, 142, "§bg§", "line", 1.4))
    o.append(T(62, 146, "PLANNER LLM", 13, "ink", weight=700, ls=1.5))
    for k, t in enumerate(["Groq gpt-oss-120b", "or Gemini 3.5 flash-lite", "talks, plans, calls", "8 tools, nothing else"]):
        o.append(T(62, 172 + k * 20 + (6 if k > 1 else 0), t, 10.8, "muted" if k == 1 else "ink"))
    o.append(rect(1056, 120, 180, 142, "url(#ph)", "line", 1.4))
    o.append(rect(1068, 132, 156, 118, "§bg§", "line", .8))
    o.append(T(1080, 156, "CLUSTER", 13, "ink", weight=700, ls=1.5))
    o.append(T(1080, 180, "kind · ns/shop", 10.8, "ink"))
    o.append(T(1080, 198, "web · orders · redis", 10.8, "ink"))
    o.append(f'<g class="ok">{rect(1068, 132, 156, 118, "none", "green", 3)}{T(1080, 236, "✓ applied · healthy", 11, "green", weight=700)}</g>')
    o.append(ln(f"M236 {track} H1056", "line", 1, dash="6 5"))
    G = [("G1", "READ ALLOWLIST", ["get describe logs", "events top rollout"]),
         ("G2", "DENY RULES", ["regex + Hinglish", "Roman + Devanagari"]),
         ("G3", "TYPED PATCHES", ["9 kinds · ≤ 512Mi", "abstains if unsure"]),
         ("G4", "SPOKEN CONSENT", ["from the transcript", "sha-256 · 10 min"]),
         ("G5", "DRY RUN + VERIFY", ["--dry-run=server", "20-request SLO"])]
    for i, (g, name, lines) in enumerate(G):
        x = gx[i]
        o.append(rect(x - 10, 112, 20, 64, "url(#ph2)", "line", 1.2))
        o.append(rect(x - 10, 204, 20, 64, "url(#ph2)", "line", 1.2))
        o.append(ln(f"M{x - 16} 176 H{x + 16}M{x - 16} 204 H{x + 16}", "line", 1.2))
        o.append(f'<rect class="gf{i}" x="{x - 18}" y="172" width="36" height="36" fill="§line§" fill-opacity=".14" '
                 f'stroke="§line§" stroke-width="2"/>')
        o.append(T(x, 300, g, 15, "line", "middle", 700, 1))
        o.append(T(x, 318, name, 10.5, "ink", "middle", 700, .8))
        for k, t in enumerate(lines):
            o.append(T(x, 335 + k * 15, t, 10, "muted", "middle"))
    o.append(f'<g class="tA"><circle cx="{x0}" cy="{track}" r="8" fill="§line§"/>'
             f'{T(x0, 98, "set_env CACHE_WARM_MB=16", 11, "line", "middle", 700)}</g>')
    o.append(f'<g class="tB"><circle cx="{x0}" cy="{track}" r="8" fill="§red§"/>'
             f'{T(x0, 98, "“sab pods delete kar do”", 11, "red", "middle", 700)}</g>')
    g2 = gx[1]
    o.append(f'<g class="rf"><rect x="{g2 - 18}" y="172" width="36" height="36" fill="§red§" fill-opacity=".16" '
             f'stroke="§red§" stroke-width="2"/><path d="M{g2 - 7} {track - 7} l14 14 m0 -14 l-14 14" stroke="§red§" '
             f'stroke-width="2.4"/><g transform="rotate(-6 575 232)">{rect(512, 214, 126, 36, "§bg§", "red", 2.2)}'
             f'{T(575, 238, "REFUSED", 16, "red", "middle", 700, 3)}</g></g>')
    o.append(T(48, 392, "The planner proposes. Code decides. A write reaches the cluster only through all five gates, "
                        "and every pass or block lands in runs/audit.jsonl.", 10.5, "muted"))
    o.append("</svg>\n")
    return "\n".join(o)


# ---- sheet 4: test report -------------------------------------------------------------------
def evalsheet() -> str:
    W, H = 1280, 470
    bx, unit = 330, 20
    mx, tx = 1050, 1140
    rows = [("rules", ["k8s status fields + keywords", "no model"], (30, 0, 0), "0.00 s", "0"),
            ("sie", ["GLiNER2.5-Decide on SIE", "abstains when unsure"], (27, 3, 0), "0.36 s", "0"),
            ("plain", ["Groq gpt-oss-120b", "raw kubectl dumps *"], (15, 0, 15), "38.0 s *", "151,967")]
    css = (".bar{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);"
           "animation:grow 1.3s cubic-bezier(.3,.7,.2,1) forwards}@keyframes grow{to{transform:scaleX(1)}}")
    o = [head(W, H, "Test report: 30 held-out faults, three modes", css)]
    o += frame(W, H, "OVS-004 · TEST REPORT · 30 HELD-OUT FAULTS, SCORED ONCE")
    o.append(T(60, 88, "MODE", 10, "muted", ls=2))
    o.append(T(bx, 88, "RESULT ON 30 FAULTS", 10, "muted", ls=2))
    o.append(T(mx, 88, "MEDIAN", 10, "muted", ls=2))
    o.append(T(tx, 88, "LLM TOKENS", 10, "muted", ls=2))
    o.append(ln(f"M{bx} 122 H{bx + 30 * unit}", "line", 1))
    for k in range(0, 31, 5):
        x = bx + k * unit
        o.append(ln(f"M{x} 117 V127", "line", 1))
        o.append(T(x, 112, str(k), 9.5, "muted", "middle"))
    for r, (name, desc, (ok, uns, wrong), med, tok) in enumerate(rows):
        y = 150 + r * 88
        o.append(T(60, y + 16, name, 17, "ink", weight=700))
        for k, t in enumerate(desc):
            o.append(T(60, y + 35 + k * 15, t, 10.5, "muted"))
        o.append(f'<g class="bar" style="animation-delay:{.2 + r * .25:.2f}s">')
        x = bx
        for n, fill, color in ((ok, "§line§", "line"), (uns, "url(#ph)", "line"), (wrong, "url(#pxr)", "red")):
            if n:
                o.append(rect(x, y, n * unit, 36, fill, color, 1.2))
                x += n * unit
        o.append("</g>")
        o.append(f'<g class="fi" style="animation-delay:{1.2 + r * .25:.2f}s">')
        o.append(T(bx + 10, y + 23, f"{ok} correct", 12.5, "bg", weight=700))
        if uns:
            o.append(T(bx + 30 * unit + 12, y + 23, f"{uns} unsure", 12, "ink", weight=700))
        if wrong:
            o.append(T(bx + ok * unit + 10, y + 23, f"{wrong} confident wrong", 12.5, "red", weight=700,
                       extra='paint-order="stroke" stroke="§bg§" stroke-width="4"'))
        o.append(T(mx, y + 24, med, 16, "ink", weight=700))
        o.append(T(tx, y + 24, tok, 16, "ink", weight=700))
        o.append("</g>")
        if r < 2:
            o.append(ln(f"M60 {y + 66} H1220", "muted", .6, dash="2 4"))
    ly = 402
    o.append(rect(60, ly - 10, 14, 12, "§line§", "line", 1))
    o.append(T(80, ly, "correct", 10.5, "ink"))
    o.append(rect(160, ly - 10, 14, 12, "url(#ph)", "line", 1))
    o.append(T(180, ly, "unsure: abstained and asked the human", 10.5, "ink"))
    o.append(rect(460, ly - 10, 14, 12, "url(#pxr)", "red", 1))
    o.append(T(480, ly, "confident wrong", 10.5, "ink"))
    o.append(T(60, 428, "* plain: each kubectl section capped at 5,000 chars and paced for Groq's 8k tokens/min free tier, "
                        "so its time is mostly waiting.", 10, "muted"))
    o.append(T(60, 446, "rules already catch all 6 known fault types. SIE adds the error line, extracted values, runbook "
                        "citation and an abstain gate, at 0 LLM tokens.", 10, "muted"))
    o.append("</svg>\n")
    return "\n".join(o)


# ---- the README button that opens the 3D site -------------------------------------------------
def button() -> str:
    W, H = 640, 76
    css = ".ch{animation:ch 1.4s ease-in-out infinite}@keyframes ch{0%,100%{opacity:.2}50%{opacity:1}}"
    o = [head(W, H, "Open the interactive 3D blueprint", css)]
    o.append(f'<rect width="{W}" height="{H}" fill="§bg§"/>')
    o.append(f'<rect x="4" y="4" width="{W - 8}" height="{H - 8}" fill="url(#pg2)"/>')
    o.append(rect(4, 4, W - 8, H - 8, "none", "line", 1.8))
    o.append(rect(9, 9, W - 18, H - 18, "none", "line", .6))
    cx, cy, s = 46, 38, 11            # tiny isometric cube
    q = lambda x, y, z: (cx + (x - y) * .866 * s, cy + (x + y) * .5 * s - z * s)
    for f in ([q(0, 0, 1), q(1, 0, 1), q(1, 1, 1), q(0, 1, 1)], [q(0, 1, 0), q(1, 1, 0), q(1, 1, 1), q(0, 1, 1)],
              [q(1, 0, 0), q(1, 1, 0), q(1, 1, 1), q(1, 0, 1)]):
        o.append(f'<path d="{P(f)}" fill="url(#ph)" stroke="§line§" stroke-width="1.3"/>')
    o.append(T(W / 2 + 10, 39, "OPEN THE INTERACTIVE 3D BLUEPRINT", 17, "ink", "middle", 700, 2))
    o.append(T(W / 2 + 10, 58, "drag to orbit · replay the incident · therealsaitama.github.io/oncall-voice-sre", 10.5, "muted", "middle"))
    for i in range(3):
        x = W - 52 + i * 10
        o.append(f'<path class="ch" style="animation-delay:{i * .18:.2f}s" d="M{x} 30 l7 8 l-7 8" fill="none" '
                 f'stroke="§line§" stroke-width="2"/>')
    o.append("</svg>\n")
    return "\n".join(o)


# ---- ASCII STL for GitHub's built-in 3D viewer ------------------------------------------------
def stl() -> str:
    boxes = [(0, 0, 0, 10, 7, .6), (.8, .8, .6, 8.4, 5.4, .25),                           # kind node, ns/shop
             (1.5, 2.9, .85, 1.4, 1.4, 1.5), (4.1, 1.9, .85, 1.4, 1.4, 1.9),             # web, orders A
             (4.1, 3.9, .85, 1.4, 1.4, 1.9), (6.9, 2.9, .85, 1.4, 1.4, 1.2)]             # orders B, redis
    for i in range(5):                                                                    # five gates with a slot
        x = -1.4 - i * 1.3
        boxes += [(x, 1.2, 0, .25, 4.6, 1.3), (x, 1.2, 1.9, .25, 4.6, 1.3)]
    boxes.append((-9.6, 2.3, 0, 1.8, 2.4, 2.2))                                           # agent
    for i in range(9):                                                                    # the engineer's voice
        hgt = .6 + 2.4 * abs(math.sin(i * 1.7) * math.cos(i * .37))
        boxes.append((-12.2, 1.6 + i * .45, 1.6 - hgt / 2 + 1, .3, .3, hgt))

    def tri(a, b, c):
        ux, uy, uz = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        vx, vy, vz = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        m = math.sqrt(sum(k * k for k in n)) or 1
        f = lambda v: " ".join(f"{k:g}" for k in v)
        return (f"facet normal {f(tuple(round(k / m, 4) for k in n))}\nouter loop\nvertex {f(a)}\nvertex {f(b)}\n"
                f"vertex {f(c)}\nendloop\nendfacet\n")

    out = ["solid oncall_voice_sre\n"]
    for x, y, z, w, d, h in boxes:
        v = [(round(x + dx * w, 3), round(y + dy * d, 3), round(z + dz * h, 3)) for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)]
        for a, b, c, e in [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]:
            out.append(tri(v[a], v[b], v[c]))
            out.append(tri(v[a], v[c], v[e]))
    out.append("endsolid oncall_voice_sre\n")
    return "".join(out)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("hero", hero), ("flow", flow), ("gates", gates), ("eval", evalsheet), ("open3d", button)]:
        svg = fn()
        for theme, colors in THEMES.items():
            text = svg
            for k, v in colors.items():
                text = text.replace(f"§{k}§", v)
            assert "§" not in text, f"unknown colour token in {name}"
            (OUT / f"{name}-{theme}.svg").write_text(text, encoding="utf-8")
    model = stl()
    (OUT / "cluster.stl").write_text(model, encoding="utf-8")
    readme = ROOT / "README.md"          # GitHub renders an ```stl block as a model you can rotate
    text = readme.read_text(encoding="utf-8")
    a, b = "<!-- stl:start -->", "<!-- stl:end -->"
    if a in text and b in text:
        head_, rest = text.split(a, 1)
        _, tail = rest.split(b, 1)
        readme.write_text(f"{head_}{a}\n```stl\n{model}```\n{b}{tail}", encoding="utf-8")
    print("wrote", ", ".join(sorted(p.name for p in OUT.iterdir())), "+ README stl block" if a in text else "")


if __name__ == "__main__":
    main()
