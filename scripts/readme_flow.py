"""docs/images/how-it-works.png: the five steps as one image, with real output from the reading-corner example.

    uv run python scripts/readme_flow.py      (after readme_images.py)
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

D = Path("docs/images").resolve()

STEPS = [
    ("1", "Idea", "Describe it or share a photo. Your agent asks the rest.", None,
     "“A cosy reading corner with an armchair, a lamp and a cup of tea.”"),
    ("2", "Model", "Real parts only, checked and buildable.",
     "reading-corner-front34.png", None),
    ("3", "Parts", "Live stock near you. One cart per store.",
     "reading-corner-page-sorting-top.png", None),
    ("4", "Manual", "Sorting sheets, bags, step by step.",
     "reading-corner-page-step-8.png", None),
    ("5", "Build", "Order, check what arrived, build.",
     None, "📦"),
]

CSS = """
body { margin: 0; background: #f4f1ec; font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif; }
.row { display: flex; align-items: stretch; gap: 0; padding: 36px 32px; width: 1636px; box-sizing: border-box; }
.card { flex: 1; background: #fff; border-radius: 18px; box-shadow: 0 6px 18px rgba(0,0,0,.10);
        display: flex; flex-direction: column; overflow: hidden; }
.pic { height: 250px; display: flex; align-items: center; justify-content: center; background: #ece7df; }
.pic img { max-width: 100%; max-height: 250px; object-fit: contain; }
.pic.page img { max-height: 230px; box-shadow: 0 2px 8px rgba(0,0,0,.18); background: #fff; }
.quote { font-size: 30px; line-height: 1.35; color: #3b3b3b; padding: 22px; font-style: italic; }
.emoji { font-size: 120px; }
.body { padding: 18px 20px 22px; }
.num { display: inline-flex; width: 50px; height: 50px; border-radius: 50%; background: #d6211f; color: #fff;
       font-weight: 700; font-size: 28px; align-items: center; justify-content: center; margin-right: 10px; }
h2 { display: flex; align-items: center; margin: 0 0 10px; font-size: 42px; color: #1d1d1d; }
p { margin: 0; font-size: 28px; line-height: 1.3; color: #4a4a4a; }
.arrow { width: 44px; display: flex; align-items: center; justify-content: center; color: #d6211f;
         font-size: 40px; font-weight: 700; }
"""


def main() -> None:
    cells = []
    for i, (n, title, text, img, extra) in enumerate(STEPS):
        if img:
            cls = "pic page" if "page" in img else "pic"
            pic = f'<div class="{cls}"><img src="{(D / img).as_uri()}"></div>'
        elif extra and len(extra) > 2:
            pic = f'<div class="pic"><div class="quote">{extra}</div></div>'
        else:
            pic = f'<div class="pic"><div class="emoji">{extra}</div></div>'
        cells.append(f'<div class="card">{pic}<div class="body"><h2><span class="num">{n}</span>{title}</h2>'
                     f"<p>{text}</p></div></div>")
        if i < len(STEPS) - 1:
            cells.append('<div class="arrow">&#10140;</div>')
    html = (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head>"
            f"<body><div class='row'>{''.join(cells)}</div></body></html>")
    tmp = D / "_flow.html"
    tmp.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1636, "height": 600}, device_scale_factor=1)
        pg.goto(tmp.as_uri())
        pg.locator(".row").screenshot(path=str(D / "how-it-works.png"))
        b.close()
    tmp.unlink()
    print("wrote", D / "how-it-works.png")


if __name__ == "__main__":
    main()
