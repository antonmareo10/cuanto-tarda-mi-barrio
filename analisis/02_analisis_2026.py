"""Análisis principal de 2026. Cada cifra publicada sale de un fichero de resultados/.

Medidas (todas cuentan también los avisos sin resolución registrada):
  p7, p30, p90  % de avisos con resolución registrada en 7, 30 o 90 días o menos, entre los
                recibidos con al menos ese tiempo de seguimiento antes de la fecha de corte.
  mediana       días hasta que la mitad de los avisos tiene resolución (Kaplan-Meier, que
                trata como «todavía abiertos» los que no la tienen); vacía si no se alcanza.
Comparación ajustada: para cada barrio se calcula el porcentaje que le correspondería si
cada uno de sus avisos se resolviera al ritmo de toda la ciudad para su subcategoría
(estandarización indirecta). La diferencia entre lo observado y lo esperado es el
indicador ajustado, en puntos porcentuales.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy import stats
from scipy.sparse.linalg import lsqr

from comun import RAIZ, RESULTADOS, TRABAJO

PLAZOS = (7, 30, 90)
MIN_N = 100  # mínimo de avisos para publicar una cifra de barrio y categoría
RNG = np.random.default_rng(20261220)


def km_cuantil(dias: np.ndarray, evento: np.ndarray, q: float = 0.5) -> float:
    """Cuantil de Kaplan-Meier; NaN si la curva no llega a ese nivel."""
    if len(dias) == 0:
        return np.nan
    o = np.argsort(dias, kind="stable")
    d, e = dias[o], evento[o]
    n = len(d)
    s = np.cumprod(np.where(e, 1.0 - 1.0 / (n - np.arange(n)), 1.0))
    idx = np.nonzero(s <= 1.0 - q)[0]
    return float(d[idx[0]]) if len(idx) else np.nan


def resumen(g: pd.DataFrame) -> pd.Series:
    out = {"n": len(g), "pct_resuelto": 100 * g.evento.mean()}
    for p in PLAZOS:
        a = g.seguimiento >= p
        out[f"n{p}"] = int(a.sum())
        out[f"p{p}"] = 100 * g.loc[a, f"r{p}"].mean() if a.any() else np.nan
    d, e = g.dias.to_numpy(), g.evento.to_numpy()
    out["mediana"] = km_cuantil(d, e, 0.5)
    out["q25"] = km_cuantil(d, e, 0.25)
    out["q75"] = km_cuantil(d, e, 0.75)
    return pd.Series(out)


def ajustado(m: pd.DataFrame, por: str, plazo: int, celda: str = "sub") -> pd.DataFrame:
    """Observado frente a esperado por mezcla de subcategorías, con intervalo del 95 %."""
    a = m[m.seguimiento >= plazo]
    r = f"r{plazo}"
    tasa = a.groupby(celda)[r].mean()
    esp = a[celda].map(tasa)
    t = pd.DataFrame({por: a[por].to_numpy(), "obs": a[r].to_numpy().astype(float), "esp": esp.to_numpy(),
                      "var": (esp * (1 - esp)).to_numpy()})
    g = t.groupby(por).agg(n=("obs", "size"), obs=("obs", "mean"), esp=("esp", "mean"), var=("var", "sum"))
    g["ee"] = np.sqrt(g["var"]) / g["n"]
    g["dif"] = g.obs - g.esp
    out = pd.DataFrame({
        f"n{plazo}": g.n,
        f"p{plazo}": 100 * g.obs,
        f"esp{plazo}": 100 * g.esp,
        f"dif{plazo}": 100 * g.dif,
        f"dif{plazo}_inf": 100 * (g.dif - 1.96 * g.ee),
        f"dif{plazo}_sup": 100 * (g.dif + 1.96 * g.ee),
    })
    return out


def efectos_modelo(m: pd.DataFrame, plazo: int) -> pd.Series:
    """Comprobación: modelo lineal de probabilidad con efectos de subcategoría, mes,
    canal, día de la semana y franja horaria, más un efecto por barrio."""
    a = m[m.seguimiento >= plazo].copy()
    a["dow"] = a.recibido.dt.dayofweek
    a["franja"] = a.recibido.dt.hour // 6
    bloques, nombres = [], None
    for c in ["barrio", "sub", "mes", "canal", "dow", "franja"]:
        cod, niv = pd.factorize(a[c])
        if c != "barrio":  # se quita una categoría de referencia
            keep = cod > 0
            X = sp.csr_matrix((np.ones(keep.sum()), (np.nonzero(keep)[0], cod[keep] - 1)), shape=(len(a), len(niv) - 1))
        else:
            X = sp.csr_matrix((np.ones(len(a)), (np.arange(len(a)), cod)), shape=(len(a), len(niv)))
            nombres = niv
        bloques.append(X)
    X = sp.hstack(bloques).tocsr()
    y = a[f"r{plazo}"].to_numpy().astype(float)
    beta = lsqr(X, y, atol=1e-10, btol=1e-10, iter_lim=5000)[0]
    ef = pd.Series(beta[: len(nombres)], index=nombres)
    peso = a.barrio.value_counts().reindex(nombres)
    return 100 * (ef - np.average(ef, weights=peso))


def main() -> None:
    RESULTADOS.mkdir(exist_ok=True)
    m = pd.read_parquet(TRABAJO / "avisos_2026.parquet")
    ref = pd.read_csv(TRABAJO / "barrios_ref.csv")
    for p in PLAZOS:
        m[f"r{p}"] = m.evento & (m.dias <= p)

    # Todos los avisos (para describir la ciudad) y solo los comparables (para todo lo demás)
    todos = m
    resumen(todos).to_frame("valor").to_csv(RESULTADOS / "ciudad_todos_los_avisos.csv", float_format="%.3f")
    todos.groupby("grupo").apply(resumen, include_groups=False).reset_index().to_csv(
        RESULTADOS / "ciudad_grupos_todos_los_avisos.csv", index=False, float_format="%.3f")
    todos.groupby(["grupo", "sub", "comparable"]).apply(resumen, include_groups=False).reset_index().to_csv(
        RESULTADOS / "ciudad_subcategorias_todos_los_avisos.csv", index=False, float_format="%.3f")
    ing_todos = todos[todos.evento].groupby("grupo").dias.median().rename("mediana_solo_resueltos")
    ing_todos.to_csv(RESULTADOS / "ciudad_mediana_solo_resueltos_todos.csv", float_format="%.3f")
    m = m[m.comparable].copy()

    # ---- Ciudad -------------------------------------------------------------
    ciudad = resumen(m)
    g = m.groupby("grupo").apply(resumen, include_groups=False).reset_index()
    g.to_csv(RESULTADOS / "ciudad_grupos.csv", index=False, float_format="%.3f")
    s = m.groupby(["grupo", "sub"]).apply(resumen, include_groups=False).reset_index()
    s.to_csv(RESULTADOS / "ciudad_subcategorias.csv", index=False, float_format="%.3f")
    m.groupby("mes").apply(resumen, include_groups=False).reset_index().to_csv(
        RESULTADOS / "ciudad_meses.csv", index=False, float_format="%.3f")
    m.groupby("canal").apply(resumen, include_groups=False).reset_index().to_csv(
        RESULTADOS / "ciudad_canales.csv", index=False, float_format="%.3f")
    # Mediana «ingenua» (solo avisos con resolución), para explicar el sesgo.
    ing = m[m.evento].groupby("grupo").dias.median().rename("mediana_solo_resueltos")
    ing.to_csv(RESULTADOS / "ciudad_mediana_solo_resueltos.csv", float_format="%.3f")

    # ---- Barrios y distritos --------------------------------------------------
    for nivel, clave in (("barrios", "barrio"), ("distritos", "dist")):
        t = m.groupby(clave).apply(resumen, include_groups=False)
        for p in (7, 30):
            aj = ajustado(m, clave, p)
            t = t.drop(columns=[f"n{p}", f"p{p}"]).join(aj)
        if nivel == "barrios":
            for p in (7, 30):
                t[f"modelo{p}"] = efectos_modelo(m, p)
            t = t.join(ref.set_index("barrio"))
            t["avisos_por_1000"] = 1000 * t.n / t.poblacion
        else:
            d = ref.groupby("dist").agg(distrito=("distrito", "first"), poblacion=("poblacion", "sum"))
            t = t.join(d)
            t["avisos_por_1000"] = 1000 * t.n / t.poblacion
        t.reset_index().to_csv(RESULTADOS / f"{nivel}.csv", index=False, float_format="%.3f")
    barrios = pd.read_csv(RESULTADOS / "barrios.csv")
    distritos = pd.read_csv(RESULTADOS / "distritos.csv")

    # ---- Barrio × grupo y barrio × subcategoría -----------------------------
    bg = m.groupby(["barrio", "grupo"]).apply(resumen, include_groups=False).reset_index()
    bg.to_csv(RESULTADOS / "barrio_grupo.csv", index=False, float_format="%.3f")
    dg = m.groupby(["dist", "grupo"]).apply(resumen, include_groups=False).reset_index()
    dg.to_csv(RESULTADOS / "distrito_grupo.csv", index=False, float_format="%.3f")
    grandes = s[s.n >= 5000]["sub"]
    bs = m[m["sub"].isin(grandes)].groupby(["barrio", "sub"]).apply(resumen, include_groups=False).reset_index()
    bs.to_csv(RESULTADOS / "barrio_subcategoria.csv", index=False, float_format="%.3f")

    # ---- Evolución mensual por distrito (p7) ---------------------------------
    a7 = m[m.seguimiento >= 7]
    em = a7.groupby(["dist", "mes"]).agg(n=("r7", "size"), p7=("r7", lambda x: 100 * x.mean())).reset_index()
    em.to_csv(RESULTADOS / "distrito_mes.csv", index=False, float_format="%.3f")
    bm = a7.groupby(["barrio", "mes"]).agg(n=("r7", "size"), p7=("r7", lambda x: 100 * x.mean())).reset_index()
    bm.to_csv(RESULTADOS / "barrio_mes.csv", index=False, float_format="%.3f")

    # ---- Renta ------------------------------------------------------------------
    b = barrios.dropna(subset=["renta"])
    renta = {}
    for p in (7, 30):
        for col, nom in ((f"p{p}", "bruto"), (f"dif{p}", "ajustado")):
            rho, pv = stats.spearmanr(b.renta, b[col])
            renta[f"spearman_{nom}_{p}"] = {"rho": round(float(rho), 3), "p": float(f"{pv:.4g}")}
    q = pd.qcut(b.renta, 4, labels=["Q1 (renta más baja)", "Q2", "Q3", "Q4 (renta más alta)"])
    cu = b.groupby(q, observed=True).apply(lambda x: pd.Series({
        "barrios": len(x), "avisos": int(x.n.sum()),
        "renta_media": np.average(x.renta, weights=x.poblacion),
        "p7": np.average(x.p7, weights=x.n7), "esp7": np.average(x.esp7, weights=x.n7),
        "dif7": np.average(x.dif7, weights=x.n7),
        "p30": np.average(x.p30, weights=x.n30), "dif30": np.average(x.dif30, weights=x.n30),
        "avisos_por_1000": 1000 * x.n.sum() / x.poblacion.sum(),
    }), include_groups=False)
    cu.reset_index(names="cuartil").to_csv(RESULTADOS / "renta_cuartiles.csv", index=False, float_format="%.3f")
    rho_n, pv_n = stats.spearmanr(b.renta, b.avisos_por_1000)
    renta["spearman_avisos_por_1000"] = {"rho": round(float(rho_n), 3), "p": float(f"{pv_n:.4g}")}
    renta["barrios"] = int(len(b))

    # ---- Lotes de los contratos ----------------------------------------------
    lotes_def = json.loads((RAIZ / "analisis" / "lotes_contratos.json").read_text(encoding="utf-8"))["contratos"]
    filas, resumen_lotes = [], {}
    for cid, c in lotes_def.items():
        a = m[m.grupo.isin(c["grupos"])]
        if "hasta" in c:
            a = a[a.recibido <= pd.Timestamp(c["hasta"]) + pd.Timedelta(days=1)]
        d2l = {d: l for l, v in c["lotes"].items() for d in v["distritos"]}
        a = a[a.dist.isin(d2l)]
        res = {}
        for p in (7, 30):
            aj = ajustado(a, "dist", p)
            aj["lote"] = aj.index.map(d2l)
            x, w, lab = aj[f"dif{p}"].to_numpy(), aj[f"n{p}"].to_numpy(), aj.lote.to_numpy()

            def eta2(etq):
                mu = np.average(x, weights=w)
                tot = np.sum(w * (x - mu) ** 2)
                entre = sum(w[etq == k].sum() * (np.average(x[etq == k], weights=w[etq == k]) - mu) ** 2
                            for k in np.unique(etq))
                return entre / tot

            obs = eta2(lab)
            perm = np.array([eta2(RNG.permutation(lab)) for _ in range(5000)])
            res[p] = {"eta2": round(float(obs), 3), "p_permutacion": round(float((perm >= obs).mean()), 4),
                      "eta2_esperado_azar": round(float(perm.mean()), 3),
                      "rango_distritos_pp": round(float(x.max() - x.min()), 1)}
            aj2 = ajustado(a.assign(lote=a.dist.map(d2l)), "lote", p)
            for l, r in aj2.iterrows():
                filas.append({"contrato": cid, "plazo": p, "lote": l, "empresa": c["lotes"][l]["empresa"],
                              "distritos": len(c["lotes"][l]["distritos"]), "n": int(r[f"n{p}"]),
                              "pct": r[f"p{p}"], "esperado": r[f"esp{p}"], "dif": r[f"dif{p}"],
                              "dif_inf": r[f"dif{p}_inf"], "dif_sup": r[f"dif{p}_sup"]})
            aj.reset_index().assign(contrato=cid, plazo=p).rename(
                columns={f"n{p}": "n", f"p{p}": "pct", f"esp{p}": "esperado", f"dif{p}": "dif",
                         f"dif{p}_inf": "dif_inf", f"dif{p}_sup": "dif_sup"}
            ).to_csv(RESULTADOS / f"lotes_distritos_{cid}_{p}.csv", index=False, float_format="%.3f")
        resumen_lotes[cid] = {"nombre": c["nombre"], "avisos": int(len(a)), "distritos": int(a.dist.nunique()),
                              "lotes": len(c["lotes"]), "plazo7": res[7], "plazo30": res[30]}
    pd.DataFrame(filas).to_csv(RESULTADOS / "lotes.csv", index=False, float_format="%.3f")

    # ---- Resumen general -------------------------------------------------------
    ok = barrios.n7 >= 0
    resum = {
        "ciudad": {k: (round(float(v), 3) if pd.notna(v) else None) for k, v in ciudad.items()},
        "barrios": {
            "n": int(len(barrios)),
            "p7_min": round(float(barrios.p7.min()), 1), "p7_max": round(float(barrios.p7.max()), 1),
            "dif7_min": round(float(barrios.dif7.min()), 1), "dif7_max": round(float(barrios.dif7.max()), 1),
            "dif7_desv_tipica_ponderada": round(float(np.sqrt(np.average(barrios.dif7 ** 2, weights=barrios.n7))), 2),
            "con_diferencia_clara_7": int(((barrios.dif7_inf > 0) | (barrios.dif7_sup < 0)).sum()),
            "correlacion_bruto_ajustado_7": round(float(np.corrcoef(barrios.p7, barrios.dif7)[0, 1]), 3),
            "correlacion_ajustado_modelo_7": round(float(np.corrcoef(barrios.dif7, barrios.modelo7)[0, 1]), 3),
            "correlacion_ajustado_modelo_30": round(float(np.corrcoef(barrios.dif30, barrios.modelo30)[0, 1]), 3),
            "var_p7_bruto": round(float(np.var(barrios.p7)), 2),
            "var_dif7": round(float(np.var(barrios.dif7)), 2),
        },
        "distritos": {
            "p7_min": round(float(distritos.p7.min()), 1), "p7_max": round(float(distritos.p7.max()), 1),
            "dif7_min": round(float(distritos.dif7.min()), 1), "dif7_max": round(float(distritos.dif7.max()), 1),
        },
        "renta": renta,
        "lotes": resumen_lotes,
    }
    (RESULTADOS / "resumen.json").write_text(json.dumps(resum, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resum, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
