"""Publish the existing guide and product assets without copying their contents."""

from pathlib import Path
import re

from mkdocs.structure.files import File

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/JustBeanie/ha-wrapped-integration/blob/master/docs/"
PAGES = {
    "start": ("Get started", ["Requirements", "Installation"]),
    "stories": ("Play and share a recap", ["Reading a story"]),
    "dashboard": ("Dashboard card", ["The dashboard card"]),
    "privacy": (
        "Privacy and sources",
        ["Who sees what", "Your privacy preference", "Sources for My Wrapped"],
    ),
    "settings": ("Settings and schedules", ["Configuration options"]),
    "history": (
        "History and coverage",
        ["Nightly history", "How data is updated", "Known limitations"],
    ),
    "actions": (
        "Entities and actions",
        [
            "Native entities",
            "Actions",
            "Use cases and examples",
            "Supported devices",
            "Supported functions",
        ],
    ),
    "help": ("Troubleshooting", ["Troubleshooting", "Removal"]),
}
EXTRAS = {
    "start": """
## Make your first recap

1. Open **Wrapped** in the sidebar. Choose **My Wrapped** for your own story or **Home Wrapped** for the household. Only administrators can generate a household recap.
2. Choose a year, month, or custom period with recorded history. Select **Generate recap**.
3. Open the story and use **Next** to move through the cards. Check the coverage note under each result to see how much history it represents.

![A recap showing recorded script starts in the Wrapped sidebar](images/panel-story.png)

For a shared dashboard, [check who can see a recap](privacy.md) before you [add a card](dashboard.md).
""",
    "stories": """
## Try it on your phone

![A personal screen showing the Recorded state changes story and playback controls](images/phone-story.png)

For a continuously looping display, use [story mode on a dashboard](dashboard.md).
""",
    "dashboard": """
## Show each viewer their own recap

The card loads with the integration. Edit your dashboard, add the Wrapped card, and choose **My Wrapped** in the visual editor. For a manual card, use this configuration.

```yaml
type: custom:ha-wrapped-card
scope: me
mode: teaser
```

## Play a story on a wall tablet

This example loops the household recap. The signed-in account must have [permission to see it](privacy.md#who-sees-what).

```yaml
type: custom:ha-wrapped-card
scope: home
mode: story
controls: none
autoplay: true
```

![Dashboard card showing grid electricity, chart values and playback controls](images/dashboard-card.png)
""",
}


def on_files(files, config):
    """Use every section exactly once and catch renamed or missing sections."""
    text = (ROOT / "docs/USER-GUIDE.md").read_text(encoding="utf-8")
    text = re.sub(r"(?ms)^  (`{3}yaml.*?^  `{3})", lambda m: m[1].replace("\n  ", "\n"), text)
    sections = {}
    for block in re.split(r"(?m)^## ", text)[1:]:
        title, body = block.split("\n", 1)
        sections[title] = body.strip()
    for slug, (title, names) in PAGES.items():
        chunks = ["# " + title]
        for name in names:
            body = sections.pop(name)
            if name != title and not (slug == "dashboard" and name == "The dashboard card"):
                chunks.append("## " + name)
            chunks.append(body)
        chunks.append(EXTRAS.get(slug, ""))
        page = "\n\n".join(chunks)
        page = re.sub(r"\]\((GENERATION|INSIGHTS|M0-FINDINGS)\.md\)", rf"]({REPO}\1.md)", page)
        files.append(File.generated(config, slug + ".md", content=page))
    if sections:
        raise ValueError(f"Unassigned guide sections: {list(sections)}")
    for path in [ROOT / "brand/logo.svg", ROOT / "brand/social-preview.png", *(ROOT / "docs/images").glob("*.png")]:
        files.append(File.generated(config, "images/" + path.name, abs_src_path=str(path)))
