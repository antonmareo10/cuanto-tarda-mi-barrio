"""Genera el vídeo de demostración de «¿Cuánto tarda mi barrio?» (sin voz, con rótulos en pantalla).

Qué hace, en orden:
  1. Sirve la carpeta web/ en local (python -m http.server en un puerto libre) y la cierra al acabar.
  2. Recorre la web con Playwright (Chromium) y guarda una captura por fotograma, con su duración.
  3. Dibuja con Pillow la portada, los rótulos y el cierre, y lo monta todo con ffmpeg
     (1920 x 1080, 25 fps, H.264, pista de audio en silencio).
  4. Saca el póster y comprueba duración, tamaño y formato con ffprobe.

Uso:
    python video/hacer_video.py                      # graba y monta web/video/video_demo.mp4 y web/video/video_demo_poster.png
    python video/hacer_video.py --tmp C:/ruta/tmp    # carpeta de trabajo (por defecto, una temporal que se borra)
    python video/hacer_video.py --solo-montaje --tmp C:/ruta/tmp   # rehace el montaje sin volver a grabar
    python video/hacer_video.py --url https://...    # añade la dirección pública al cierre, cuando exista

Necesita: playwright (con Chromium instalado), pillow, numpy y ffmpeg/ffprobe en el PATH.
Tipos de letra: los que usa la web en Windows (Segoe UI y Palatino Linotype); si faltan, DejaVu.

Las cifras de los rótulos no se inventan aquí: antes de grabar se comprueba que cada una aparece
en la web servida o en resultados/. Si los datos cambian, el guion se para y dice qué rótulo revisar.
"""
import argparse
import json
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
RESULTADOS = RAIZ / "resultados"
W, H, FPS = 1920, 1080, 25
XF = 10                      # fundido entre tramos: 10 fotogramas = 0,4 s
CERCA = (1280, 720)          # ventana x 1,5 = 1920 x 1080: la letra de la web se lee bien
LEJOS = (1536, 864)          # ventana x 1,25 = 1920 x 1080: cabe el mapa entero
TINTA, PAPEL, ACENTO = (20, 33, 61), (251, 250, 247), (224, 161, 0)
AZUL_CLARO, NARANJA_CLARO = (143, 184, 224), (233, 166, 107)

# ---------------------------------------------------------------- rótulos (texto en pantalla)
ROTULOS = {
    "a1": "728.999 avisos de vecinos de Madrid en 2026, barrio a barrio.",
    "a2": "Escribe tu calle o tu barrio.",
    "a3": "La calle lleva a la ficha de su barrio. Aquí, Bellas Vistas.",
    "a4": "49 % con resolución en 7 días. Lo normal para sus avisos: 62 %.",
    "a5": "Y tipo por tipo de aviso, comparado con toda Madrid.",
    "c1": "El mapa de los 131 barrios. Azul: se resuelve más de lo normal. Naranja: menos.",
    "c2": "Zonas verdes, a 30 días. La línea gruesa separa los lotes del contrato.",
    "c3": "Bellas Vistas: 32 %. Al otro lado del límite, Ciudad Universitaria: 68 %.",
    "p1": "No se ordena por la renta del barrio: de −1,2 a +1,8 puntos entre tramos.",
    "p2": "Zonas verdes: entre barrios vecinos, 21,5 puntos de diferencia media si los separa un límite de lote; 7,8 si comparten lote.",
    "p3": "No prueba la causa ni evalúa a ninguna empresa. Dice dónde mirar.",
    "d1": "Tabla de los 131 barrios: resueltos, lo normal y la diferencia.",
    "d2": "La raya fina es el margen de error del cálculo.",
    "d3": "60 de los 131 barrios se separan con claridad de lo normal, a 7 días.",
    "e1": "Cuentan todos los avisos recibidos, también los 165.915 sin resolución registrada.",
    "e2": "«Resuelto» no siempre es «arreglado»: la propia web lo avisa.",
    "e3": "Comparar barrios no es juzgar a nadie: es saber qué esperar y dónde mirar.",
    "e4": "Siete conjuntos de datos de datos.madrid.es, con licencia CC BY 4.0.",
}
CIERRE = "Datos abiertos del Ayuntamiento de Madrid · código abierto · sin cookies"
AUTOR = "Antonio González Fernández"


# ---------------------------------------------------------------- tipos de letra
def _fuente(candidatas, size):
    for ruta in candidatas:
        try:
            return ImageFont.truetype(ruta, size)
        except OSError:
            continue
    raise SystemExit("No encuentro ningún tipo de letra de: " + ", ".join(candidatas))


