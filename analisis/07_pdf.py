"""Convierte estudio/informe.html en PDF con Chromium (Playwright)."""
from playwright.sync_api import sync_playwright

from comun import RAIZ

r = RAIZ / "estudio"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto((r / "informe.html").as_uri(), wait_until="networkidle")
    pg.pdf(path=str(r / "informe.pdf"), format="A4", print_background=True, prefer_css_page_size=True,
           display_header_footer=True, header_template="<span></span>",
           footer_template='<div style="width:100%;text-align:center;font:8px Arial,sans-serif;color:#5b6578">'
                           'Las fronteras invisibles · <span class="pageNumber"></span> de <span class="totalPages"></span></div>')
    b.close()
# autor y título en los metadatos del PDF
from pypdf import PdfReader, PdfWriter

w = PdfWriter(clone_from=PdfReader(str(r / "informe.pdf")))
w.add_metadata({"/Title": "Las fronteras invisibles. Estudio sobre los avisos de los vecinos de Madrid",
                "/Author": "Antonio González Fernández"})
w.write(str(r / "informe.pdf"))
print("informe.pdf")
