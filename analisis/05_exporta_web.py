"""Genera los JSON agregados que lee la web (web/datos/). Sin datos personales:
solo recuentos y porcentajes por barrio, distrito, calle y categoría."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from comun import CRUDOS, RAIZ, RESULTADOS, TRABAJO, WEB_DATOS, clave

MIN_GRUPO = 30    # avisos mínimos para dar cifras de una categoría en un barrio
MIN_CALLE = 50    # avisos mínimos para dar cifras de una calle
ORDEN_GRUPOS = [
    "Limpieza", "Retirada de muebles y enseres", "Cubos y contenedores", "Calzadas y aceras",
    "Zonas verdes y arbolado", "Alumbrado público", "Mobiliario y elementos urbanos",
    "Áreas infantiles y de mayores", "Señales y semáforos", "Vehículos abandonados", "Papeleras",
    "Fuentes", "Aparcamiento regulado (SER)", "Ratas y cucarachas", "Peticiones de nuevos elementos",
]


def r1(x, d=1):
    return None if x is None or pd.isna(x) else round(float(x), d)


def main() -> None:
    m = pd.read_parquet(TRABAJO / "avisos_2026.parquet")
    m = m[m.comparable].copy()
    for p in (7, 30):
        m[f"r{p}"] = m.evento & (m.dias <= p)
    R = json.loads((RESULTADOS / "resumen.json").read_text(encoding="utf-8"))
    enlace = json.loads((RESULTADOS / "enlace_2026.json").read_text(encoding="utf-8"))
    refmeta = json.loads((RESULTADOS / "referencia.json").read_text(encoding="utf-8"))
    cg = pd.read_csv(RESULTADOS / "ciudad_grupos.csv").set_index("grupo")
    cs = pd.read_csv(RESULTADOS / "ciudad_subcategorias.csv")
    cm = pd.read_csv(RESULTADOS / "ciudad_meses.csv")
    ev = pd.read_csv(RESULTADOS / "evolucion_ciudad.csv")
    evg = pd.read_csv(RESULTADOS / "evolucion_barrios_distritos.csv")
    barrios = pd.read_csv(RESULTADOS / "barrios.csv")
    distritos = pd.read_csv(RESULTADOS / "distritos.csv")
    bm = pd.read_csv(RESULTADOS / "barrio_mes.csv")
    dm = pd.read_csv(RESULTADOS / "distrito_mes.csv")

    # Barrio/distrito × grupo con esperado por mezcla de subcategorías dentro del grupo
    def geo_grupo(col: str) -> pd.DataFrame:
        partes = []
        for p in (7, 30):
            a = m[m.seguimiento >= p]
            esp = a["sub"].map(a.groupby("sub")[f"r{p}"].mean())
            t = pd.DataFrame({col: a[col], "grupo": a.grupo, "o": a[f"r{p}"].astype(float), "e": esp})
            g = t.groupby([col, "grupo"]).agg(**{f"n{p}": ("o", "size"), f"p{p}": ("o", "mean"), f"esp{p}": ("e", "mean")})
            g[[f"p{p}", f"esp{p}"]] *= 100
            partes.append(g)
        g = partes[0].join(partes[1], how="outer")
        base = pd.read_csv(RESULTADOS / ("barrio_grupo.csv" if col == "barrio" else "distrito_grupo.csv")).set_index([col, "grupo"])
        g = g.join(base[["n", "mediana", "pct_resuelto"]])
        return g.reset_index()

    bgg = geo_grupo("barrio")
    dgg = geo_grupo("dist")
    bgg.to_csv(RESULTADOS / "barrio_grupo_ajustado.csv", index=False, float_format="%.3f")
    dgg.to_csv(RESULTADOS / "distrito_grupo_ajustado.csv", index=False, float_format="%.3f")

    orden = [g for g in ORDEN_GRUPOS if g in cg.index]
    grupos = []
    for i, g in enumerate(orden):
        x = cg.loc[g]
        subs = cs[(cs.grupo == g) & (cs.n >= 1000)].sort_values("n", ascending=False)
        grupos.append({
            "id": i, "nombre": g, "n": int(x.n), "p7": r1(x.p7), "p30": r1(x.p30), "p90": r1(x.p90),
            "mediana": r1(x.mediana), "pct": r1(x.pct_resuelto),
            "poco_registro": bool(x.p90 < 50),
            "subs": [{"nombre": s["sub"].replace("Petición: ", ""), "n": int(s.n), "p7": r1(s.p7), "p30": r1(s.p30),
                      "mediana": r1(s.mediana)} for _, s in subs.iterrows()],
        })
    gid = {g: i for i, g in enumerate(orden)}
    est = json.loads((RESULTADOS / "estabilidad_semestres.json").read_text(encoding="utf-8"))
    umbral = est["desv_tipica_de_la_diferencia_pp"]
    claros = {}
    for p in (7, 30):
        c = ((barrios[f"dif{p}_inf"] > 0) | (barrios[f"dif{p}_sup"] < 0)) & (barrios[f"dif{p}"].abs() >= umbral)
        claros[f"plazo{p}"] = {"barrios": int(len(barrios)), "con_diferencia_clara": int(c.sum()),
                               "por_encima": int((c & (barrios[f"dif{p}"] > 0)).sum()),
                               "por_debajo": int((c & (barrios[f"dif{p}"] < 0)).sum())}
    claros["umbral_pp"] = umbral
    (RESULTADOS / "barrios_diferencia_clara.json").write_text(json.dumps(claros, indent=2), encoding="utf-8")

    anios = sorted(ev.anio.unique().tolist())

    def ficha(row, cod, col, tabla_g, tabla_m, nivel):
        f = {
            "c": int(cod), "n": int(row.n), "p7": r1(row.p7), "e7": r1(row.esp7), "d7": r1(row.dif7),
            "d7i": r1(row.dif7_inf), "d7s": r1(row.dif7_sup), "p30": r1(row.p30), "e30": r1(row.esp30),
            "d30": r1(row.dif30), "d30i": r1(row.dif30_inf), "d30s": r1(row.dif30_sup),
            "med": r1(row.mediana), "pct": r1(row.pct_resuelto), "pob": int(row.poblacion), "x1000": r1(row.avisos_por_1000, 0),
        }
        tg = tabla_g[tabla_g[col] == cod]
        f["g"] = {}
        for _, x in tg.iterrows():
            if x.grupo in gid and x.n >= MIN_GRUPO and pd.notna(x.n30) and x.n30 >= MIN_GRUPO:
                f["g"][str(gid[x.grupo])] = [int(x.n), r1(x.p7), r1(x.esp7), r1(x.p30), r1(x.esp30), r1(x.mediana)]
        tm = tabla_m[tabla_m[col] == cod].set_index("mes")
        f["m"] = [r1(tm.p7.get(k)) if k in tm.index and tm.n[k] >= 30 else None for k in range(1, 13)]
        te = evg[(evg.nivel == nivel) & (evg["cod"] == cod)].set_index("anio")
        f["a"] = [[r1(te.p30.get(a)) for a in anios], [r1(te.dif30.get(a)) for a in anios]]
        return f

    fb = []
    for _, row in barrios.sort_values("barrio").iterrows():
        f = ficha(row, row.barrio, "barrio", bgg, bm, "barrio")
        f.update({"nombre": row.nombre, "d": int(row.dist), "renta": r1(row.renta, 0)})
        fb.append(f)
    fd = []
    for _, row in distritos.sort_values("dist").iterrows():
        f = ficha(row, row.dist, "dist", dgg, dm, "dist")
        f.update({"nombre": row.distrito.replace(" - ", "-")})
        fd.append(f)

    # Lotes
    lotes_def = json.loads((RAIZ / "analisis" / "lotes_contratos.json").read_text(encoding="utf-8"))["contratos"]
    lt = pd.read_csv(RESULTADOS / "lotes.csv", dtype={"lote": str})
    fr = pd.read_csv(RESULTADOS / "lotes_fronteras.csv")
    frd = pd.read_csv(RESULTADOS / "lotes_fronteras_distritos.csv").set_index("servicio")
    evl = pd.read_csv(RESULTADOS / "evolucion_distritos_servicio.csv", dtype={"lote": str})
    lotes = []
    for cid, c in lotes_def.items():
        x = lt[(lt.contrato == cid) & (lt.plazo == 30)]
        dd = pd.read_csv(RESULTADOS / f"lotes_distritos_{cid}_30.csv", dtype={"lote": str})
        f = fr[fr.servicio == cid].set_index("pares")
        item = {
            "id": cid, "nombre": c["nombre"], "vigencia": c["vigencia"], "fuente": c["fuente"], "grupos": c["grupos"],
            "hasta": c.get("hasta"),
            "eta2": R["lotes"][cid]["plazo30"]["eta2"], "p": R["lotes"][cid]["plazo30"]["p_permutacion"],
            "avisos": R["lotes"][cid]["avisos"],
            "lotes": [{"lote": r.lote, "distritos": c["lotes"][r.lote]["distritos"], "n": int(r.n),
                       "pct": r1(r.pct), "esp": r1(r.esperado), "dif": r1(r.dif)} for _, r in x.iterrows()],
            "distritos": {str(int(r.dist)): [r.lote, r1(r.dif), int(r.n)] for _, r in dd.iterrows()},
        }
        if "distinto lote" in f.index:
            item["fronteras"] = {"mismo_lote": float(f.dif_media_pp["distinto distrito, mismo lote"]),
                                 "distinto_lote": float(f.dif_media_pp["distinto lote"]),
                                 "mismo_distrito": float(f.dif_media_pp["mismo distrito"]),
                                 "pares_mismo": int(f.n_pares["distinto distrito, mismo lote"]),
                                 "pares_distinto": int(f.n_pares["distinto lote"])}
        if cid in frd.index:
            z = frd.loc[cid]
            item["fd"] = {"mismo": float(z.dif_mismo_lote_pp), "distinto": float(z.dif_distinto_lote_pp),
                          "p": float(z.p_permutacion), "pares_mismo": int(z.pares_distritos_mismo_lote),
                          "pares_distinto": int(z.pares_distritos_distinto_lote)}
        e = evl[evl.servicio == cid]
        if len(e):
            item["anios"] = {str(int(d)): [r1(v, 0) for v in g.sort_values("anio").dif30] for d, g in e.groupby("dist")}
        lotes.append(item)

    rq = pd.read_csv(RESULTADOS / "renta_cuartiles.csv")
    tod = pd.read_csv(RESULTADOS / "ciudad_todos_los_avisos.csv", index_col=0).valor
    exc = pd.read_csv(RESULTADOS / "subcategorias_excluidas.csv")
    ciudad = {
        "meta": {
            "anio": 2026, "primera_recepcion": enlace["primera_recepcion"][:10], "corte": enlace["corte"][:10],
            "avisos": enlace["avisos_en_analisis"], "con_resolucion": enlace["con_resolucion"],
            "sin_resolucion": enlace["sin_resolucion_registrada"], "pct_resuelto": enlace["pct_con_resolucion"],
            "fecha_poblacion": refmeta["fecha_poblacion"], "anio_renta": refmeta["anio_renta"],
            "n_subs": int(m["sub"].nunique()), "comparables": enlace["avisos_comparables"],
            "fuera": enlace["avisos_fuera_de_comparacion"], "n_subs_fuera": enlace["subcategorias_fuera_de_comparacion"],
            "umbral": umbral,
            "fecha_descarga": __import__("datetime").date.fromtimestamp((CRUDOS / "r2026.csv").stat().st_mtime).isoformat(), "min_grupo": MIN_GRUPO, "min_calle": MIN_CALLE, "anios": anios,
        },
        "ciudad": {"n": int(R["ciudad"]["n"]), "p7": r1(R["ciudad"]["p7"]), "p30": r1(R["ciudad"]["p30"]),
                   "p90": r1(R["ciudad"]["p90"]), "mediana": r1(R["ciudad"]["mediana"]),
                   "m": [r1(v) for v in cm.sort_values("mes").p7],
                   "a": [[r1(v) for v in ev.sort_values("anio").p30], [0 for _ in anios]]},
        "todos": {"p7": r1(tod.p7), "p30": r1(tod.p30), "p90": r1(tod.p90), "mediana": r1(tod.mediana)},
        "excluidas": [{"nombre": r["sub"].replace("Petición: ", "Petición de "), "n": int(r.n), "pct": r1(r.pct)}
                      for _, r in exc[exc.n >= 1000].iterrows()],
        "grupos": grupos,
        "lotes": lotes,
        "renta": {"cuartiles": [{"q": r.cuartil, "renta": r1(r.renta_media, 0), "p7": r1(r.p7), "dif7": r1(r.dif7),
                                 "p30": r1(r.p30), "dif30": r1(r.dif30), "x1000": r1(r.avisos_por_1000, 0)} for _, r in rq.iterrows()],
                  "rho7": R["renta"]["spearman_ajustado_7"], "rho30": R["renta"]["spearman_ajustado_30"],
                  "rho_avisos": R["renta"]["spearman_avisos_por_1000"]},
        "barrios_resumen": R["barrios"],
    }

    # Calles: a qué barrios pertenece cada vía según los propios avisos
    v = m[m.via.str.len() > 2].copy()
    v["k"] = v.via.map(clave)
    nom = v.groupby("k").via.agg(lambda s: s.value_counts().index[0])
    # Nombre oficial (clase de vía, partícula y tildes) del Callejero oficial, cuando el nombre no es ambiguo
    of = pd.read_csv(CRUDOS / "viales.csv", sep=";", encoding="latin-1", dtype=str).fillna("")
    of["k"] = (of.VIA_CLASE + " " + of.VIA_NOMBRE).map(clave)
    unico = of.groupby("k").filter(lambda t: len(t) == 1).set_index("k")
    MINUS = {"de", "del", "la", "las", "los", "el", "y", "a", "al", "en"}
    ROMANOS = {"ii", "iii", "iv", "vi", "vii", "viii", "ix", "xi", "xii", "xiii", "xiv", "xv", "xxiii"}

    def tit(t):
        ps = t.lower().split()
        def una(i, w):
            if i > 0 and w in MINUS:
                return w
            if w in ROMANOS:
                return w.upper()
            return "'".join(x[:1].upper() + x[1:] for x in w.split("'"))
        return " ".join(una(i, w) for i, w in enumerate(ps))

    def oficial(k):
        if k in unico.index:
            u = unico.loc[k]
            return " ".join(x for x in (u.VIA_CLASE.capitalize(), u.VIA_PAR.lower(), tit(u.VIA_NOMBRE_ACENTOS)) if x)
        return tit(nom[k])
    cb = v.groupby(["k", "barrio"]).size().rename("n").reset_index()
    tot = v.groupby("k").agg(n=("r7", "size"))
    a7 = v[v.seguimiento >= 7].groupby("k").r7.agg(["size", "mean"])
    a30 = v[v.seguimiento >= 30].groupby("k").r30.agg(["size", "mean"])
    calles = []
    for k, g in cb.groupby("k"):
        n = int(tot.n[k])
        if n < 3:
            continue
        bs = g.sort_values("n", ascending=False)
        bs = bs[bs.n >= max(2, 0.05 * n)].head(5)
        item = [oficial(k), [[int(b), int(c)] for b, c in zip(bs.barrio, bs.n)], n]
        if n >= MIN_CALLE and k in a30.index and a30["size"][k] >= MIN_CALLE:
            item += [r1(100 * a7["mean"][k], 0), r1(100 * a30["mean"][k], 0)]
        calles.append(item)
    calles.sort(key=lambda x: -x[2])

    def escribe(nombre, obj):
        p = WEB_DATOS / nombre
        p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(nombre, p.stat().st_size)

    escribe("ciudad.json", ciudad)
    escribe("barrios.json", {"barrios": fb, "distritos": fd})
    escribe("calles.json", calles)
    (RESULTADOS / "calles_resumen.json").write_text(json.dumps(
        {"vias_en_buscador": len(calles), "vias_con_cifras": sum(1 for c in calles if len(c) > 3),
         "vias_con_nombre_oficial_completo": int(sum(1 for k in set(cb.k) if k in unico.index)),
         "vias_en_callejero_oficial": int(len(of))}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