def sans(size, negrita=False):
    return _fuente(["C:/Windows/Fonts/segoeuib.ttf" if negrita else "C:/Windows/Fonts/seguisb.ttf",
                    "C:/Windows/Fonts/segoeui.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"], size)


def serif(size):
    return _fuente(["C:/Windows/Fonts/palab.ttf", "C:/Windows/Fonts/georgiab.ttf", "DejaVuSerif-Bold.ttf"], size)


def es(n, dec=1):
    """Número con coma decimal, como en la web."""
    return f"{n:.{dec}f}".replace(".", ",")


# ---------------------------------------------------------------- grabación
CURSOR_JS = """(() => {
  document.documentElement.style.scrollBehavior = 'auto';
  const d = document.createElement('div'); d.id = 'cursor-demo';
  d.innerHTML = '<svg width="30" height="36" viewBox="0 0 17 20"><path d="M1 1 L1 16 L5 12.5 L8 19 L10.6 17.8 L7.7 11.6 L13 11.6 Z" fill="#fff" stroke="#111" stroke-width="1.3" stroke-linejoin="round"/></svg>';
  Object.assign(d.style, {position: 'fixed', left: '0px', top: '0px', zIndex: 2147483647, pointerEvents: 'none'});
  const a = document.createElement('div'); a.id = 'clic-demo';
  Object.assign(a.style, {position: 'fixed', width: '46px', height: '46px', marginLeft: '-23px', marginTop: '-23px', borderRadius: '50%',
    border: '4px solid #e0a100', background: 'rgba(224,161,0,.18)', opacity: 0, zIndex: 2147483646, pointerEvents: 'none'});
  document.body.append(a, d); })()"""


