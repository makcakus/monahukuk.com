#!/usr/bin/env python3
"""post.json -> 1080x1350 Instagram carousel (slayt başına bir JPEG) + contact-sheet.jpg.

Reels ile aynı marka dili (lacivert zemin, altın vurgu, Marcellus + Mulish).
Ağ yok, anahtar yok. Kullanım:

    python3 render_post.py output/posts/<slug>/post.json

post.json:
{
  "slug": "...", "handle": "@m.o.n.a.law", "series": "12. YARGI PAKETİ",
  "slides": [
    {"role": "cover", "kicker": "...", "title": "Başlık *vurgulu*", "sub": "...", "next": "Kaydırın"},
    {"role": "body", "kicker": "HMK m. 147", "title": "...", "points": ["...", "..."],
     "blocks": [{"label": "...", "text": "..."}], "chips": ["..."], "note": "...", "next": "..."},
    {"role": "grid", "kicker": "...", "title": "...", "chips": ["..."], "next": "..."},
    {"role": "closing", "kicker": "...", "title": "...", "points": ["..."], "note": "..."}
  ]
}
Taşan metin varsa betik DURDU diyerek çıkar: metni kısalt, yazı boyutunu küçültme.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_reel import chromium_path  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
FONTS = SKILL / "resources/fonts"
LOGO = SKILL / "resources/logo.png"
W, H = 1080, 1350

CSS = """
:root { --paper:#050D24; --lift:#0C1A3E; --ink:#F5F1E6; --muted:rgba(245,241,230,.74);
  --faint:rgba(245,241,230,.16); --folio:rgba(245,241,230,.45); --accent:#D3A14A; }
@font-face { font-family:"Marcellus"; src:url("FONT_DISPLAY_EXT") format("woff2"); font-weight:400;
  unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF; }
@font-face { font-family:"Marcellus"; src:url("FONT_DISPLAY") format("woff2"); font-weight:400;
  unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD; }
@font-face { font-family:"Mulish"; src:url("FONT_SANS_EXT") format("woff2"); font-weight:200 1000;
  unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF; }
@font-face { font-family:"Mulish"; src:url("FONT_SANS") format("woff2"); font-weight:200 1000;
  unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD; }
* { box-sizing:border-box; margin:0; padding:0; }
html, body { width:1080px; height:1350px; background:var(--paper); overflow:hidden; }
#s { position:relative; width:1080px; height:1350px; overflow:hidden;
  background:linear-gradient(180deg,var(--lift) 0%,var(--paper) 58%,var(--paper) 100%); }
