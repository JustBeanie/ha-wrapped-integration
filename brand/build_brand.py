"""Generate the HA Wrapped brand SVGs from one set of shapes and colours.

Run:  python brand/build_brand.py     (stdlib only)
Then: pwsh brand/render.ps1 ...       (see brand/BRAND.md) to refresh the PNGs.
"""
from pathlib import Path

HERE = Path(__file__).parent

INK = "#14213D"
CREAM = "#FFF6E9"
CORAL = "#FF6B57"
KNOT = "#E2473A"
GOLD = "#FFB627"
SAGE = "#6B8F71"
FONT = "'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"

HOUSE = "M256 128 L400 244 V404 H112 V244 Z"


def mark(uid: str, tile: bool = True) -> str:
    """The logo mark in a 512x512 box. `uid` keeps mask ids unique per file."""
    bg = f'<rect width="512" height="512" rx="116" fill="{INK}"/>' if tile else ""
    return f"""{bg}
  <mask id="house-{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="512" height="512">
    <path d="{HOUSE}" fill="#fff" stroke="#fff" stroke-width="28" stroke-linejoin="round"/>
  </mask>
  <path d="{HOUSE}" fill="{CREAM}" stroke="{CREAM}" stroke-width="28" stroke-linejoin="round"/>
  <g mask="url(#house-{uid})" fill="{CORAL}">
    <rect x="230" y="90" width="52" height="340"/>
    <rect x="80" y="292" width="352" height="52"/>
  </g>
  <g fill="none" stroke="{CORAL}" stroke-width="24" stroke-linecap="round" stroke-linejoin="round">
    <path d="M256 112 C 222 62, 160 66, 168 104 C 174 132, 222 124, 256 112 Z"/>
    <path d="M256 112 C 290 62, 352 66, 344 104 C 338 132, 290 124, 256 112 Z"/>
  </g>
  <circle cx="256" cy="112" r="24" fill="{KNOT}"/>
  <path d="M414 92 Q 419 119 446 124 Q 419 129 414 156 Q 409 129 382 124 Q 409 119 414 92 Z" fill="{GOLD}"/>"""


def sparkle(x: float, y: float, r: float, fill: str) -> str:
    k = r * 0.16
    return (f'<path d="M{x} {y-r} Q {x+k} {y-k} {x+r} {y} Q {x+k} {y+k} {x} {y+r} '
            f'Q {x-k} {y+k} {x-r} {y} Q {x-k} {y-k} {x} {y-r} Z" fill="{fill}"/>')


# Story colour worlds, the same values as frontend/src/worlds.ts.
WORLDS = {
    "coral": (CORAL, INK, GOLD, "#7B2CBF"),
    "sun": (GOLD, INK, CORAL, "#FFF1C7"),
    "grape": ("#34195F", CREAM, "#9D4EDD", CORAL),
    "lagoon": ("#0B4F57", CREAM, "#2EC4B6", "#7AE7C7"),
    "lime": ("#C8F04A", INK, "#2EC4B6", "#FFFBE0"),
}

# Example cards: illustrative numbers, not anyone's real data.
CARDS = [
    ("sun", "ENERGY", "2,153", "kWh", "About 22 kWh a day."),
    ("grape", "ACTIVITY", "14M", "changes", "3.6 a second, all year."),
    ("lagoon", "YOUR HOME IS A", "Night Shift", "", "Busiest after dark."),
]


def glows(uid: str, world: str, x: float, y: float, w: float, h: float, r: float) -> str:
    """Two soft radial glows over a surface, clipped to its rounded box."""
    bg, _, a, b = WORLDS[world]
    return f"""<defs>
    <radialGradient id="ga-{uid}" cx="{x + w * 0.95}" cy="{y + h * 0.02}" r="{max(w, h) * 0.75}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{a}" stop-opacity="0.65"/><stop offset="1" stop-color="{a}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="gb-{uid}" cx="{x + w * 0.02}" cy="{y + h * 1.02}" r="{max(w, h) * 0.75}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{b}" stop-opacity="0.6"/><stop offset="1" stop-color="{b}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="clip-{uid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>
  </defs>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{bg}"/>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#ga-{uid})"/>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#gb-{uid})"/>"""


def ring(cx: float, cy: float, radius: float, width: float, color: str, clip: str) -> str:
    """The open ring from the story backdrop: three quarters of a circle."""
    import math

    start, end = 0.75 * math.pi, 2.25 * math.pi
    x1, y1 = cx + radius * math.cos(start), cy + radius * math.sin(start)
    x2, y2 = cx + radius * math.cos(end), cy + radius * math.sin(end)
    return (f'<path clip-path="url(#clip-{clip})" d="M{x1:.1f} {y1:.1f} A{radius} {radius} 0 1 1 {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{width}" opacity="0.18"/>')