class Grabadora:
    """Guarda capturas y su duración por tramos; el cursor y el anillo de clic se pintan dentro de la página."""

    def __init__(self, pg, carpeta):
        self.pg, self.carpeta, self.n = pg, carpeta, 0
        self.x, self.y = 900, 500
        self.tramos, self.act, self.rot_abierto = [], None, None

    def tramo(self, nombre):
        self.rotulo(None) if self.act else None
        self.act = {"nombre": nombre, "fotos": [], "rotulos": []}
        self.tramos.append(self.act)

    def t(self):
        return sum(d for _, d in self.act["fotos"])

    def foto(self, dur):
        f = f"f{self.n:05d}.jpg"
        self.n += 1
        self.pg.screenshot(path=str(self.carpeta / f), type="jpeg", quality=95)
        self.act["fotos"].append([f, dur])

    def espera(self, s):
        self.foto(s)

    def rotulo(self, clave, pos="abajo"):
        """Abre un rótulo en el instante actual (o cierra el que haya con clave None)."""
        if self.rot_abierto:
            self.rot_abierto[1] = round(self.t(), 3)
            self.rot_abierto = None
        if clave:
            self.rot_abierto = [round(self.t(), 3), None, clave, pos]
            self.act["rotulos"].append(self.rot_abierto)

    def usa(self, pg):
        self.pg = pg

    def cursor(self, x, y, real=True):
        self.pg.evaluate("([x, y]) => { const d = document.getElementById('cursor-demo'); d.style.left = x + 'px'; d.style.top = y + 'px'; }", [x, y])
        if real:
            self.pg.mouse.move(x, y)
        self.x, self.y = x, y

    def junto(self, sel, fx=0.5, fy=0.5):
        """Punto de la ventana dentro (o al lado) de un elemento: fx y fy son fracciones de su caja."""
        b = self.pg.locator(sel).first.bounding_box()
        return round(b["x"] + b["width"] * fx), round(b["y"] + b["height"] * fy)

    def mueve(self, x, y, s=1.0, real=True):
        """Mueve el cursor dibujado; con real=False el ratón de verdad se queda quieto (no dispara el paso por encima)."""
        pasos = max(2, int(s * FPS))
        x0, y0 = self.x, self.y
        for k in range(1, pasos + 1):
            u = k / pasos
            u = u * u * (3 - 2 * u)
            self.cursor(round(x0 + (x - x0) * u), round(y0 + (y - y0) * u), real)
            self.foto(1 / FPS)

    def anillo(self, visible):
        self.pg.evaluate("([x, y, v]) => { const a = document.getElementById('clic-demo'); a.style.left = x + 'px'; a.style.top = y + 'px'; a.style.opacity = v; }",
                         [self.x, self.y, 1 if visible else 0])

    def clic(self, accion=None, tras=None):
        """Anillo de clic + la acción (por defecto, un clic real del ratón)."""
        self.anillo(True)
        self.foto(0.12)
        accion() if accion else self.pg.mouse.click(self.x, self.y)
        self.pg.wait_for_timeout(200)
        if tras:
            tras()
        self.foto(0.3)
        self.anillo(False)

    def baja_a(self, y_obj, s=1.4):
        y0 = self.pg.evaluate("scrollY")
        pasos = max(2, int(s * FPS))
        for k in range(1, pasos + 1):
            u = k / pasos
            u = u * u * (3 - 2 * u)
            self.pg.evaluate("y => window.scrollTo(0, y)", round(y0 + (y_obj - y0) * u))
            self.foto(1 / FPS)

    def salta(self, y):
        self.pg.evaluate("y => window.scrollTo(0, y)", round(y))
        self.pg.wait_for_timeout(80)

    def centro(self, sel):
        b = self.pg.locator(sel).first.bounding_box()
        return round(b["x"] + b["width"] / 2), round(b["y"] + b["height"] / 2)

    def top(self, sel):
        return self.pg.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return r.top + scrollY; }", sel)

    def teclea(self, texto, por=0.11):
        for ch in texto:
            self.pg.keyboard.type(ch)
            self.pg.wait_for_timeout(40)
            self.foto(por)

    def punto_barrio(self, cod):
        """Un punto de la ventana que cae dentro del barrio del mapa (para pasar el cursor por encima)."""
        p = self.pg.evaluate("""c => {
            const el = document.querySelector('#mapa-svg path.b[data-c="' + c + '"]'), caja = document.querySelector('#mapa-svg svg').getBoundingClientRect();
            const r = el.getBoundingClientRect(), ok = [];
            const x0 = Math.max(r.left, caja.left) + 4, x1 = Math.min(r.right, caja.right) - 4;
            const y0 = Math.max(r.top, caja.top, 0) + 4, y1 = Math.min(r.bottom, caja.bottom, innerHeight) - 4;
            for (let i = 0; i <= 24; i++) for (let j = 0; j <= 24; j++) {
              const x = x0 + (x1 - x0) * i / 24, y = y0 + (y1 - y0) * j / 24;
              if (document.elementFromPoint(x, y) === el) ok.push([x, y]);
            }
            if (!ok.length) return null;
            const mx = ok.reduce((s, p) => s + p[0], 0) / ok.length, my = ok.reduce((s, p) => s + p[1], 0) / ok.length;
            ok.sort((a, b) => Math.hypot(a[0] - mx, a[1] - my) - Math.hypot(b[0] - mx, b[1] - my));
            return ok[0]; }""", cod)
        if not p:
            raise SystemExit(f"El barrio {cod} no se ve en el mapa: revisa el encuadre.")
        return round(p[0]), round(p[1])