.cols { position:absolute; inset:0; opacity:.5; background:
  repeating-linear-gradient(90deg, transparent 0 118px, rgba(211,161,74,.05) 118px 119px);
  -webkit-mask-image:linear-gradient(180deg,transparent,#000 30%,#000 75%,transparent); }
.bloom { position:absolute; right:-220px; bottom:-120px; width:760px; height:760px; border-radius:50%;
  background:radial-gradient(closest-side, rgba(211,161,74,.12), rgba(211,161,74,0)); }
.grain { position:absolute; inset:0; opacity:.06; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='320'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix type='saturate' values='0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }
.logo { position:absolute; left:84px; top:70px; height:56px; width:calc(56px * LOGO_ASPECT);
  background:url("LOGO_URL") no-repeat left top / contain; }
.folio { position:absolute; right:84px; top:92px; font:500 20px/24px "Mulish",sans-serif; letter-spacing:.2em;
  text-transform:uppercase; color:var(--folio); font-variant-numeric:tabular-nums; text-align:right; }
.stage { position:absolute; left:84px; right:84px; top:190px; bottom:150px; display:flex; flex-direction:column; }
.kicker { font:600 22px/1.3 "Mulish",sans-serif; letter-spacing:.16em; text-transform:uppercase; color:var(--accent); }
.rule { width:96px; height:2px; background:var(--accent); margin:26px 0 34px; }
h1 { font:400 84px/1.06 "Marcellus",Georgia,serif; color:var(--ink); text-wrap:balance; }
h1 em { font-style:normal; color:var(--accent); }
.cover h1 { font-size:112px; line-height:1.02; }
.closing h1 { font-size:96px; }
.sub { font:400 37px/1.4 "Mulish",sans-serif; color:var(--muted); margin-top:34px; max-width:860px; }
ul { list-style:none; margin-top:40px; display:flex; flex-direction:column; gap:26px; }
li { position:relative; padding-left:40px; font:400 37px/1.42 "Mulish",sans-serif; color:var(--muted); }
li::before { content:""; position:absolute; left:2px; top:.62em; width:14px; height:14px; background:var(--accent); }
li b { font-weight:700; color:var(--ink); }
.blk { margin-top:34px; padding-top:26px; border-top:2px solid var(--faint); }
.blk:first-of-type { margin-top:40px; }
.blk .lab { font:600 22px/1.3 "Mulish",sans-serif; letter-spacing:.16em; text-transform:uppercase; color:var(--accent); margin-bottom:12px; }
.blk .tx { font:400 36px/1.42 "Mulish",sans-serif; color:var(--muted); }
.blk .tx b { font-weight:700; color:var(--ink); }
.chips { display:flex; flex-wrap:wrap; gap:14px; margin-top:44px; }
.chip { font:500 28px/1 "Mulish",sans-serif; color:var(--ink); border:2px solid rgba(211,161,74,.55);
  padding:15px 22px; letter-spacing:.02em; }
.note { font:500 26px/1.45 "Mulish",sans-serif; color:var(--folio); margin-top:36px; letter-spacing:.02em; }
.foot { position:absolute; left:84px; right:84px; bottom:62px; display:flex; justify-content:space-between; align-items:flex-end;
  border-top:2px solid var(--faint); padding-top:26px; }
.foot .h { font:500 22px/1.2 "Mulish",sans-serif; letter-spacing:.14em; color:var(--muted); }
.foot .n { font:600 24px/1.3 "Mulish",sans-serif; color:var(--accent); letter-spacing:.04em; text-align:right; max-width:640px; }
.cover .stage { justify-content:flex-end; padding-bottom:20px; }
.big { position:absolute; left:-14px; top:-30px; font:400 330px/1 "Marcellus",Georgia,serif; color:transparent;
  -webkit-text-stroke:2px rgba(211,161,74,.55); letter-spacing:.02em; }
.big2 { position:absolute; left:0; top:292px; font:600 24px/1.4 "Mulish",sans-serif; letter-spacing:.3em; color:rgba(245,241,230,.5); text-transform:uppercase; }
"""


def inline(text: str) -> str:
    """*vurgu* -> <em>, **kalın** -> <b>; gerisi kaçışlı."""
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    return t


def slide_html(s: dict, idx: int, total: int, series: str, handle: str, css: str) -> str:
    role = s.get("role", "body")
    parts = []
    if s.get("big"):
        parts.append(f'<div class="big">{html.escape(s["big"])}</div><div class="big2">{html.escape(s.get("big2", ""))}</div>')
    if s.get("kicker"):
        parts.append(f'<div class="kicker">{inline(s["kicker"])}</div><div class="rule"></div>')
    parts.append(f'<h1>{inline(s["title"])}</h1>')
    if s.get("sub"):
        parts.append(f'<p class="sub">{inline(s["sub"])}</p>')
    if s.get("points"):
        parts.append("<ul>" + "".join(f"<li>{inline(p)}</li>" for p in s["points"]) + "</ul>")
    for b in s.get("blocks", []):
        parts.append(f'<div class="blk"><div class="lab">{inline(b["label"])}</div>'
                     f'<div class="tx">{inline(b["text"])}</div></div>')
    if s.get("chips"):
        parts.append('<div class="chips">' + "".join(f'<span class="chip">{inline(c)}</span>' for c in s["chips"]) + "</div>")
    if s.get("note"):
        parts.append(f'<p class="note">{inline(s["note"])}</p>')
    nxt = s.get("next", "")
    foot = f'<div class="h">{html.escape(handle)}</div><div class="n">{inline(nxt)}</div>'
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><style>{css}</style></head>
<body><div id="s" class="{role}"><div class="cols"></div><div class="bloom"></div><div class="grain"></div>
<div class="logo"></div><div class="folio">{html.escape(series)} · {idx:02d}/{total:02d}</div>
<div class="stage" id="stage">{''.join(parts)}</div>
<div class="foot" id="foot">{foot}</div></div></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post_json")
    args = ap.parse_args()
    src = Path(args.post_json).resolve()
    data = json.loads(src.read_text(encoding="utf-8"))
    out = src.parent
    (out / "slides").mkdir(exist_ok=True)
    logo = Image.open(LOGO)
    css = (CSS.replace("FONT_DISPLAY_EXT", (FONTS / "marcellus-latin-ext-400-normal.woff2").as_uri())
              .replace("FONT_DISPLAY", (FONTS / "marcellus-latin-400-normal.woff2").as_uri())
              .replace("FONT_SANS_EXT", (FONTS / "mulish-latin-ext-wght-normal.woff2").as_uri())
              .replace("FONT_SANS", (FONTS / "mulish-latin-wght-normal.woff2").as_uri())
              .replace("LOGO_URL", LOGO.as_uri())
              .replace("LOGO_ASPECT", f"{logo.width / logo.height:.4f}"))
    slides = data["slides"]
    total = len(slides)
    series = data.get("series", "")
    handle = data.get("handle", "@m.o.n.a.law")
    problems = []
    files = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium_path(),
                                    args=["--force-color-profile=srgb", "--font-render-hinting=none", "--allow-file-access-from-files"])
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for i, s in enumerate(slides, 1):
            h = slide_html(s, i, total, series, handle, css)
            hf = out / "slides" / f"slide-{i:02d}.html"
            hf.write_text(h, encoding="utf-8")
            page.goto(hf.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(150)
            # Taşma: stage içeriği foot çizgisine girmemeli
            m = page.evaluate("""() => {
                const st = document.getElementById('stage');
                const ft = document.getElementById('foot');
                const kids = [...st.children].filter(k => !k.classList.contains('big') && !k.classList.contains('big2'));
                const last = kids[kids.length - 1].getBoundingClientRect();
                return {bottom: last.bottom, foot: ft.getBoundingClientRect().top,
                        top: st.getBoundingClientRect().top, first: kids[0].getBoundingClientRect().top};
            }""")
            gap = m["foot"] - m["bottom"]
            if s.get("role") != "cover" and gap < 24:
                problems.append(f"Slayt {i:02d} sığmıyor: içerik alt çizgiye {gap:.0f}px yakın/taşıyor")
            if s.get("role") == "cover" and m["first"] < 190:
                problems.append(f"Slayt {i:02d} (kapak) sığmıyor: üst taşma")
            f = out / "slides" / f"slide-{i:02d}.jpg"
            page.screenshot(path=str(f), type="jpeg", quality=93)
            files.append(f)
            print(f"  {i:02d} {s.get('role','body'):7s} boşluk {gap:5.0f}px")
        browser.close()
    # kapak
    Image.open(files[0]).save(out / "cover.jpg", quality=93)
    # contact sheet
    cols = 5
    rows = (total + cols - 1) // cols
    tw, th = 360, 450
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 12, rows * th + (rows + 1) * 12), (24, 24, 24))
    for n, f in enumerate(files):
        im = Image.open(f).resize((tw, th))
        sheet.paste(im, (12 + (n % cols) * (tw + 12), 12 + (n // cols) * (th + 12)))
    sheet.save(out / "contact-sheet.jpg", quality=88)
    if problems:
        print("DURDU:", *problems, sep="\n  ")
        sys.exit(1)
    print(f"{total} slayt: {out / 'slides'}")


if __name__ == "__main__":
    main()
