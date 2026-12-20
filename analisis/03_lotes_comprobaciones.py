"""Comprobaciones del hallazgo de los lotes.

1. Reparto cruzado (placebo): limpieza/zonas verdes/mobiliario usan un reparto de
   distritos en 6 lotes y pavimentos usa otro distinto. Si lo que manda es el contrato y
   no la geografía, cada servicio debe seguir SU reparto mejor que el del otro contrato.
2. Fronteras: barrios vecinos situados en distritos distintos. Si la frontera de lote
   importa, la diferencia entre vecinos debe ser mayor cuando pertenecen a lotes distintos
   que cuando están en distritos distintos del mismo lote.
"""
from __future__ import annotations

import json
from collections import defaultdict

import numpy as np
import pandas as pd

from comun import CRUDOS, RAIZ, RESULTADOS, TRABAJO

RNG = np.random.default_rng(7)
PLAZO = 30


def dif_por(a: pd.DataFrame, por: str) -> pd.DataFrame:
    a = a[a.seguimiento >= PLAZO]
    r = a.evento & (a.dias <= PLAZO)
    esp = a["sub"].map(r.groupby(a["sub"]).mean())
    g = pd.DataFrame({por: a[por], "o": r.astype(float), "e": esp}).groupby(por).agg(n=("o", "size"), o=("o", "mean"), e=("e", "mean"))
    g["dif"] = 100 * (g.o - g.e)
    return g


def eta2(x, w, lab):
    mu = np.average(x, weights=w)
    tot = np.sum(w * (x - mu) ** 2)
    entre = sum(w[lab == k].sum() * (np.average(x[lab == k], weights=w[lab == k]) - mu) ** 2 for k in np.unique(lab))
    return float(entre / tot)


def main() -> None:
    m = pd.read_parquet(TRABAJO / "avisos_2026.parquet")
    C = json.loads((RAIZ / "analisis" / "lotes_contratos.json").read_text(encoding="utf-8"))["contratos"]
    part = {cid: {d: l for l, v in c["lotes"].items() for d in v["distritos"]} for cid, c in C.items()}

    # --- 1. Reparto cruzado ----------------------------------------------------
    filas = []
    for cid in ("limpieza", "zonas_verdes", "mobiliario", "pavimentos"):
        a = m[m.grupo.isin(C[cid]["grupos"])]
        if "hasta" in C[cid]:
            a = a[a.recibido <= pd.Timestamp(C[cid]["hasta"]) + pd.Timedelta(days=1)]
        g = dif_por(a, "dist")
        x, w = g.dif.to_numpy(), g.n.to_numpy()
        for nombre, p in (("reparto de limpieza, zonas verdes y mobiliario", part["limpieza"]),
                          ("reparto de pavimentos", part["pavimentos"])):
            lab = np.array([p[d] for d in g.index])
            obs = eta2(x, w, lab)
            perm = np.array([eta2(x, w, RNG.permutation(lab)) for _ in range(5000)])
            filas.append({"servicio": cid, "reparto": nombre,
                          "es_su_reparto": (cid == "pavimentos") == (nombre == "reparto de pavimentos"),
                          "eta2": round(obs, 3), "p_permutacion": round(float((perm >= obs).mean()), 4)})
    pd.DataFrame(filas).to_csv(RESULTADOS / "lotes_reparto_cruzado.csv", index=False)
    print(pd.DataFrame(filas).to_string())

    # --- 2. Fronteras entre barrios vecinos ----------------------------------
    topo = json.loads((CRUDOS / "barrios_topo.json").read_text(encoding="utf-8"))
    de_arco = defaultdict(set)
    for g in topo["objects"]["Barrios"]["geometries"]:
        pr = g["properties"]
        cod = int(pr["CODDIS"]) * 100 + int(pr["COD_BAR"]) % 10
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        for poly in polys:
            for r in poly:
                for i in r:
                    de_arco[i if i >= 0 else ~i].add(cod)
    vecinos = sorted({tuple(sorted(s)) for s in de_arco.values() if len(s) == 2})
    pd.DataFrame(vecinos, columns=["a", "b"]).to_csv(RESULTADOS / "barrios_vecinos.csv", index=False)

    filas = []
    for cid in ("limpieza", "zonas_verdes", "mobiliario", "pavimentos", "recogida"):
        a = m[m.grupo.isin(C[cid]["grupos"])]
        if "hasta" in C[cid]:
            a = a[a.recibido <= pd.Timestamp(C[cid]["hasta"]) + pd.Timedelta(days=1)]
        g = dif_por(a, "barrio")
        g = g[g.n >= 50]
        p = part[cid]
        tipos = defaultdict(list)
        for x, y in vecinos:
            if x in g.index and y in g.index:
                dx, dy = x // 100, y // 100
                d = abs(g.dif[x] - g.dif[y])
                if dx == dy:
                    tipos["mismo distrito"].append(d)
                elif p[dx] == p[dy]:
                    tipos["distinto distrito, mismo lote"].append(d)
                else:
                    tipos["distinto lote"].append(d)
        for k, v in tipos.items():
            filas.append({"servicio": cid, "pares": k, "n_pares": len(v), "dif_media_pp": round(float(np.mean(v)), 2),
                          "dif_mediana_pp": round(float(np.median(v)), 2)})
        ml, dl = np.array(tipos["distinto distrito, mismo lote"]), np.array(tipos["distinto lote"])
        obs = dl.mean() - ml.mean()
        todo = np.concatenate([ml, dl])
        perm = np.array([(lambda z: z[len(ml):].mean() - z[: len(ml)].mean())(RNG.permutation(todo)) for _ in range(5000)])
        filas.append({"servicio": cid, "pares": "p (distinto lote > mismo lote, permutación)", "n_pares": len(todo),
                      "dif_media_pp": round(float((perm >= obs).mean()), 4), "dif_mediana_pp": np.nan})
    f = pd.DataFrame(filas)
    f.to_csv(RESULTADOS / "lotes_fronteras.csv", index=False)
    print(f.to_string())


if __name__ == "__main__":
    main()
