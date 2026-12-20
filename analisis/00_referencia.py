"""Tabla de referencia de los 131 barrios (nombre oficial, población, renta) y
geometría simplificada para el mapa de la web.

Fuentes (datos.madrid.es, CC BY 4.0):
  - Barrios municipales de Madrid (300496-0-barrios-madrid) y Límites administrativos
    actuales (900012-0-limites-administrativos-mapas): nombres y contornos.
  - Población por distrito y barrio a 1 de enero (300557-0-poblacion-distrito-barrio).
  - Panel de indicadores de distritos y barrios (300087-0-indicadores-distritos):
    «Renta media disponible por persona», edición 2026 del panel (dato de 2023).
"""
from __future__ import annotations

import json
import math

import pandas as pd
from shapely.geometry import LineString

from comun import CRUDOS, RESULTADOS, TRABAJO, WEB_DATOS

ANCHO = 1000  # unidades del lienzo SVG
TOLERANCIA = 0.9  # simplificación de arcos, en unidades del lienzo (unos 30 m)


def main() -> None:
    topo = json.loads((CRUDOS / "barrios_topo.json").read_text(encoding="utf-8"))
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcos = []
    for a in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in a:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcos.append(pts)
    lon = [p[0] for a in arcos for p in a]
    lat = [p[1] for a in arcos for p in a]
    lon0, lon1, lat0, lat1 = min(lon), max(lon), min(lat), max(lat)
    k = math.cos(math.radians((lat0 + lat1) / 2))
    esc = ANCHO / ((lon1 - lon0) * k)
    alto = round((lat1 - lat0) * esc)

    def proy(p):
        return ((p[0] - lon0) * k * esc, (lat1 - p[1]) * esc)

    simples = []
    for a in arcos:
        pr = [proy(p) for p in a]
        if len(pr) > 2:
            s = list(LineString(pr).simplify(TOLERANCIA, preserve_topology=False).coords)
            if len(s) < 2 or (pr[0] == pr[-1] and len(s) < 4):
                s = pr
        else:
            s = pr
        simples.append([(round(x), round(y)) for x, y in s])

    def anillo(idx):
        pts = []
        for i in idx:
            a = simples[i] if i >= 0 else simples[~i][::-1]
            pts.extend(a if not pts else a[1:])
        return pts

    def camino(pts):
        out, prev = [], None
        for p in pts:
            if p != prev:
                out.append(p)
            prev = p
        d = f"M{out[0][0]} {out[0][1]}"
        px, py = out[0]
        for x, y in out[1:]:
            d += f"l{x - px} {y - py}"
            px, py = x, y
        return d + "z"

    # Bordes compartidos: cada arco con los barrios que separa (0 = límite del municipio)
    de_arco: dict[int, list[int]] = {}
    for g in topo["objects"]["Barrios"]["geometries"]:
        pr = g["properties"]
        cod = int(pr["CODDIS"]) * 100 + int(pr["COD_BAR"]) % 10
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        for poly in polys:
            for r in poly:
                for i in r:
                    de_arco.setdefault(i if i >= 0 else ~i, []).append(cod)

    def linea(pts):
        d = f"M{pts[0][0]} {pts[0][1]}"
        px, py = pts[0]
        for x, y in pts[1:]:
            if (x, y) != (px, py):
                d += f"l{x - px} {y - py}"
                px, py = x, y
        return d

    bordes = []
    for i, cods in sorted(de_arco.items()):
        cods = sorted(set(cods))
        if len(cods) == 2 and cods[0] // 100 != cods[1] // 100:  # solo fronteras entre distritos
            bordes.append([cods[0] // 100, cods[1] // 100, linea(simples[i])])

    geo = {}
    centro = {}
    for g in topo["objects"]["Barrios"]["geometries"]:
        pr = g["properties"]
        cod = int(pr["CODDIS"]) * 100 + int(pr["COD_BAR"]) % 10
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        d = ""
        xs, ys = [], []
        for poly in polys:
            for r in poly:
                pts = anillo(r)
                d += camino(pts)
            ext = anillo(poly[0])
            xs += [p[0] for p in ext]
            ys += [p[1] for p in ext]
        geo[cod] = d
        centro[cod] = [round((min(xs) + max(xs)) / 2), round((min(ys) + max(ys)) / 2)]

    b = pd.read_csv(CRUDOS / "barrios.csv", sep=";", encoding="utf-8-sig", dtype=str)
    ref = pd.DataFrame({
        "barrio": b.CODDIS.astype(int) * 100 + b.COD_BAR.astype(int) % 10,
        "nombre": b.NOMBRE.str.strip(),
        "dist": b.CODDIS.astype(int),
        "distrito": b.NOMDIS.str.strip(),
    })
    po = pd.read_csv(CRUDOS / "poblacion.csv", sep=";", encoding="utf-8-sig", dtype=str)
    fecha_pob = po.fecha.iloc[0]
    po = po[po.fecha == fecha_pob]
    po["barrio"] = po.cod_distrito.astype(int) * 100 + po.cod_barrio.astype(int) % 10
    po["poblacion"] = po.num_personas.str.replace(".", "", regex=False).astype(int)
    ref = ref.merge(po[["barrio", "poblacion"]], on="barrio", how="left", validate="1:1")

    pa = pd.read_csv(CRUDOS / "panel_acumulado.csv", sep=";", encoding="utf-8-sig", dtype=str)
    r = pa[(pa["Periodo panel"] == "2026") & pa.cod_barrio.notna()
           & (pa.indicador_completo == "Renta media disponible por persona")].copy()
    anio_renta = r["año"].iloc[0]
    r["barrio"] = r.cod_distrito.astype(int) * 100 + r.cod_barrio.astype(int) % 10
    r["renta"] = pd.to_numeric(r.valor_indicador.str.replace(",", ".", regex=False), errors="coerce")
    ref = ref.merge(r[["barrio", "renta"]], on="barrio", how="left", validate="1:1")
    ref = ref.sort_values("barrio")
    assert len(ref) == 131 and ref.poblacion.notna().all(), "faltan barrios o población"
    ref.to_csv(TRABAJO / "barrios_ref.csv", index=False)
    ref.to_csv(RESULTADOS / "barrios_referencia.csv", index=False)

    WEB_DATOS.mkdir(parents=True, exist_ok=True)
    mapa = {"ancho": ANCHO, "alto": alto, "barrios": {str(c): geo[c] for c in sorted(geo)},
            "centros": {str(c): centro[c] for c in sorted(centro)}, "bordes": bordes}
    (WEB_DATOS / "mapa.json").write_text(json.dumps(mapa, separators=(",", ":")), encoding="utf-8")
    meta = {"fecha_poblacion": fecha_pob, "anio_renta": anio_renta, "barrios": len(ref),
            "poblacion_total": int(ref.poblacion.sum()), "barrios_sin_renta": int(ref.renta.isna().sum()),
            "puntos_mapa": sum(len(a) for a in simples)}
    (RESULTADOS / "referencia.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(meta, (WEB_DATOS / "mapa.json").stat().st_size)


if __name__ == "__main__":
    main()
