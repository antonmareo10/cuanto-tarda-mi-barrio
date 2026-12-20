"""Inventario de contenedores en la vía pública (datos.madrid.es, 300276-0-contenedor-papel-carton-todos).

Dos usos:
  1. Denominador: avisos sobre contenedores por cada 100 contenedores, por barrio.
  2. Comprobación: la columna «Lote» del inventario da el reparto de distritos del contrato
     de recogida; se compara con analisis/lotes_contratos.json.

Salidas: resultados/contenedores_barrio.csv, resultados/contenedores_lotes.json
"""
from __future__ import annotations

import json

import pandas as pd

from comun import CRUDOS, RAIZ, RESULTADOS, TRABAJO, clave



def main() -> None:
    d = pd.read_csv(CRUDOS / "contenedores.csv", sep=";", encoding="utf-8-sig", dtype=str)
    ref = pd.read_csv(TRABAJO / "barrios_ref.csv")
    ref["kd"], ref["kb"] = ref.distrito.map(clave), ref.nombre.map(clave)
    d["kd"], d["kb"] = d.Distrito.map(clave), d.Barrio.map(clave)
    d = d.merge(ref[["kd", "kb", "barrio", "dist"]], on=["kd", "kb"], how="left")
    sin = int(d.barrio.isna().sum())
    c = d.groupby("barrio").size().rename("contenedores").reset_index()
    c["barrio"] = c.barrio.astype(int)

    m = pd.read_parquet(TRABAJO / "avisos_2026.parquet", columns=["sub", "grupo", "barrio", "comparable"])
    g = m[m.grupo == "Cubos y contenedores"]
    subs = sorted(s for s in g["sub"].unique() if "ontenedor" in s)
    a = g[g["sub"].isin(subs)].groupby("barrio").size().rename("avisos_contenedores").reset_index()
    t = ref[["barrio", "nombre", "dist", "poblacion"]].merge(c, on="barrio", how="left").merge(a, on="barrio", how="left").fillna(0)
    t["avisos_por_100_contenedores"] = (100 * t.avisos_contenedores / t.contenedores.where(t.contenedores > 0)).round(1)
    t["contenedores_por_1000_hab"] = (1000 * t.contenedores / t.poblacion).round(1)
    t.to_csv(RESULTADOS / "contenedores_barrio.csv", index=False)

    # Lotes del contrato de recogida según el inventario
    inv = {str(l): sorted(int(x) for x in v.dropna().unique()) for l, v in d.groupby("Lote").dist}
    C = json.loads((RAIZ / "analisis" / "lotes_contratos.json").read_text(encoding="utf-8"))["contratos"]["recogida"]["lotes"]
    mio = {l.split()[0]: sorted(v["distritos"]) for l, v in C.items()}
    res = {
        "fichero": "20261016-inventariocontenedores.csv", "contenedores": int(len(d)), "sin_barrio": sin,
        "barrios_con_contenedores": int((t.contenedores > 0).sum()),
        "subcategorias_de_aviso_contadas": subs,
        "avisos_contados": int(t.avisos_contenedores.sum()),
        "ciudad_avisos_por_100_contenedores": round(100 * float(t.avisos_contenedores.sum()) / len(d), 1),
        "correlacion_spearman_avisos_y_contenedores_por_barrio": round(float(t.avisos_contenedores.corr(t.contenedores, method="spearman")), 3),
        "lotes_recogida_segun_inventario": inv, "lotes_recogida_en_el_analisis": mio, "coinciden": inv == mio,
    }
    (RESULTADOS / "contenedores_lotes.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(t.avisos_por_100_contenedores.describe().round(1).to_string())


if __name__ == "__main__":
    main()