def card(x, y, w, h, rot, spec, big_size, uid, step=2) -> str:
    """A tilted mini story card: progress segments, kicker, big number and a fun line."""
    world, kicker, big, unit, line = spec
    _, fg, _, _ = WORLDS[world]
    cx, cy = x + w / 2, y + h / 2
    segs = 6
    sw = (w - 48 - (segs - 1) * 5) / segs
    bars = "".join(
        f'<rect x="{x + 24 + i * (sw + 5):.1f}" y="{y + 22}" width="{sw:.1f}" height="5" rx="2.5" '
        f'fill="{fg}" opacity="{0.9 if i <= step else 0.25}"/>'
        for i in range(segs)
    )
    unit_text = (f'<tspan font-size="{int(big_size * 0.38)}" font-weight="700" dx="8">{unit}</tspan>'
                 if unit else "")
    return f"""<g transform="rotate({rot} {cx} {cy})">
    <rect x="{x+6}" y="{y+12}" width="{w}" height="{h}" rx="26" fill="{INK}" opacity="0.18"/>
  {glows(uid, world, x, y, w, h, 26)}
  {ring(x + w - 10, y + h - 20, w * 0.36, 26, fg, uid)}
    {bars}
    <text x="{x+24}" y="{y+62}" font-family="{FONT}" font-size="15" font-weight="800" letter-spacing="1.6" fill="{fg}" opacity="0.85">{kicker}</text>
    <text x="{x+22}" y="{y+h-70}" font-family="{FONT}" font-size="{big_size}" font-weight="900" letter-spacing="-1.5" fill="{fg}">{big}{unit_text}</text>
    <text x="{x+24}" y="{y+h-34}" font-family="{FONT}" font-size="17" font-weight="700" fill="{fg}">{line}</text>
  </g>"""


def backdrop(w: int, h: int) -> str:
    """The intro card's world: coral, two glows, the open ring and an outlined year."""
    return f"""{glows("bg", "coral", 0, 0, w, h, 32)}
  {ring(w * 0.58, h * 1.1, h * 0.62, 70, INK, "bg")}
  <text clip-path="url(#clip-bg)" x="{w * 0.5}" y="{h + 40}" font-family="{FONT}" font-size="{int(h * 0.9)}" font-weight="900" letter-spacing="-12" fill="none" stroke="{INK}" stroke-opacity="0.12" stroke-width="2.5" text-anchor="middle">2026</text>"""


def svg_open(w, h) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="HA Wrapped: your home\'s year, unwrapped">\n  <title>HA Wrapped</title>\n'
            f'  {backdrop(w, h)}')


def title_block(x, y, size) -> str:
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="900" fill="{INK}" '
            f'letter-spacing="-2">HA Wrapped</text>\n  '
            f'<text x="{x+2}" y="{y + size*0.66}" font-family="{FONT}" font-size="{int(size*0.45)}" '
            f'font-weight="700" fill="{INK}" opacity="0.85">Your home\'s year, unwrapped.</text>')


def banner() -> str:
    """README hero, 1280x400: mark + title on the left, two example cards on the right."""
    w, h, m = 1280, 400, 200
    s = m / 512
    cw, ch = 220, 250
    cy = (h - ch) / 2
    return f"""{svg_open(w, h)}
  <g transform="translate(64 {(h-m)/2}) scale({s})">{mark("banner")}</g>
  {title_block(296, 212, 76)}
  {card(790, cy + 8, cw, ch, -6, CARDS[0], 50, "b0", 1)}
  {card(1022, cy - 6, cw, ch, 5, CARDS[1], 50, "b1", 3)}
  {sparkle(782, 82, 15, GOLD)}
  {sparkle(1240, 350, 10, CREAM)}
</svg>
"""


def social() -> str:
    """GitHub social preview, 1280x640: title row on top, three example cards below."""
    w, h, m = 1280, 640, 150
    s = m / 512
    cw, ch, gap = 300, 210, 44
    x0 = (w - (3 * cw + 2 * gap)) / 2
    cy = 330
    rots = (-4, 2, 5)
    sizes = (56, 46, 52)
    cards = "\n  ".join(
        card(x0 + i * (cw + gap), cy, cw, ch, rots[i], CARDS[i], sizes[i], f"s{i}", i + 1)
        for i in range(3)
    )
    return f"""{svg_open(w, h)}
  {sparkle(1140, 90, 18, GOLD)}
  {sparkle(1188, 150, 9, CREAM)}
  <g transform="translate({x0} 84) scale({s})">{mark("social")}</g>
  {title_block(x0 + m + 36, 172, 80)}
  {cards}
  <text x="{w/2}" y="{h-24}" text-anchor="middle" font-family="{FONT}" font-size="20" font-weight="700" fill="{INK}" opacity="0.75">A year-in-review app for Home Assistant</text>
</svg>
"""

def wordmark() -> str:
    """Horizontal lockup, 250x100: the Home Assistant app store `logo.png`."""
    s = 84 / 512
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="250" height="100" viewBox="0 0 250 100" role="img" aria-label="HA Wrapped">
  <title>HA Wrapped</title>
  <g transform="translate(6 8) scale({s})">{mark("wm")}</g>
  <text x="100" y="47" font-family="{FONT}" font-size="31" font-weight="800" fill="{INK}" letter-spacing="-0.5">HA</text>
  <text x="100" y="80" font-family="{FONT}" font-size="31" font-weight="800" fill="{CORAL}" letter-spacing="-0.5">Wrapped</text>
</svg>
"""


def logo() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" role="img" aria-label="HA Wrapped logo: a house wrapped like a gift">
  <title>HA Wrapped</title>
  {mark("logo")}
</svg>
"""


FILES = {
    "logo.svg": logo(),
    "wordmark.svg": wordmark(),
    "banner.svg": banner(),
    "social-preview.svg": social(),
}

if __name__ == "__main__":
    for name, svg in FILES.items():
        (HERE / name).write_text(svg, encoding="utf-8", newline="\n")
        print("wrote", name)
