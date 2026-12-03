#!/usr/bin/env python3
"""resources/logo.png dosyasını yeniden üretir: şeffaf zemin, iki renkli "M.O.N.A. HUKUK" yazısı ve
"ANTALYA · TÜRKİYE" altyazısı (sitenin başlığıyla aynı). Şablon logoyu olduğu gibi (renkleriyle) basar.
Gerçek logo dosyası gelirse bu dosyanın yerine onu koy (şeffaf PNG, en az 200 px genişlik)."""
import base64
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

SKILL = Path(__file__).resolve().parent.parent
FONT = SKILL / "resources/fonts/marcellus-latin-400-normal.woff2"
SANS = SKILL / "resources/fonts/mulish-latin-wght-normal.woff2"
OUT = SKILL / "resources/logo.png"

# Sitenin başlığıyla aynı: "M.O.N.A. HUKUK" (Marcellus, krem) + altında "ANTALYA · TÜRKİYE" (Mulish, altın).
HTML = f"""<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: "CG"; src: url("file://{FONT}"); font-weight: 400; }}
@font-face {{ font-family: "AS"; src: url("file://{SANS}"); font-weight: 200 1000; }}
html, body {{ margin: 0; background: transparent; }}
.mark {{ display: inline-block; padding: 60px; }}
.name {{ font-family: "CG", serif; font-weight: 400; font-size: 230px; line-height: 1; letter-spacing: .01em;
  color: #F5F1E6; white-space: nowrap; }}
.sub {{ font-family: "AS", sans-serif; font-weight: 500; font-size: 62px; line-height: 1; letter-spacing: .24em;
  color: #D3A14A; margin-top: 38px; white-space: nowrap; text-transform: uppercase; }}
</style><div class="mark"><div class="name">M.O.N.A. HUKUK</div><div class="sub">Antalya · Türkiye</div></div>"""


def main():
    tmp = OUT.with_suffix(".tmp.png")
    with sync_playwright() as p:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from render_reel import chromium_path
        b = p.chromium.launch(executable_path=chromium_path(), args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1600, "height": 1100})
        page_file = OUT.with_suffix(".tmp.html")
        page_file.write_text(HTML, encoding="utf-8")
        pg.goto(page_file.as_uri())
        pg.evaluate("Promise.all([document.fonts.load('400 100px CG'), document.fonts.load('500 40px AS')])")
        page_file.unlink()
        pg.screenshot(path=str(tmp), omit_background=True, full_page=True)
        b.close()
    im = Image.open(tmp).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    im.save(OUT, optimize=True)
    tmp.unlink()
    print(f"logo.png yazıldı: {im.size[0]}x{im.size[1]}")


if __name__ == "__main__":
    main()
