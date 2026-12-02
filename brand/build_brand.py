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


# Example cards: illustrative numbers, not anyone's real data.
CARDS = [
    (INK, CREAM, "THIS YEAR", "4,812", "kitchen light flips"),
    (CORAL, CREAM, "YOU ARE A", "Night Owl", "home archetype"),
    (GOLD, INK, "PEAK", "14 Mar", "busiest day of the year"),
]


def card(x, y, w, h, rot, spec, big_size) -> str:
    bg, fg, kicker, big, small = spec
    cx, cy = x + w / 2, y + h / 2
    return f"""<g transform="rotate({rot} {cx} {cy})">
    <rect x="{x+5}" y="{y+9}" width="{w}" height="{h}" rx="24" fill="{INK}" opacity="0.12"/>
    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="{bg}"/>
    <text x="{x+24}" y="{y+44}" font-family="{FONT}" font-size="17" font-weight="700" letter-spacing="1.5" fill="{fg}" opacity="0.8">{kicker}</text>
    <text x="{x+22}" y="{y+h-62}" font-family="{FONT}" font-size="{big_size}" font-weight="800" fill="{fg}">{big}</text>
    <text x="{x+24}" y="{y+h-30}" font-family="{FONT}" font-size="19" font-weight="600" fill="{fg}" opacity="0.9">{small}</text>
  </g>"""


def svg_open(w, h) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="HA Wrapped: your home\'s year, unwrapped">\n  <title>HA Wrapped</title>\n'
            f'  <rect width="{w}" height="{h}" rx="32" fill="{CREAM}"/>')


def title_block(x, y, size) -> str:
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="800" fill="{INK}" '
            f'letter-spacing="-1.5">HA Wrapped</text>\n  '
            f'<text x="{x+2}" y="{y + size*0.66}" font-family="{FONT}" font-size="{int(size*0.45)}" '
            f'font-weight="600" fill="{KNOT}">Your home\'s year, unwrapped.</text>')


def banner() -> str:
    """README hero, 1280x400: mark + title on the left, two example cards on the right."""
    w, h, m = 1280, 400, 200
    s = m / 512
    cw, ch = 220, 250
    cy = (h - ch) / 2
    return f"""{svg_open(w, h)}
  {sparkle(760, 92, 15, GOLD)}
  {sparkle(745, 318, 9, CORAL)}
  <g transform="translate(64 {(h-m)/2}) scale({s})">{mark("banner")}</g>
  {title_block(296, 212, 76)}
  {card(800, cy + 8, cw, ch, -5, CARDS[0], 52)}
  {card(1030, cy - 4, cw, ch, 4, CARDS[1], 36)}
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
    cards = "\n  ".join(card(x0 + i * (cw + gap), cy, cw, ch, rots[i], CARDS[i], sizes[i]) for i in range(3))
    return f"""{svg_open(w, h)}
  {sparkle(1140, 90, 18, GOLD)}
  {sparkle(1188, 150, 9, CORAL)}
  <g transform="translate({x0} 84) scale({s})">{mark("social")}</g>
  {title_block(x0 + m + 36, 172, 80)}
  {cards}
  <text x="{w/2}" y="{h-24}" text-anchor="middle" font-family="{FONT}" font-size="20" font-weight="600" fill="{INK}" opacity="0.6">A year-in-review app for Home Assistant</text>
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
