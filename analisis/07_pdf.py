"""Convierte estudio/informe.html en PDF con Chromium (Playwright)."""
from playwright.sync_api import sync_playwright

from comun import RAIZ

r = RAIZ / "estudio"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto((r / "informe.html").as_uri(), wait_until="networkidle")
    pg.pdf(path=str(r / "informe.pdf"), format="A4", print_background=True, prefer_css_page_size=True)
    b.close()
print("informe.pdf")
