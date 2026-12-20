"""Pruebas de la web en Chromium, Firefox y WebKit, a 390 y 1280 px.

Uso:  python pruebas/prueba_web.py http://127.0.0.1:8765/ [carpeta_capturas]
Necesita Playwright y axe-core (ruta a axe.min.js en la variable AXE_JS).
Comprueba: sin errores de consola, sin peticiones a otros dominios, sin desbordamiento
horizontal, buscador (calle y barrio, con teclado), cambio de plazo, mapa, ranking,
enlace directo y accesibilidad con axe (WCAG 2.1 A y AA más buenas prácticas).
"""
import json
import os
import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
AXE = open(os.environ.get("AXE_JS", r"C:\Users\anton\nosync\cuanto-tarda-mi-barrio\axe\package\axe.min.js"), encoding="utf-8").read()
HOST = urlparse(URL).netloc
fallos, resumen = [], []


def comprueba(cond, msg):
    if not cond:
        fallos.append(msg)


def axe(pg, donde, etiqueta):
    pg.evaluate(AXE)
    r = pg.evaluate("async () => await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}})")
    v = [(x["id"], x["impact"], len(x["nodes"]), x["nodes"][0]["target"]) for x in r["violations"]]
    comprueba(not v, f"{etiqueta} axe {donde}: {v}")
    return len(v), len(r["passes"])


def desborde(pg):
    return pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")