def exige(texto, *trozos, donde=""):
    """Para si una cifra de un rótulo ya no está en la web."""
    plano = " ".join(texto.split())
    for t in trozos:
        if t not in plano:
            raise SystemExit(f"La cifra o el texto «{t}» ya no aparece en {donde}. Revisa los rótulos antes de grabar.")


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def graba(tmp):
    from playwright.sync_api import sync_playwright

    fotos = tmp / "fotos"
    if fotos.exists():
        shutil.rmtree(fotos)
    fotos.mkdir(parents=True)
    puerto = puerto_libre()
    servidor = subprocess.Popen([sys.executable, "-m", "http.server", str(puerto), "--bind", "127.0.0.1", "-d", str(WEB)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{puerto}/"
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(base, timeout=1).close()
                break
            except OSError:
                time.sleep(0.2)
        else:
            raise SystemExit("El servidor local no responde.")
        with sync_playwright() as p:
            nav = p.chromium.launch(args=["--hide-scrollbars"])

            def abre(ventana, escala, ancla=""):
                """Una página de 1920 x 1080 píxeles reales: (ventana) x (escala)."""
                ctx = nav.new_context(viewport={"width": ventana[0], "height": ventana[1]}, device_scale_factor=escala,
                                      reduced_motion="reduce", locale="es-ES")
                pg = ctx.new_page()
                pg.goto(base + ancla, wait_until="networkidle")
                pg.wait_for_function("document.querySelector('#c-n').textContent.length > 2")
                pg.evaluate("document.fonts.ready.then(() => true)")
                pg.evaluate(CURSOR_JS)
                return pg

            cerca = abre(CERCA, 1920 / CERCA[0])                 # letra grande: ficha, tablas y método
            lejos = abre(LEJOS, 1920 / LEJOS[0], "#b=601")       # el mapa entero cabe en pantalla; mismo barrio elegido
            g = Grabadora(cerca, fotos)
            pg = cerca

            # ---------- A: cabecera, buscador y ficha del barrio
            g.tramo("A")
            exige(pg.inner_text("#cifras-ciudad"), "728.999", donde="la cabecera")
            g.cursor(*g.junto(".cabecera", 0.80, 0.50))
            g.rotulo("a1")
            g.espera(5.4)
            g.rotulo(None)
            g.mueve(*g.junto("#q", 0.28, 0.5), 0.9)
            g.clic()
            pg.wait_for_timeout(900)          # el callejero se carga al entrar en el buscador
            g.rotulo("a2")
            g.teclea("Bravo Murillo")
            pg.wait_for_timeout(300)
            g.espera(1.5)
            exige(pg.inner_text("#sugerencias li >> nth=0"), "Calle de Bravo Murillo", donde="las sugerencias del buscador")
            g.mueve(*g.junto("#sugerencias li >> nth=0", 0.28, 0.5), 0.7)
            g.espera(1.2)
            g.rotulo(None)
            y0 = pg.evaluate("scrollY")
            g.clic(tras=lambda: pg.evaluate("y => window.scrollTo(0, y)", y0))   # la web salta a la ficha; aquí se baja poco a poco
            g.baja_a(g.top("#barrio"), 1.5)
            ficha = pg.inner_text("#ficha")
            exige(ficha, "Bellas Vistas", "Calle de Bravo Murillo", "49 %", "lo normal para sus avisos: 62 %", donde="la ficha del barrio")
            g.rotulo("a3")
            g.mueve(*g.junto("#ficha .calle-nota", 0.80, 0.55), 0.9)
            g.espera(4.4)
            g.rotulo(None)
            g.espera(0.4)
            g.rotulo("a4")
            g.mueve(*g.junto("#ficha .dato", 0.62, 0.52), 0.8)
            g.espera(5.6)
            g.rotulo(None)
            g.baja_a(g.top("#ficha .frase") - 30, 1.4)
            g.rotulo("a5")
            g.mueve(*g.junto("#ficha .tabla-tipos tbody tr >> nth=1", 0.30, 0.62), 0.9)
            g.espera(5.4)
            g.rotulo(None)
            g.espera(0.5)

            # ---------- C: mapa, zonas verdes con los límites de lote
            g.usa(lejos)
            pg = lejos
            g.tramo("C")
            g.salta(g.top("#mapa") - 10)
            g.cursor(*g.junto("#mapa .nota-sec", 0.95, 0.2))
            exige(pg.inner_text("#mapa"), "El mapa de los 131 barrios", "Azul: se resuelve más de lo normal. Naranja: menos.", donde="el mapa")
            g.rotulo("c1")
            g.espera(1.2)
            g.mueve(*g.junto("#ver-hallazgo", 0.66, 0.55), 1.0)
            g.espera(4.0)
            g.rotulo(None)
            g.espera(0.3)
            g.clic()
            exige(pg.inner_text("#mapa-pie"), "zonas verdes y arbolado", "resueltos en 30 días", "La línea gruesa separa los lotes del contrato", donde="el pie del mapa")
            g.espera(0.7)
            g.baja_a(g.top("#mapa .mapa-fig") - 104, 1.2)
            g.rotulo("c2", "arriba")
            g.mueve(*g.junto("#mapa-lotes table", 0.5, 0.45), 1.0, real=False)   # sin pasar por encima de ningún barrio
            g.espera(5.4)
            g.rotulo(None)
            g.espera(0.4)
            g.mueve(*g.centro("#zoom-centro"), 0.8, real=False)
            g.cursor(g.x, g.y)
            g.clic()
            g.espera(0.6)
            g.mueve(*g.punto_barrio(601), 0.9)
            exige(pg.inner_text("#mapa-info"), "Bellas Vistas", "32 % resueltos en 30 días", donde="el panel del mapa")
            g.rotulo("c3", "arriba")
            g.espera(3.4)
            g.mueve(*g.punto_barrio(903), 0.8)
            exige(pg.inner_text("#mapa-info"), "Ciudad Universitaria", "68 % resueltos en 30 días", donde="el panel del mapa")
            g.espera(4.2)
            g.rotulo(None)
            g.espera(0.5)

            # ---------- P: ¿de qué depende? Renta y lotes (a 30 días, como en el mapa)
            g.usa(cerca)
            pg = cerca
            pg.evaluate("document.querySelector('#ver-hallazgo').click()")
            g.tramo("P")
            g.salta(g.top("#porque") + 44)
            g.cursor(*g.junto("#porque .dos", 0.55, 0.30))
            exige(pg.inner_text("#renta-texto"), "en 30 días", "va de −1,2 a +1,8 puntos", donde="el texto de la renta")
            exige(pg.inner_text("#lotes-tabla"), "21,5 puntos", "y de 7,8 cuando están en el mismo lote", donde="la tabla de lotes")
            exige(pg.inner_text("#aviso-lotes"), "no evalúa a ninguna empresa", "dónde mirar", donde="el aviso de lectura")
            g.rotulo("p1")
            g.mueve(*g.junto("#renta-grafico table", 0.82, 0.30), 1.0)
            g.espera(5.2)
            g.rotulo(None)
            g.espera(0.3)
            g.baja_a(g.top("#lotes-tabla > p") - 300, 1.3)
            g.rotulo("p2")
            g.mueve(*g.junto("#lotes-tabla > p", -0.025, 0.30), 0.8)
            g.espera(7.2)
            g.rotulo(None)
            g.espera(0.3)
            g.baja_a(g.top("#aviso-lotes") - 330, 1.0)
            g.rotulo("p3")
            g.mueve(*g.junto("#aviso-lotes", 0.70, 1.12), 0.8)
            g.espera(5.8)
            g.rotulo(None)
            g.espera(0.4)

            # ---------- D: tabla de barrios con margen de error (todos los avisos, 7 días)
            g.tramo("D")
            pg.select_option("#sel-grupo", "-1")
            pg.evaluate("document.querySelector('input[name=plazo][value=\"7\"]').click()")
            pg.select_option("#sel-orden", "nombre")
            g.salta(g.top("#ranking") - 10)
            g.cursor(*g.junto("#ranking .nota-sec", 0.95, 0.5))
            exige(pg.inner_text("#ranking-nota"), "131 barrios", "en 7 días", "La raya fina es el margen de error", donde="la nota de la tabla")
            dif = json.loads((RESULTADOS / "barrios_diferencia_clara.json").read_text(encoding="utf-8"))["plazo7"]
            if (dif["con_diferencia_clara"], dif["barrios"]) != (60, 131):
                raise SystemExit("resultados/barrios_diferencia_clara.json ya no dice 60 de 131: revisa el rótulo d3.")
            g.rotulo("d1")
            g.espera(1.6)
            g.mueve(*g.junto("#sel-orden", 0.72, 0.5), 0.9)
            g.espera(0.8)
            g.clic(accion=lambda: pg.select_option("#sel-orden", "dif"))
            g.espera(3.2)
            g.rotulo(None)
            g.espera(0.3)
            g.rotulo("d2")
            g.mueve(*g.junto("#tabla-ranking tbody tr >> nth=0 >> .difbar svg", 0.62, 1.9), 1.0)
            g.espera(5.0)
            g.rotulo(None)
            g.espera(0.3)
            g.rotulo("d3")
            g.baja_a(pg.evaluate("scrollY") + 190, 1.2)
            g.espera(5.2)
            g.rotulo(None)
            g.espera(0.4)

            # ---------- E: método en una pantalla
            g.tramo("E")
            g.salta(g.top("#metodo") - 10)
            g.cursor(*g.junto("#metodo h2", 0.95, 0.5))
            exige(pg.inner_text("#m-universo"), "728.999 avisos recibidos", "165.915 no", donde="el método")
            exige(pg.inner_text("#metodo"), "«Resuelto» no siempre es «arreglado».", "Comparar barrios no es juzgar a nadie: es saber qué esperar y dónde mirar.", "CC BY 4.0", donde="el método")
            if pg.locator("#metodo .fuentes a").count() != 7:
                raise SystemExit("La lista de fuentes ya no enlaza 7 conjuntos de datos: revisa el rótulo e4.")
            g.rotulo("e1")
            g.mueve(*g.junto("#m-universo", 0.70, 1.0), 1.0)
            g.espera(5.6)
            g.rotulo(None)
            g.espera(0.3)
            g.rotulo("e2")
            g.mueve(*g.junto("#metodo .metodo > div:nth-child(2) li:first-child", 0.75, 1.0), 0.8)
            g.espera(5.2)
            g.rotulo(None)
            g.baja_a(pg.evaluate("scrollY") + 190, 1.0)
            g.rotulo("e3")
            g.mueve(*g.junto("#metodo .metodo > div:nth-child(2) li:last-child", 0.80, 1.0), 0.8)
            g.espera(5.4)
            g.rotulo(None)
            g.espera(0.3)
            g.rotulo("e4")
            g.mueve(*g.junto("#metodo .fuentes", 0.85, 0.45), 0.8)
            g.espera(5.2)
            g.rotulo(None)
            g.espera(0.5)
            nav.close()
    finally:
        servidor.terminate()
        try:
            servidor.wait(timeout=5)
        except subprocess.TimeoutExpired:
            servidor.kill()
    (tmp / "tramos.json").write_text(json.dumps(g.tramos, ensure_ascii=False), encoding="utf-8")
    for t in g.tramos:
        print(f"  tramo {t['nombre']}: {sum(d for _, d in t['fotos']):.1f} s, {len(t['fotos'])} capturas")


# ---------------------------------------------------------------- portada y cierre (dibujados)
def _barra(d, x, y, ancho, alto, frac, color):
    d.rounded_rectangle([x, y, x + ancho, y + alto], radius=10, fill=(41, 55, 86))
    if frac > 0:
        d.rounded_rectangle([x, y, x + max(20, int(ancho * frac)), y + alto], radius=10, fill=color)


def portada(tmp):
    """Gancho: dos cifras de resultados/ciudad_grupos.csv (las mismas de web/datos/ciudad.json). Devuelve [(ruta, dur)]."""
    grupos = {g["nombre"]: g for g in json.loads((WEB / "datos" / "ciudad.json").read_text(encoding="utf-8"))["grupos"]}
    alum, calz = grupos["Alumbrado público"]["p30"], grupos["Calzadas y aceras"]["p30"]
    carpeta = tmp / "portada"
    carpeta.mkdir(exist_ok=True)
    X, ANCHO = 200, 1130

    def suave(t, a, b):
        u = min(1.0, max(0.0, (t - a) / (b - a)))
        return u * u * (3 - 2 * u)

    def mezcla(c, alfa):
        return tuple(round(TINTA[i] + (c[i] - TINTA[i]) * alfa) for i in range(3))

    def cuadro(t):
        im = Image.new("RGB", (W, H), TINTA)
        d = ImageDraw.Draw(im)
        d.ellipse([X, 130, X + 18, 148], fill=ACENTO)
        d.text((X + 34, 117), "AVISOS DE LOS VECINOS DE MADRID · 2026 · CON RESOLUCIÓN REGISTRADA EN 30 DÍAS", font=sans(31), fill=(214, 220, 232))
        d.text((X, 212), "Alumbrado público", font=sans(50), fill=(255, 255, 255))
        _barra(d, X, 296, ANCHO, 60, alum / 100 * suave(t, 0.0, 0.9), AZUL_CLARO)
        d.text((X + ANCHO + 60, 250), es(alum) + " %", font=serif(124), fill=mezcla((255, 255, 255), suave(t, 0.55, 0.9)))
        d.text((X, 452), "Calzadas y aceras", font=sans(50), fill=(255, 255, 255))
        _barra(d, X, 536, ANCHO, 60, calz / 100 * suave(t, 1.1, 1.8), NARANJA_CLARO)
        d.text((X + ANCHO + 60, 490), es(calz) + " %", font=serif(124), fill=mezcla((255, 255, 255), suave(t, 1.5, 1.9)))
        d.text((X, 742), "¿Y en tu barrio?", font=serif(132), fill=mezcla((255, 255, 255), suave(t, 2.7, 3.3)))
        d.text((X, 960), "Fuente: Avisos ciudadanos, Portal de Datos Abiertos del Ayuntamiento de Madrid (datos.madrid.es).",
               font=sans(28), fill=(170, 179, 197))
        return im

    fotos, n_mov = [], int(4.0 * FPS)
    for k in range(n_mov + 1):
        f = carpeta / f"p{k:03d}.png"
        cuadro(k / FPS).save(f)
        fotos.append([str(f), 1 / FPS if k < n_mov else 3.4])
    return fotos


def cierre(tmp, url):
    im = Image.new("RGB", (W, H), TINTA)
    d = ImageDraw.Draw(im)
    X = 200
    d.ellipse([X, 190, X + 18, 208], fill=ACENTO)
    d.text((X + 34, 177), "PROYECTO INDEPENDIENTE · 2026", font=sans(31), fill=(214, 220, 232))
    d.text((X, 262), "¿Cuánto tarda mi barrio?", font=serif(136), fill=(255, 255, 255))
    d.text((X, 470), CIERRE, font=sans(46), fill=(255, 255, 255))
    y = 560
    if url:
        d.text((X, y), url, font=sans(50, negrita=True), fill=ACENTO)
        y += 96
    d.text((X, y), AUTOR, font=sans(40), fill=(214, 220, 232))
    d.text((X, 880), "Datos: Ayuntamiento de Madrid, Portal de Datos Abiertos (datos.madrid.es), licencia CC BY 4.0. Código: licencia MIT.",
           font=sans(28), fill=(170, 179, 197))
    d.text((X, 924), "Esta web no es un servicio oficial del Ayuntamiento.", font=sans(28), fill=(170, 179, 197))
    f = tmp / "cierre.png"
    im.save(f)
    return [[str(f), 8.0]]


# ---------------------------------------------------------------- montaje
_rot_cache, _img_cache = {}, {}


def _parte(texto, f, ancho_max):
    """Una línea si cabe; si no, dos lo más parejas posible."""
    if f.getlength(texto) <= ancho_max:
        return [texto]
    pal, mejor = texto.split(" "), None
    for i in range(1, len(pal)):
        a, b = " ".join(pal[:i]), " ".join(pal[i:])
        la, lb = f.getlength(a), f.getlength(b)
        if max(la, lb) <= ancho_max and (mejor is None or abs(la - lb) < mejor[0]):
            mejor = (abs(la - lb), [a, b])
    if not mejor:
        raise SystemExit("Rótulo demasiado largo: " + texto)
    return mejor[1]


def rotulo_img(clave, pos):
    """Caja oscura con filete amarillo y letra clara (se lee sobre el fondo claro y sobre la cabecera azul)."""
    if (clave, pos) in _rot_cache:
        return _rot_cache[(clave, pos)]
    f = sans(46)
    lineas = _parte(ROTULOS[clave], f, 1500)
    alto_l, padx, pady = 62, 40, 24
    bw = int(max(f.getlength(l) for l in lineas)) + 2 * padx + 10
    bh = alto_l * len(lineas) + 2 * pady
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=16, fill=(13, 22, 43, 242), outline=(255, 255, 255, 110), width=2)
    d.rounded_rectangle([0, 0, 9, bh - 1], radius=4, fill=ACENTO + (255,))
    for i, l in enumerate(lineas):
        d.text((padx + 10, pady + i * alto_l - 4), l, font=f, fill=(255, 255, 255, 255))
    xy = ((W - bw) // 2, H - 46 - bh if pos == "abajo" else 26)
    _rot_cache[(clave, pos)] = (np.asarray(im).astype(np.float32), xy)
    return _rot_cache[(clave, pos)]


def carga(ruta):
    if ruta in _img_cache:
        return _img_cache[ruta]
    im = Image.open(ruta).convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    if len(_img_cache) > 40:
        _img_cache.clear()
    _img_cache[ruta] = np.asarray(im)
    return _img_cache[ruta]


def pinta(rec):
    ruta, clave, pos, alfa = rec
    base = carga(ruta)
    if not clave or alfa <= 0:
        return base
    rgba, (px, py) = rotulo_img(clave, pos)
    h, w = rgba.shape[:2]
    out = base.copy()
    a = rgba[:, :, 3:4] / 255.0 * alfa
    out[py:py + h, px:px + w] = (out[py:py + h, px:px + w] * (1 - a) + rgba[:, :, :3] * a + 0.5).astype(np.uint8)
    return out


def a_fotogramas(fotos, rotulos):
    """[(ruta, dur)] + [(ini, fin, clave, pos)] -> lista de (ruta, clave, pos, alfa) a 25 fps."""
    rutas, t, n = [], 0.0, 0
    for ruta, dur in fotos:
        t += dur
        k = max(round(t * FPS) - n, 0)
        rutas += [ruta] * k
        n += k
    out = []
    for i, r in enumerate(rutas):
        s, clave, pos, alfa = i / FPS, None, None, 0.0
        for ini, fin, c, p in rotulos:
            if ini <= s < fin:
                clave, pos, alfa = c, p, round(min(1.0, (s - ini) / 0.3, (fin - s) / 0.3), 2)
                break
        out.append((r, clave, pos, alfa))
    return out


def monta(tmp, salida, url):
    tramos = json.loads((tmp / "tramos.json").read_text(encoding="utf-8"))
    fotos = tmp / "fotos"
    partes = [("portada", a_fotogramas(portada(tmp), []))]
    for t in tramos:
        partes.append((t["nombre"], a_fotogramas([(str(fotos / f), d) for f, d in t["fotos"]], t["rotulos"])))
    partes.append(("cierre", a_fotogramas(cierre(tmp, url), [])))
    salida.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=48000", "-map", "0:v", "-map", "1:a", "-shortest",
                             "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "3",
                             "-c:a", "aac", "-b:a", "32k", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    n, ult, ult_bytes, indice = 0, None, None, []
    for k, (nombre, rec) in enumerate(partes):
        indice.append((nombre, n / FPS))
        ini = XF if k > 0 else 0
        fin = len(rec) - XF if k < len(partes) - 1 else len(rec)
        for i in range(ini, fin):
            if rec[i] != ult:
                ult_bytes, ult = pinta(rec[i]).tobytes(), rec[i]
            proc.stdin.write(ult_bytes)
            n += 1
        if k < len(partes) - 1:            # fundido con el tramo siguiente
            sig = partes[k + 1][1]
            for j in range(XF):
                w = (j + 1) / (XF + 1)
                a, b = pinta(rec[len(rec) - XF + j]).astype(np.float32), pinta(sig[j]).astype(np.float32)
                proc.stdin.write((a * (1 - w) + b * w + 0.5).astype(np.uint8).tobytes())
                n += 1
            ult = None
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg ha fallado.")
    print("  tramos (inicio en s): " + ", ".join(f"{a} {b:.1f}" for a, b in indice) + f" · total {n / FPS:.1f} s")
    return indice


def comprueba(salida, poster):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,pix_fmt,r_frame_rate",
                        "-of", "json", str(salida)], capture_output=True, text=True, check=True)
    info = json.loads(r.stdout)
    v = [s for s in info["streams"] if s.get("width")][0]
    dur, mb = float(info["format"]["duration"]), int(info["format"]["size"]) / 1e6
    print(f"  {salida.name}: {dur:.1f} s, {mb:.1f} MB, {v['width']}x{v['height']}, {v['codec_name']}, {v['pix_fmt']}")
    fallos = []
    if (v["width"], v["height"]) != (W, H): fallos.append("no es 1920x1080")
    if v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p": fallos.append("no es H.264 yuv420p")
    if not 120 <= dur <= 180: fallos.append("no dura entre 2 y 3 minutos")
    if mb >= 100: fallos.append("pesa 100 MB o más")
    if not poster.exists(): fallos.append("falta el póster")
    if fallos:
        raise SystemExit("Comprobación del vídeo: " + "; ".join(fallos))


