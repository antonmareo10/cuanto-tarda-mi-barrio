"""Capturas rápidas de la web (uso: python capturas.py URL CARPETA)."""
import sys
from playwright.sync_api import sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, nom in ((390, 844, "movil"), (1280, 800, "escritorio")):
        pg = b.new_page(viewport={"width": w, "height": h})
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(url + "#b=1004", wait_until="networkidle")
        pg.wait_for_selector(".ficha")
        pg.screenshot(path=f"{out}/{nom}_ficha.png", full_page=True)
        pg.goto(url + "#b=1201&tipo=4&plazo=30", wait_until="networkidle")
        pg.reload(wait_until="networkidle")
        pg.wait_for_selector("#mapa-svg svg")
        pg.locator("#mapa").screenshot(path=f"{out}/{nom}_mapa.png")
        pg.locator("#porque").screenshot(path=f"{out}/{nom}_porque.png")
        print(nom, "errores:", errs)
    b.close()
