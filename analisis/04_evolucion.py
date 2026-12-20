"""Evolución por años con una medida comparable.

Cada año se enlazan avisos recibidos y tramitados igual que en 2026. Para que todos los
años se midan igual, solo se usan los avisos recibidos del 1 de enero al 31 de octubre y
se cuenta la resolución por fechas (días naturales entre recepción y resolución), porque
en 2021 y 2022 la hora viene en formato de 12 horas sin indicar mañana o tarde. Todos los
ficheros anuales llegan como mínimo hasta finales de diciembre, así que los 30 días de
seguimiento están completos en todos los años.

Solo 2023-2026: en 2021 y 2022 los ficheros de recibidos y tramitados no se pueden
enlazar de forma fiable (en 2022 solo casa el 9 % de los tramitados).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from comun import CRUDOS, GRUPOS_N1, RAIZ, RESULTADOS, lee_csv

K = ["FECHA_DE_RECEPCION", "HORA_DE_RECEPCION", "CATEGORIA_NIVEL2_ID", "NOMBRE_DE_VIAL", "NUMERO",
     "COORDENADA_REAL_X", "COORDENADA_REAL_Y", "CANAL_DE_ENTRADA"]
ANIOS = [a for a in range(2023, 2027) if (CRUDOS / f"r{a}.csv").exists() and (CRUDOS / f"t{a}.csv").exists()]


def carga(anio: int) -> tuple[pd.DataFrame, dict]:
    r = lee_csv(CRUDOS / f"r{anio}.csv")
    t = lee_csv(CRUDOS / f"t{anio}.csv")
    for d in (r, t):
        for c in K + ["CATEGORIA_NIVEL1_ID", "DISTRITO_ID", "BARRIO_ID"]:
            d[c] = d[c].astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
    info = {"anio": anio, "recibidos": len(r), "tramitados": len(t),
            "claves_duplicadas_recibidos": int(r.duplicated(K).sum()),
            "claves_duplicadas_tramitados": int(t.duplicated(K).sum())}
    r = r.drop_duplicates(K)
    t = t.drop_duplicates(K)
    m = r.merge(t[K + ["FECHA_RESOLUCION"]], on=K, how="left")
    info["tramitados_enlazados"] = int(m.FECHA_RESOLUCION.notna().sum())
    info["pct_tramitados_enlazados"] = round(100 * info["tramitados_enlazados"] / len(t), 2)
    m["f_rec"] = pd.to_datetime(m.FECHA_DE_RECEPCION, format="%d/%m/%Y", errors="coerce")
    m["f_res"] = pd.to_datetime(m.FECHA_RESOLUCION, format="%d/%m/%Y", errors="coerce")
    m["dd"] = (m.f_res - m.f_rec).dt.days
    m["n1"] = pd.to_numeric(m.CATEGORIA_NIVEL1_ID, errors="coerce")
    m["n2"] = pd.to_numeric(m.CATEGORIA_NIVEL2_ID, errors="coerce")
    m["grupo"] = m.n1.map(GRUPOS_N1)
    m["dist"] = pd.to_numeric(m.DISTRITO_ID, errors="coerce")
    m = m[m.grupo.notna() & m.dist.between(1, 21) & m.f_rec.notna()].copy()
    m["dist"] = m.dist.astype(int)
    m["barrio"] = m.dist * 100 + pd.to_numeric(m.BARRIO_ID, errors="coerce").fillna(0).astype(int)
    info["ultima_resolucion"] = str(m.f_res.max().date())
    m = m[(m.f_rec >= f"{anio}-01-01") & (m.f_rec <= f"{anio}-10-31")]
    # Mismas subcategorías que en 2026: fuera las que no registran el cierre de forma fiable
    fuera = set(json.loads((RESULTADOS / "subcategorias_excluidas_ids.json").read_text(encoding="utf-8")))
    info["avisos_ene_oct_todos"] = int(len(m))
    m = m[~m.n2.isin(fuera)]
    m["anio"] = anio
    for p in (7, 30):
        m[f"r{p}"] = m.dd.notna() & (m.dd <= p)
    info["avisos_ene_oct"] = int(len(m))
    return m[["anio", "f_rec", "grupo", "n1", "n2", "dist", "barrio", "r7", "r30"]], info


def main() -> None:
    C = json.loads((RAIZ / "analisis" / "lotes_contratos.json").read_text(encoding="utf-8"))["contratos"]
    infos, tablas, grupos, lot, geo = [], [], [], [], []
    dist_anio = []
    for anio in ANIOS:
        m, info = carga(anio)
        infos.append(info)
        tablas.append({"anio": anio, "n": len(m), "p7": 100 * m.r7.mean(), "p30": 100 * m.r30.mean()})
        g = m.groupby("grupo").agg(n=("r7", "size"), p7=("r7", lambda x: 100 * x.mean()),
                                   p30=("r30", lambda x: 100 * x.mean())).reset_index()
        g.insert(0, "anio", anio)
        grupos.append(g)
        for nivel in ("dist", "barrio"):
            esp7 = m.n2.map(m.groupby("n2").r7.mean())
            esp30 = m.n2.map(m.groupby("n2").r30.mean())
            x = pd.DataFrame({"cod": m[nivel], "r7": m.r7.astype(float), "r30": m.r30.astype(float), "e7": esp7, "e30": esp30})
            x = x.groupby("cod").agg(n=("r7", "size"), p7=("r7", "mean"), p30=("r30", "mean"), e7=("e7", "mean"), e30=("e30", "mean"))
            x = pd.DataFrame({"anio": anio, "nivel": nivel, "cod": x.index, "n": x.n.to_numpy(), "p7": 100 * x.p7.to_numpy(),
                              "p30": 100 * x.p30.to_numpy(), "dif7": 100 * (x.p7 - x.e7).to_numpy(),
                              "dif30": 100 * (x.p30 - x.e30).to_numpy()})
            geo.append(x)
        # Diferencia ajustada por subcategoría, por distrito y servicio
        for cid in ("limpieza", "zonas_verdes", "pavimentos", "recogida", "mobiliario"):
            a = m[m.grupo.isin(C[cid]["grupos"])]
            if len(a) < 1000:
                continue
            esp = a.n2.map(a.groupby("n2").r30.mean())
            d = pd.DataFrame({"dist": a.dist, "o": a.r30.astype(float), "e": esp}).groupby("dist").agg(
                n=("o", "size"), o=("o", "mean"), e=("e", "mean"))
            d["dif30"] = 100 * (d.o - d.e)
            p = {x: l for l, v in C[cid]["lotes"].items() for x in v["distritos"]}
            d["lote"] = d.index.map(p)
            d = d.dropna(subset=["lote"])
            x, w, lab = d.dif30.to_numpy(), d.n.to_numpy(), d.lote.to_numpy()
            mu = np.average(x, weights=w)
            tot = np.sum(w * (x - mu) ** 2)
            entre = sum(w[lab == k].sum() * (np.average(x[lab == k], weights=w[lab == k]) - mu) ** 2 for k in np.unique(lab))
            lot.append({"anio": anio, "servicio": cid, "avisos": int(len(a)), "eta2_reparto_2026": round(float(entre / tot), 3),
                        "rango_distritos_pp": round(float(x.max() - x.min()), 1)})
            dd = d.reset_index()[["dist", "lote", "n", "dif30"]]
            dd.insert(0, "servicio", cid)
            dd.insert(0, "anio", anio)
            dist_anio.append(dd)
        print(info)
    pd.DataFrame(infos).to_csv(RESULTADOS / "evolucion_enlace.csv", index=False)
    pd.DataFrame(tablas).to_csv(RESULTADOS / "evolucion_ciudad.csv", index=False, float_format="%.2f")
    pd.concat(grupos).to_csv(RESULTADOS / "evolucion_grupos.csv", index=False, float_format="%.2f")
    pd.DataFrame(lot).to_csv(RESULTADOS / "evolucion_lotes.csv", index=False)
    pd.concat(geo).to_csv(RESULTADOS / "evolucion_barrios_distritos.csv", index=False, float_format="%.2f")
    pd.concat(dist_anio).to_csv(RESULTADOS / "evolucion_distritos_servicio.csv", index=False, float_format="%.2f")
    da = pd.concat(dist_anio)
    est = []
    for cid, x in da.groupby("servicio"):
        pv = x.pivot(index="dist", columns="anio", values="dif30")
        for a in pv.columns[:-1]:
            est.append({"servicio": cid, "anio": int(a), "correlacion_con_2026": round(float(pv[a].corr(pv[pv.columns[-1]])), 3)})
    pd.DataFrame(est).to_csv(RESULTADOS / "evolucion_estabilidad_distritos.csv", index=False)
    print(pd.DataFrame(est).pivot(index="anio", columns="servicio", values="correlacion_con_2026").to_string())
    print(pd.DataFrame(tablas).round(1).to_string())
    print(pd.DataFrame(lot).pivot(index="anio", columns="servicio", values="eta2_reparto_2026").to_string())
    print(pd.concat(grupos).pivot(index="grupo", columns="anio", values="p30").round(1).to_string())


if __name__ == "__main__":
    main()