with sync_playwright() as p:
    for motor in ("chromium", "firefox", "webkit"):
        b = getattr(p, motor).launch()
        for ancho, alto in ((390, 844), (1280, 800)):
            et = f"[{motor} {ancho}]"
            ctx = b.new_context(viewport={"width": ancho, "height": alto}, locale="es-ES", reduced_motion="reduce")
            pg = ctx.new_page()
            errores, externas = [], []
            pg.on("console", lambda m: errores.append(m.text) if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: errores.append(str(e)))
            pg.on("request", lambda r: externas.append(r.url) if urlparse(r.url).netloc not in (HOST, "") else None)
            pg.on("requestfailed", lambda r: errores.append("fallo de red " + r.url))

            pg.goto(URL, wait_until="networkidle")
            pg.wait_for_selector("#mapa-svg svg path.b")
            comprueba(pg.locator("#mapa-svg path.b").count() == 131, f"{et} el mapa no tiene 131 barrios")
            comprueba(pg.locator("#c-n").inner_text().strip() not in ("", "…"), f"{et} cifras de ciudad vacías")
            comprueba(desborde(pg) <= 0, f"{et} desbordamiento horizontal en portada: {desborde(pg)}")
            v0, pases0 = axe(pg, "portada", et)

            # Buscador por calle con teclado
            q = pg.locator("#q")
            q.click()
            q.press_sequentially("bravo mur", delay=25)
            pg.wait_for_selector("#sugerencias li[role=option]:not(.nada)")
            pg.wait_for_function("() => [...document.querySelectorAll('#sugerencias li')].some(l => /Bravo Murillo/i.test(l.textContent))")
            comprueba(q.get_attribute("aria-expanded") == "true", f"{et} combobox no expandido")
            pg.keyboard.press("ArrowDown")
            comprueba(bool(q.get_attribute("aria-activedescendant")), f"{et} sin aria-activedescendant")
            pg.keyboard.press("Enter")
            pg.wait_for_selector(".ficha .calle-nota")
            comprueba("Bravo Murillo" in pg.locator(".calle-nota").inner_text(), f"{et} la nota de calle no cita la calle")
            comprueba(pg.locator(".ficha .chip").count() >= 2, f"{et} faltan los barrios de la calle")
            v1, _ = axe(pg, "ficha con calle", et)

            # Buscador: maneras corrientes de escribir una calle o un barrio
            for texto, esperado in (("Calle de Alcalá", "Calle de Alcalá"), ("Paseo de la Castellana", "Paseo de la Castellana"),
                                    ("Avda. de la Albufera", "Avenida de la Albufera"), ("dr esquerdo", "Doctor Esquerdo"),
                                    ("El Pilar", "Pilar"), ("calle de alcalá, 100", "Calle de Alcalá"), ("Pº de la Castellana", "Paseo de la Castellana"),
                                    ("principe vergara", "Príncipe de Vergara"), ("odonnell", "O'Donnell"), ("barrio del pilar", "Pilar"),
                                    ("pza mayor", "Plaza Mayor"), ("lavapies", "Lavapiés"), ("pio xii", "Pío XII")):
                q.fill("")
                q.press_sequentially(texto, delay=10)
                pg.wait_for_selector("#sugerencias li[role=option]")
                primera = pg.locator("#sugerencias li[role=option]").first.inner_text()
                comprueba(esperado in primera, f"{et} buscar «{texto}» da «{primera}»")
            q.fill("")
            q.press_sequentially("28005", delay=10)
            pg.wait_for_selector("#sugerencias li.nada")
            comprueba("código postal" in pg.locator("#sugerencias").inner_text(), f"{et} mensaje de código postal")
            pg.keyboard.press("Escape")

            # Buscador por barrio con tilde y sin ella
            q.fill("")
            q.press_sequentially("chamberi", delay=25)
            pg.wait_for_selector("#sugerencias li[role=option]")
            comprueba("Chamberí" in pg.locator("#sugerencias").inner_text(), f"{et} no encuentra Chamberí sin tilde")
            pg.keyboard.press("Escape")
            q.fill("")
            q.press_sequentially("aluche", delay=25)
            pg.wait_for_selector("#sugerencias li[role=option]")
            pg.keyboard.press("Enter")
            pg.wait_for_function("() => document.querySelector('.ficha h3') && document.querySelector('.ficha h3').textContent === 'Aluche'")
            comprueba("b=1004" in pg.url, f"{et} la URL no recoge el barrio")
            p7 = pg.locator(".ficha .dato .valor").first.inner_text()

            # Cambio de plazo
            pg.locator('#plazo label:has(input[value="30"])').click()
            pg.wait_for_function("() => document.querySelector('.ficha .dato .etq').textContent.includes('30')")
            p30 = pg.locator(".ficha .dato .valor").first.inner_text()
            comprueba(p7 != p30, f"{et} el plazo no cambia la cifra ({p7} / {p30})")
            comprueba("plazo=30" in pg.url, f"{et} la URL no recoge el plazo")

            # Mapa: botón del caso más claro (zonas verdes con lotes), y clic en un barrio
            pg.locator("#ver-hallazgo").click()
            pg.wait_for_selector("#mapa-svg path.lim-l")
            comprueba(pg.locator("#sel-grupo option:checked").inner_text() == "Zonas verdes y arbolado", f"{et} botón del hallazgo")
            comprueba(pg.locator("#mapa-lotes table tbody tr").count() == 6, f"{et} tabla de lotes del mapa")
            pg.select_option("#sel-medida", "pct")
            pg.select_option("#sel-medida", "dif")
            pg.locator('#mapa-svg path.b[data-c="1201"]').dispatch_event("click")
            pg.wait_for_function("() => document.querySelector('.ficha h3').textContent === 'Orcasitas'")
            comprueba(pg.locator("#mapa-svg path.sel").count() == 1, f"{et} barrio no marcado en el mapa")

            # Acercar el centro en el mapa
            vb0 = pg.locator("#mapa-svg svg").get_attribute("viewBox")
            pg.locator("#zoom-centro").click()
            vb1 = pg.locator("#mapa-svg svg").get_attribute("viewBox")
            comprueba(vb0 != vb1 and pg.locator("#zoom-centro").get_attribute("aria-pressed") == "true", f"{et} el mapa no se acerca al centro")
            if OUT:
                pg.locator(".mapa-fig").screenshot(path=f"{OUT}/{motor}_{ancho}_mapa_centro.png")
            pg.locator("#zoom-centro").click()
            comprueba(pg.locator("#mapa-svg svg").get_attribute("viewBox") == vb0, f"{et} el mapa no vuelve a toda la ciudad")

            # Ranking
            comprueba(pg.locator("#sel-orden").input_value() == "nombre", f"{et} el ranking no sale por nombre")
            comprueba(pg.locator("#tabla-ranking tbody tr.actual").count() == 1, f"{et} el ranking no marca el barrio")
            pg.locator("#ver-todos").click()
            n_filas = pg.locator("#tabla-ranking tbody tr").count()
            comprueba(n_filas >= 125, f"{et} el ranking completo tiene {n_filas} filas")
            pg.select_option("#sel-distrito", "6")
            comprueba(pg.locator("#tabla-ranking tbody tr").count() == 6, f"{et} filtro de distrito")
            pg.select_option("#sel-distrito", "0")
            pg.select_option("#sel-contrato", "0")
            comprueba(pg.locator("#lotes-tabla tbody tr").count() == 6, f"{et} tabla de lotes")
            comprueba(desborde(pg) <= 0, f"{et} desbordamiento horizontal tras interactuar: {desborde(pg)}")
            v2, pases2 = axe(pg, "todo desplegado", et)

            # Enlace directo a un distrito
            pg2 = ctx.new_page()
            pg2.on("pageerror", lambda e: errores.append(str(e)))
            pg2.goto(URL + "#d=7&plazo=30", wait_until="networkidle")
            pg2.wait_for_selector(".ficha h3")
            comprueba(pg2.locator(".ficha h3").inner_text() == "Chamberí", f"{et} enlace directo a distrito")
            comprueba(desborde(pg2) <= 0, f"{et} desbordamiento en ficha de distrito")
            if OUT:
                pg2.goto(URL + "#b=1004", wait_until="networkidle")
                pg2.wait_for_selector(".ficha h3")
                pg2.screenshot(path=f"{OUT}/{motor}_{ancho}_inicio.png")
                pg2.screenshot(path=f"{OUT}/{motor}_{ancho}_completa.png", full_page=True)
                pg2.goto(URL + "#b=1201&plazo=30&tipo=4", wait_until="networkidle")
                pg2.reload(wait_until="networkidle")
                pg2.wait_for_selector("#mapa-svg path.lim-l")
                pg2.locator(".mapa-fig").scroll_into_view_if_needed()
                pg2.locator(".mapa-fig").screenshot(path=f"{OUT}/{motor}_{ancho}_mapa.png")
                pg2.locator("#mapa-svg").screenshot(path=f"{OUT}/{motor}_{ancho}_mapa_solo.png")
            pg2.close()

            cookies = ctx.cookies()
            almacen = pg.evaluate("() => localStorage.length + sessionStorage.length")
            comprueba(not errores, f"{et} consola: {errores[:5]}")
            comprueba(not externas, f"{et} peticiones externas: {externas[:5]}")
            comprueba(not cookies and almacen == 0, f"{et} cookies o almacenamiento: {cookies} {almacen}")
            resumen.append({"motor": motor, "version": b.version, "ancho": ancho, "errores_consola": len(errores),
                            "peticiones_externas": len(externas), "violaciones_axe": v0 + v1 + v2,
                            "reglas_axe_superadas": pases2, "cookies": len(cookies)})
            ctx.close()
        b.close()

print(json.dumps(resumen, indent=1, ensure_ascii=False))
if OUT:
    json.dump({"resumen": resumen, "fallos": fallos}, open(f"{OUT}/resultado_pruebas.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
if fallos:
    print("\nFALLOS:")
    for f in fallos:
        print(" -", f)
    sys.exit(1)
print("\nTODO CORRECTO:", len(resumen), "combinaciones")