def main():
    ap = argparse.ArgumentParser(description="Vídeo de demostración sin voz de «¿Cuánto tarda mi barrio?»")
    ap.add_argument("--salida", default=str(RAIZ / "web" / "video" / "video_demo.mp4"))
    ap.add_argument("--tmp", default=None, help="carpeta de trabajo; si no se da, una temporal que se borra al acabar")
    ap.add_argument("--solo-montaje", action="store_true", help="no vuelve a grabar: usa las capturas de --tmp")
    ap.add_argument("--url", default=None, help="dirección pública de la web, para el cierre")
    a = ap.parse_args()
    for prog in ("ffmpeg", "ffprobe"):
        if not shutil.which(prog):
            raise SystemExit(f"Falta {prog} en el PATH.")
    salida = pathlib.Path(a.salida)
    poster = salida.with_name(salida.stem + "_poster.png")
    borra = a.tmp is None
    tmp = pathlib.Path(a.tmp) if a.tmp else pathlib.Path(tempfile.mkdtemp(prefix="ctmb_video_"))
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        if not a.solo_montaje:
            print("Grabando la web…")
            graba(tmp)
        print("Montando…")
        monta(tmp, salida, a.url)
        # póster: la portada completa (las dos cifras y la pregunta), no un fotograma en negro
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "5.5", "-i", str(salida), "-frames:v", "1", str(poster)], check=True)
        comprueba(salida, poster)
    finally:
        if borra:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
