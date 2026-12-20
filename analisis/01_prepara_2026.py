"""Construye la tabla maestra de 2026: un registro por aviso RECIBIDO.

Une el fichero de avisos recibidos con el de avisos tramitados para saber
cuáles tienen resolución registrada y cuándo. Los avisos no traen
identificador: se enlazan por fecha y hora de recepción, categoría, vía,
número, coordenadas y canal (la comprobación de unicidad se guarda en
resultados/enlace_2026.json).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from pyproj import Transformer

from comun import ANIO, CRUDOS, GRUPOS_N1, RESULTADOS, TRABAJO, lee_csv

K = [
    "FECHA_DE_RECEPCION", "HORA_DE_RECEPCION", "CATEGORIA_NIVEL2_ID", "NOMBRE_DE_VIAL",
    "NUMERO", "COORDENADA_REAL_X", "COORDENADA_REAL_Y", "CANAL_DE_ENTRADA",
]


def main() -> None:
    r = lee_csv(CRUDOS / f"r{ANIO}.csv")
    t = lee_csv(CRUDOS / f"t{ANIO}.csv")
    n_r, n_t = len(r), len(t)
    dup_r, dup_t = int(r.duplicated(K).sum()), int(t.duplicated(K).sum())
    r = r.drop_duplicates(K)
    t = t.drop_duplicates(K)
    m = r.merge(t[K + ["FECHA_RESOLUCION", "HORA_RESOLUCION"]], on=K, how="left", validate="1:1")
    sin_pareja = int((~t.set_index(K).index.isin(r.set_index(K).index)).sum())

    m["recibido"] = pd.to_datetime(m.FECHA_DE_RECEPCION + " " + m.HORA_DE_RECEPCION, format="%d/%m/%Y %H:%M:%S")
    m["resuelto"] = pd.to_datetime(m.FECHA_RESOLUCION + " " + m.HORA_RESOLUCION, format="%d/%m/%Y %H:%M:%S")
    corte = max(m["resuelto"].max(), m["recibido"].max())  # último instante del fichero: fecha de corte
    m["evento"] = m["resuelto"].notna()
    fin = m["resuelto"].fillna(corte)
    m["dias"] = (fin - m["recibido"]).dt.total_seconds() / 86400.0
    m["seguimiento"] = (corte - m["recibido"]).dt.total_seconds() / 86400.0

    m["n1"] = m.CATEGORIA_NIVEL1_ID.astype(int)
    m["n2"] = m.CATEGORIA_NIVEL2_ID.astype(int)
    m["grupo"] = m.n1.map(GRUPOS_N1)
    excl_pruebas = int(m.grupo.isna().sum())
    m = m[m.grupo.notna()].copy()

    # Nombre vigente de cada subcategoría: el último usado en el año.
    ult = (
        m[m.CATEGORIA_NIVEL2.notna()].sort_values("recibido").groupby("n2").CATEGORIA_NIVEL2.last()
    )
    m["sub"] = m.n2.map(ult).fillna(m.CATEGORIA_NIVEL1)
    # Las peticiones de elementos nuevos comparten identificador con averías
    # en algún caso: la subcategoría se distingue también por grupo.
    m["sub"] = np.where(m.grupo.eq("Peticiones de nuevos elementos"), "Petición: " + m["sub"], m["sub"])

    sin_barrio = m.DISTRITO_ID.isna() | m.BARRIO_ID.isna()
    excl_sin_barrio = int(sin_barrio.sum())
    m = m[~sin_barrio].copy()
    m["dist"] = m.DISTRITO_ID.astype(float).astype(int)
    m["barrio"] = m.dist * 100 + m.BARRIO_ID.astype(float).astype(int)
    m["mes"] = m.recibido.dt.month

    # Subcategorías cuyo cierre no se registra de forma fiable: quedan fuera de las comparaciones.
    #  A) menos del 25 % de sus avisos tiene resolución registrada en toda la ciudad, o
    #  B) en tres o más distritos con 50 avisos o más, menos del 1 % tiene resolución
    #     (el cierre no se anota allí), aunque en el resto sí.
    por_sub = m.groupby("sub").evento.agg(n="size", pct="mean")
    celdas = m.groupby(["sub", "dist"]).evento.agg(n="size", pct="mean").reset_index()
    vacias = celdas[(celdas.n >= 50) & (celdas.pct < 0.01)].groupby("sub").dist.agg(lambda x: sorted(x))
    por_sub["distritos_sin_cierre"] = vacias.reindex(por_sub.index)
    por_sub["motivo"] = ""
    por_sub.loc[por_sub.pct < 0.25, "motivo"] = "A: menos del 25 % con resolución registrada"
    regla_b = por_sub.distritos_sin_cierre.map(lambda x: isinstance(x, list) and len(x) >= 3) & (por_sub.pct >= 0.25)
    por_sub.loc[regla_b, "motivo"] = "B: sin cierre registrado en tres o más distritos"
    excl = por_sub[por_sub.motivo != ""].copy()
    excl["pct"] = (100 * excl.pct).round(1)
    excl["distritos_sin_cierre"] = excl.distritos_sin_cierre.map(lambda x: " ".join(map(str, x)) if isinstance(x, list) else "")
    excl.sort_values("n", ascending=False).reset_index().to_csv(RESULTADOS / "subcategorias_excluidas.csv", index=False)
    m["comparable"] = ~m["sub"].isin(excl.index)
    (RESULTADOS / "subcategorias_excluidas_ids.json").write_text(
        json.dumps(sorted(int(x) for x in m.loc[~m.comparable, "n2"].unique())), encoding="utf-8")
    canal = m.CANAL_DE_ENTRADA.fillna("")
    m["canal"] = np.select(
        [canal.eq("010"), canal.str.contains("Móvil"), canal.str.contains("Web")],
        ["Teléfono 010", "App móvil", "Web"], "Otros",
    )

    x = pd.to_numeric(m.COORDENADA_REAL_X, errors="coerce")
    y = pd.to_numeric(m.COORDENADA_REAL_Y, errors="coerce")
    ok = x.between(420000, 470000) & y.between(4460000, 4500000)
    tr = Transformer.from_crs(25830, 4326, always_xy=True)
    lon, lat = tr.transform(x.where(ok).to_numpy(), y.where(ok).to_numpy())
    m["lon"], m["lat"] = lon, lat

    via = (m.TIPO_VIAL.fillna("").str.strip() + " " + m.NOMBRE_DE_VIAL.fillna("").str.strip()).str.strip()
    m["via"] = via

    cols = ["recibido", "resuelto", "evento", "dias", "seguimiento", "n1", "n2", "grupo", "sub",
            "dist", "barrio", "mes", "canal", "comparable", "lon", "lat", "via", "TIPO_INCIDENCIA", "CODIGO_POSTAL"]
    m[cols].to_parquet(TRABAJO / "avisos_2026.parquet", index=False)

    info = {
        "fichero_recibidos": "Avisos ciudadanos recibidos (SIC). 2026",
        "fichero_tramitados": "Avisos ciudadanos tramitados (SIC). 2026",
        "filas_recibidos": n_r,
        "filas_tramitados": n_t,
        "claves_duplicadas_recibidos": dup_r,
        "claves_duplicadas_tramitados": dup_t,
        "tramitados_sin_pareja_en_recibidos": sin_pareja,
        "excluidos_pruebas_y_desactivadas": excl_pruebas,
        "excluidos_sin_distrito_o_barrio": excl_sin_barrio,
        "avisos_en_analisis": int(len(m)),
        "con_resolucion": int(m.evento.sum()),
        "sin_resolucion_registrada": int((~m.evento).sum()),
        "pct_con_resolucion": round(100 * float(m.evento.mean()), 2),
        "avisos_comparables": int(m.comparable.sum()),
        "avisos_fuera_de_comparacion": int((~m.comparable).sum()),
        "subcategorias_fuera_de_comparacion": int(m.loc[~m.comparable, "sub"].nunique()),
        "subcategorias_comparables": int(m.loc[m.comparable, "sub"].nunique()),
        "pct_con_resolucion_comparables": round(100 * float(m.loc[m.comparable, "evento"].mean()), 2),
        "primera_recepcion": str(m.recibido.min()),
        "ultima_recepcion": str(m.recibido.max()),
        "corte": str(corte),
        "sin_coordenadas_validas": int((~ok.loc[m.index]).sum()),
    }
    (RESULTADOS / "enlace_2026.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
