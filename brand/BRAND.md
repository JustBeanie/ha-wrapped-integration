# HA Wrapped brand

<img src="logo.svg" alt="HA Wrapped logo" width="128">

The mark is a house wrapped like a gift, with a sparkle for the "year in review" moment.
It's warm and a little playful, but it stays quiet. The look is our own: no gradients
and no copies of other recap campaigns' shapes or type.

## Colours

| Name | Hex | Use |
|---|---|---|
| Ink | `#14213D` | Logo tile, headings, dark cards |
| Cream | `#FFF6E9` | Backgrounds, the house, text on dark |
| Ribbon | `#FF6B57` | The ribbon, accents, highlight cards |
| Knot | `#E2473A` | Bow knot, tagline (AA on cream for large text) |
| Gold | `#FFB627` | Sparkles, a third card colour (use ink text on it) |
| Sage | `#6B8F71` | Only for the chill badge and button |

Text pairs that pass WCAG AA: ink on cream, cream on ink, ink on gold, cream on ribbon at
24 px bold or larger. In the panel and the dashboard card, story cards use these colours; the frame around them
follows the user's Home Assistant theme.

## Type

Heavy sans for headings (800), semibold for body. The SVGs use the system stack
`'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif`, so they render without web fonts.

## Files

| File | Size | Used for |
|---|---|---|
| `logo.svg` / `logo-512.png` | 512×512 | Avatar, docs, anywhere square |
| `wordmark.svg` | 250×100 | Horizontal lockup (mark + name) |
| `brands/icon.png`, `brands/icon@2x.png` | 256, 512 | Integration icon: HACS, Devices & services, `home-assistant/brands` |
| `brands/logo.png`, `brands/logo@2x.png` | 640×256, 1280×512 | Integration logo, same places |
| `banner.svg` | 1280×400 | README header |
| `social-preview.svg` / `.png` | 1280×640 | GitHub social preview (Settings → General → Social preview) |

The numbers on the example cards are made up. Never put real household data in brand art.

## Changing the art

Everything is generated from `build_brand.py` (Python standard library only), so a colour or
shape change happens in one place:

```powershell
python brand/build_brand.py
```

Then refresh the PNGs with headless Edge (`render.ps1`) and downscale the icon:

```powershell
cd brand
.\render.ps1 -Svg logo.svg -Png logo-512.png -W 512 -H 512
.\render.ps1 -Svg logo.svg -Png brands\icon@2x.png -W 512 -H 512
.\render.ps1 -Svg wordmark.svg -Png brands\logo.png -W 250 -H 100 -Scale 2.56
.\render.ps1 -Svg wordmark.svg -Png brands\logo@2x.png -W 250 -H 100 -Scale 5.12
.\render.ps1 -Svg social-preview.svg -Png social-preview.png -W 1280 -H 640
python -c "from PIL import Image; Image.open('brands/icon@2x.png').resize((256,256), Image.LANCZOS).save('brands/icon.png')"
```

The `brands/` files are what gets copied into the integration's `brand/` folder and the
`home-assistant/brands` pull request at release (M7).
