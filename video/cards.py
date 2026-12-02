"""Render the explainer cards for the demo video (1280x720 PNGs) from HTML with Playwright."""
import base64
import html
import json
import os
import sys

from playwright.sync_api import sync_playwright

OUT = os.path.join(os.path.dirname(__file__), "cards")
os.makedirs(OUT, exist_ok=True)

CSS = """
*{box-sizing:border-box} body{margin:0;width:1280px;height:720px;font-family:Arial,Helvetica,sans-serif;
background:#0b3d2e;color:#fff;overflow:hidden}
.wrap{padding:44px 60px;height:720px;position:relative}
h1{font-family:Cambria,Georgia,serif;font-size:46px;margin:0 0 14px}
h2{font-family:Cambria,Georgia,serif;font-size:34px;margin:0 0 18px;color:#e0a526}
.sub{font-size:24px;color:#cfe3da;line-height:1.35}
.light{background:#fff;color:#1b1f1d} .light h2{color:#0b3d2e}
.tag{position:absolute;right:28px;top:22px;background:#c62828;color:#fff;font-weight:700;font-size:18px;padding:6px 12px;border-radius:6px}
.box{background:#eef3f0;color:#1b1f1d;border-radius:12px;padding:14px 18px;margin:8px 0;font-size:20px;line-height:1.35}
.dark{background:#0b3d2e;color:#fff}
.mono{font-family:'DejaVu Sans Mono',Consolas,monospace;font-size:16px;white-space:pre-wrap;line-height:1.35}
.row{display:flex;gap:16px} .col{flex:1}
.big{font-size:64px;font-weight:700;color:#0b6e4f} .red{color:#c62828} .gold{color:#e0a526}
.flow{display:flex;gap:10px;align-items:stretch;margin-top:26px}
.step{flex:1;background:#eef3f0;color:#1b1f1d;border-radius:12px;padding:14px;font-size:19px;line-height:1.3}
.step b{display:block;font-size:21px;margin-bottom:6px;color:#0b3d2e}
.arrow{align-self:center;font-size:38px;color:#e0a526;font-weight:700}
.foot{position:absolute;left:60px;bottom:26px;font-size:16px;color:#8d9a95}
"""


def page(body, light=False, tag=None, foot=None):
    t = f'<div class="tag">{html.escape(tag)}</div>' if tag else ""
    f = f'<div class="foot">{html.escape(foot)}</div>' if foot else ""
    return f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body class="{"light" if light else ""}"><div class="wrap">{t}{body}{f}</div></body></html>'


def img(path, style=""):
    b = base64.b64encode(open(path, "rb").read()).decode()
    return f'<img src="data:image/png;base64,{b}" style="{style}">'


def esc(s):
    return html.escape(str(s))


def render(cards):
    with sync_playwright() as p:
        import glob
        exe = (glob.glob("/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell") or [None])[0]
        b = p.chromium.launch(executable_path=exe)
        pg = b.new_page(viewport={"width": 1280, "height": 720})
        for name, h in cards:
            pg.set_content(h)
            pg.screenshot(path=os.path.join(OUT, name + ".png"))
        b.close()


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    cards = []
    for c in spec:
        cards.append((c["name"], page(c["body"], c.get("light", False), c.get("tag"), c.get("foot"))))
    render(cards)
    print("rendered", len(cards))
