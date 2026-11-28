#!/usr/bin/env python3
"""Render a post's 1200x630 social card from its figure with headless Chrome.

Usage: python3 scripts/make_card.py content/posts/<date>-<slug>.md

Writes static/posts/<slug>/card.png, the figure under the post's title on white. Unless the
front matter already names the card, it also adds `card = "posts/<slug>/card.png"` under [extra],
which is what makes the templates use it. Needs Python 3 and Google Chrome (or CHROME_BIN).
"""

import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WIDTH, HEIGHT = 1200, 630

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>
  html, body {{ margin: 0; width: {width}px; height: {height}px; background: #ffffff; overflow: hidden;
    font-family: Helvetica, Arial, "DejaVu Sans", sans-serif; color: #0f172a; }}
  .card {{ display: flex; flex-direction: column; height: 100%; padding: 44px 56px 36px; box-sizing: border-box; }}
  h1 {{ font-size: 40px; line-height: 1.2; margin: 0 0 18px; letter-spacing: -0.01em; }}
  .figure {{ flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; }}
  .figure img {{ width: 100%; height: 100%; object-fit: contain; }}
  .site {{ margin-top: 14px; font-size: 20px; color: #475569; text-align: right; }}
</style></head>
<body><div class="card">
<h1>{title}</h1>
<div class="figure"><img src="figure{suffix}" alt=""></div>
<div class="site">{site}</div>
</div></body></html>
"""


def front_matter(text: str) -> str:
    """Return the block between the first two `+++` lines."""
    if not text.startswith("+++\n"):
        sys.exit("The post has no front matter.")
    end = text.find("\n+++\n", 4)
    if end == -1:
        sys.exit("The post's front matter does not close.")
    return text[4:end]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        sys.exit(__doc__)
    post = Path(argv[1]).resolve()
    root = next((p for p in post.parents if (p / "content").is_dir() and (p / "static").is_dir()), None)
    if root is None or not post.is_file():
        sys.exit(f"{post} is not a post inside this repository.")

    text = post.read_text(encoding="utf-8")
    matter = front_matter(text)
    title = re.search(r'^title\s*=\s*"(.*)"\s*$', matter, re.MULTILINE)
    if not title:
        sys.exit("The post's front matter has no title.")
    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", post.stem)

    image = re.search(r"!\[[^\]]*\]\(([^)]*)\)", text)
    if not image:
        sys.exit("The post has no figure to put on its card.")
    path = re.search(r'path="([^"]+)"', image.group(1))
    figure = root / "static" / (path.group(1) if path else image.group(1))
    if not figure.is_file():
        sys.exit(f"The post's figure is missing: {figure}")

    base_url = re.search(r'^base_url\s*=\s"https?://([^"/]+)', (root / "zola.toml").read_text(encoding="utf-8"), re.MULTILINE)
    page = PAGE.format(
        title=html.escape(title.group(1)),
        width=WIDTH,
        height=HEIGHT,
        suffix=figure.suffix,
        site=html.escape(base_url.group(1) if base_url else ""),
    )

    card_dir = root / "static" / "posts" / slug
    card_dir.mkdir(parents=True, exist_ok=True)
    card = card_dir / "card.png"
    with tempfile.TemporaryDirectory(prefix="fls-blog-card-") as scratch:
        scratch = Path(scratch)
        (scratch / "card.html").write_text(page, encoding="utf-8")
        shutil.copy2(figure, scratch / f"figure{figure.suffix}")
        subprocess.run(
            [
                os.environ.get("CHROME_BIN", "/usr/bin/google-chrome"),
                "--headless=new", "--disable-gpu", "--hide-scrollbars",
                f"--force-device-scale-factor=1", f"--window-size={WIDTH},{HEIGHT}",
                "--default-background-color=ffffff", "--virtual-time-budget=2000",
                f"--user-data-dir={scratch / 'profile'}", f"--screenshot={card}",
                (scratch / "card.html").as_uri(),
            ],
            check=True,
        )
    print(f"Wrote {card.relative_to(root)}")

    key = f'card = "posts/{slug}/card.png"'
    if re.search(r"^card\s*=", matter, re.MULTILINE):
        return 0
    head, sep, tail = text.partition("\n+++\n")
    if not sep:
        sys.exit("The post's front matter does not close.")
    extra = "[extra]\n" if not re.search(r"^\[extra\]\s*$", head, re.MULTILINE) else ""
    post.write_text(f"{head}\n{extra}{key}{sep}{tail}", encoding="utf-8")
    print(f"Added `{key}` to the post's front matter")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
