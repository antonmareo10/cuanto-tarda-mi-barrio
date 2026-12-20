"""Genera el informe del estudio (estudio/informe.html y figuras) a partir de resultados/.
Todas las cifras del texto se leen de los ficheros de resultados."""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from comun import RAIZ, RESULTADOS

EST = RAIZ / "estudio"
FIG = EST / "figuras"
TINTA, AZUL, NARANJA, GRIS = "#14213d", "#1f5fa8", "#b4530a", "#8a93a6"
PALETA = ["#1f5fa8", "#b4530a", "#2a9d8f", "#8e44ad", "#c0392b", "#7f8c8d"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#5b6578", "axes.labelcolor": TINTA, "text.color": TINTA,
                     "xtick.color": "#3d4a63", "ytick.color": "#3d4a63", "figure.dpi": 160})


def es(x, d=1):
    t = f"{abs(x):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if x < 0 and float(f"{x:.{d}f}") != 0 else "") + t


def sg(x, d=1):
    return ("+" if x > 0 else "−" if x < 0 else "") + es(abs(x), d)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    R = json.loads((RESULTADOS / "resumen.json").read_text(encoding="utf-8"))
    EN = json.loads((RESULTADOS / "enlace_2026.json").read_text(encoding="utf-8"))
    C = json.loads((RAIZ / "analisis" / "lotes_contratos.json").read_text(encoding="utf-8"))["contratos"]
    cg = pd.read_csv(RESULTADOS / "ciudad_grupos.csv")
    ing = pd.read_csv(RESULTADOS / "ciudad_mediana_solo_resueltos.csv").set_index("grupo").mediana_solo_resueltos
    cs = pd.read_csv(RESULTADOS / "ciudad_subcategorias.csv")
    barrios = pd.read_csv(RESULTADOS / "barrios.csv")
    distritos = pd.read_csv(RESULTADOS / "distritos.csv")
    rq = pd.read_csv(RESULTADOS / "renta_cuartiles.csv")
    lt = pd.read_csv(RESULTADOS / "lotes.csv", dtype={"lote": str})
    fr = pd.read_csv(RESULTADOS / "lotes_fronteras.csv")
    cr = pd.read_csv(RESULTADOS / "lotes_reparto_cruzado.csv")
    evd = pd.read_csv(RESULTADOS / "evolucion_distritos_servicio.csv", dtype={"lote": str})
    evl = pd.read_csv(RESULTADOS / "evolucion_lotes.csv")
    evc = pd.read_csv(RESULTADOS / "evolucion_ciudad.csv")
    ndist = distritos.set_index("dist").distrito.str.replace(" - ", "-").to_dict()
    SERV = {"limpieza": "Limpieza", "zonas_verdes": "Zonas verdes y arbolado", "pavimentos": "Calzadas y aceras",
            "mobiliario": "Mobiliario urbano", "recogida": "Recogida (cubos y muebles)", "alumbrado": "Alumbrado"}

    # Figura 1: lo que tarda cada tipo de aviso
    g = cg[~cg.grupo.isin(["Otros"])].sort_values("p30")
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    y = np.arange(len(g))
    ax.barh(y, g.p90, color="#d7dde8", label="en 90 días")
    ax.barh(y, g.p30, color="#7fa3cf", label="en 30 días")
    ax.barh(y, g.p7, color=AZUL, label="en 7 días")
    ax.set_yticks(y, g.grupo)
    ax.set_xlim(0, 100)
    ax.set_xlabel("% de avisos recibidos con resolución registrada")
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("Cada tipo de aviso tiene su reloj", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f1_tipos.png")
    plt.close(fig)

    # Figura 2: renta
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    ax.axhline(0, color="#5b6578", lw=0.8)
    ax.scatter(barrios.renta / 1000, barrios.dif30, s=np.sqrt(barrios.n) / 3.2, color=AZUL, alpha=0.65, edgecolor="white", lw=0.4)
    ax.set_xlabel("Renta media disponible por persona (miles de €, 2023)")
    ax.set_ylabel("Diferencia con lo normal\n(puntos, 30 días)")
    rho = R["renta"]["spearman_ajustado_30"]["rho"]
    ax.set_title(f"No se aprecia relación con la renta del barrio (ρ = {es(rho, 2)})", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f2_renta.png")
    plt.close(fig)

    # Figura 3: distritos por lote
    fig, axs = plt.subplots(2, 2, figsize=(7.6, 6.9), sharex=False)
    for ax, cid in zip(axs.ravel(), ("zonas_verdes", "pavimentos", "limpieza", "mobiliario")):
        d = pd.read_csv(RESULTADOS / f"lotes_distritos_{cid}_30.csv", dtype={"lote": str}).sort_values(["lote", "dif"])
        lotes = sorted(d.lote.unique())
        yy, labs = [], []
        pos = 0
        for i, l in enumerate(lotes):
            x = d[d.lote == l]
            for _, r in x.iterrows():
                ax.plot([0, r.dif], [pos, pos], color=PALETA[i % 6], lw=1.2, alpha=0.5)
                ax.scatter(r.dif, pos, color=PALETA[i % 6], s=26, zorder=3)
                yy.append(pos)
                labs.append(ndist[r.dist])
                pos += 1
            ax.text(1.0, pos - len(x) / 2 - 0.5, f"Lote {l}", transform=ax.get_yaxis_transform(), ha="right", va="center",
                    fontsize=7.5, color=PALETA[i % 6], fontweight="bold")
            pos += 0.8
        ax.axvline(0, color="#5b6578", lw=0.8)
        ax.set_yticks(yy, labs, fontsize=7.8)
        ax.invert_yaxis()
        ax.set_title(SERV[cid], loc="left", fontsize=9.5, fontweight="bold")
        ax.set_xlabel("puntos sobre lo normal, 30 días", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "f3_lotes.png")
    plt.close(fig)

    # Figura 4: fronteras por parejas de distritos
    fdd = pd.read_csv(RESULTADOS / "lotes_fronteras_distritos.csv").set_index("servicio")
    orden = ["zonas_verdes", "mobiliario", "pavimentos", "limpieza", "recogida"]
    fig, ax = plt.subplots(figsize=(7.4, 3.1))
    x = np.arange(len(orden))
    for k, (col, c, lab) in enumerate((("dif_mismo_lote_pp", GRIS, "distritos vecinos del mismo lote"),
                                       ("dif_distinto_lote_pp", NARANJA, "distritos vecinos de lotes distintos"))):
        v = [fdd.loc[s_, col] for s_ in orden]
        ax.bar(x + (k - 0.5) * 0.36, v, 0.34, color=c, label=lab)
        for xi, vi in zip(x, v):
            ax.text(xi + (k - 0.5) * 0.36, vi + 0.5, es(vi), ha="center", fontsize=8)
    ax.set_xticks(x, [SERV[s_].replace(" (cubos y muebles)", "").replace(" y arbolado", "") for s_ in orden], fontsize=8.5)
    ax.set_ylabel("diferencia media entre\nbarrios vecinos (puntos)")
    ax.set_ylim(0, max(fdd.dif_distinto_lote_pp) * 1.18)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.set_title("El salto está en el límite del lote, en tres servicios", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f4_fronteras.png")
    plt.close(fig)

    # Figura 5: evolución, una línea por lote (media ponderada de sus distritos)
    evd["nd"] = evd.n * evd.dif30
    la = evd.groupby(["servicio", "lote", "anio"])[["nd", "n"]].sum()
    la = (la.nd / la.n).rename("dif").reset_index()
    fig, axs = plt.subplots(1, 3, figsize=(7.6, 3.2), sharey=True)
    for ax, cid in zip(axs, ("zonas_verdes", "limpieza", "pavimentos")):
        e = la[la.servicio == cid]
        for k, (l, x) in enumerate(e.groupby("lote")):
            x = x.sort_values("anio")
            ax.plot(x.anio, x.dif, color=PALETA[k % 6], lw=1.8, marker="o", ms=3.5)
            ax.text(x.anio.iloc[-1] + 0.08, x.dif.iloc[-1], str(l), color=PALETA[k % 6], fontsize=8, va="center", fontweight="bold")
        ax.axhline(0, color="#5b6578", lw=0.8)
        ax.set_xticks(sorted(e.anio.unique()))
        ax.set_xlim(e.anio.min() - 0.15, e.anio.max() + 0.35)
        ax.set_title(SERV[cid], loc="left", fontsize=9.5, fontweight="bold")
    axs[0].set_ylabel("puntos sobre lo normal, 30 días")
    fig.suptitle("Cada línea es un lote (el número, al final de la línea)", x=0.01, ha="left", fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f5_evolucion.png")
    plt.close(fig)

    # ----- cifras para el texto -----
    def miles(n):
        return f"{int(n):,}".replace(",", ".")

    ci = R["ciudad"]
    gi = cg.set_index("grupo")
    acera = cs[cs["sub"] == "Desperfecto en acera"].iloc[0]
    farola = cs[cs["sub"] == "Farola sin luz"].iloc[0]
    zv = lt[(lt.contrato == "zonas_verdes") & (lt.plazo == 30)].set_index("lote")
    pv = lt[(lt.contrato == "pavimentos") & (lt.plazo == 30)].set_index("lote")
    lm = lt[(lt.contrato == "limpieza") & (lt.plazo == 30)].set_index("lote")
    mb = lt[(lt.contrato == "mobiliario") & (lt.plazo == 30)].set_index("lote")
    F = fr.set_index(["servicio", "pares"])
    X = cr.set_index(["servicio", "es_su_reparto"])
    b_ord = barrios.sort_values("dif30")
    L = R["lotes"]

    def fila_lote(t, c):
        return "".join(
            f"<tr><td>{l}</td><td>{', '.join(ndist[d] for d in C[c]['lotes'][l]['distritos'])}</td>"
            f"<td class='n'>{miles(r.n)}</td><td class='n'>{es(r.pct)} %</td><td class='n'>{es(r.esperado)} %</td>"
            f"<td class='n {'pos' if r.dif >= 0 else 'neg'}'>{sg(r.dif)}</td></tr>"
            for l, r in t.iterrows())

    evd["nd"] = evd.n * evd.dif30
    LA = evd.groupby(["servicio", "lote", "anio"])[["nd", "n"]].sum()
    LA = (LA.nd / LA.n).unstack("anio")  # media ponderada por avisos, por lote y año
    LA.round(2).to_csv(RESULTADOS / "evolucion_lotes_media.csv")
    FDT = pd.read_csv(RESULTADOS / "lotes_fronteras_distritos_todos_los_avisos.csv").set_index("servicio")
    FDc = pd.read_csv(RESULTADOS / "lotes_fronteras_distritos.csv").set_index("servicio")
    el = evl.pivot(index="anio", columns="servicio", values="eta2_reparto_2026")

    TOD = pd.read_csv(RESULTADOS / "ciudad_todos_los_avisos.csv", index_col=0).valor
    FD = pd.read_csv(RESULTADOS / "lotes_fronteras_distritos.csv").set_index("servicio")
    PLA = pd.read_csv(RESULTADOS / "lotes_placebos.csv")
    PLA = PLA[PLA.reparto.str.startswith("limpieza")].set_index("variable").eta2
    PLA_renta = PLA[[k for k in PLA.index if k.startswith("renta")][0]]
    PLA_sen = PLA[[k for k in PLA.index if "Señales" in k][0]]
    SL = pd.read_csv(RESULTADOS / "lotes_sin_un_lote.csv").set_index("servicio")
    EST_S = json.loads((RESULTADOS / "estabilidad_semestres.json").read_text(encoding="utf-8"))
    CL = json.loads((RESULTADOS / "barrios_diferencia_clara.json").read_text(encoding="utf-8"))
    exc = pd.read_csv(RESULTADOS / "subcategorias_excluidas.csv").head(6)
    EXC_TXT = "; ".join(f"{r['sub'].lower().replace('petición: ', 'petición de ')} ({miles(r.n)} avisos, {es(r.pct)} % con resolución)" for _, r in exc.iterrows())
    rc = lt[(lt.contrato == "recogida") & (lt.plazo == 30)].set_index("lote")
    al = lt[(lt.contrato == "alumbrado") & (lt.plazo == 30)].set_index("lote")
    ZVD = pd.read_csv(RESULTADOS / "lotes_distritos_zonas_verdes_30.csv").set_index("dist").dif

    def lectura(p):
        return "salto claro" if p < 0.001 else "salto moderado" if p < 0.02 else "señal débil" if p < 0.05 else "sin diferencia"

    FILAS_FD = "".join(
        f"<tr><td>{SERV[s]}</td><td class='n'>{es(r.dif_mismo_lote_pp)}</td><td class='n'>{es(r.dif_distinto_lote_pp)}</td>"
        f"<td class='n'>{int(r.pares_distritos_mismo_lote)} y {int(r.pares_distritos_distinto_lote)}</td>"
        f"<td class='n'>{'&lt; 0,001' if r.p_permutacion < 0.001 else es(r.p_permutacion, 3)}</td><td>{lectura(r.p_permutacion)}</td></tr>"
        for s, r in FD.loc[["zonas_verdes", "mobiliario", "pavimentos", "limpieza", "recogida"]].iterrows())
    ANEXO = "".join(
        f"<tr><td><strong>{c['nombre'].split(' (')[0]}</strong><br><span class=nota>{c['vigencia']}</span></td>"
        f"<td>{'<br>'.join('<strong>' + l + ':</strong> ' + ', '.join(ndist[d] for d in v['distritos']) for l, v in c['lotes'].items())}</td></tr>"
        for c in C.values())
    FUENTES_L = " · ".join(f"{c['nombre'].split(' (')[0]}: <a href=\"{c['fuente'][c['fuente'].index('http'):]}\">{c['fuente'][:c['fuente'].index('http')].rstrip(': ')}</a>" for c in C.values())

    html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Las fronteras invisibles. Estudio sobre los avisos de los vecinos de Madrid</title>
<style>
@page {{ size: A4; margin: 16mm 16mm; }}
body {{ font: 10.2pt/1.47 system-ui, "Segoe UI", Roboto, Arial, sans-serif; color: #14213d; max-width: 780px; margin: 0 auto; padding: 1.2rem; }}
h1 {{ font: 700 25pt/1.1 Georgia, serif; margin: 0 0 .3rem; }}
h2 {{ font: 700 14pt/1.2 Georgia, serif; margin: 1.2rem 0 .35rem; break-after: avoid; }}
p {{ margin: .45rem 0; }}
.sub {{ font-size: 12.3pt; color: #3d4a63; margin: 0 0 .8rem; }}
.autor {{ color: #5b6578; font-size: 9.5pt; border-bottom: 2px solid #14213d; padding-bottom: .6rem; }}
.clave {{ background: #f1efe9; border-left: 5px solid #e0a100; padding: .6rem 1rem; margin: .8rem 0; }}
.clave li {{ margin-bottom: .25rem; }}
figure {{ margin: .6rem 0; break-inside: avoid; }} figure img {{ width: 100%; max-height: 120mm; object-fit: contain; }}
figure.media img {{ max-height: 70mm; }} figure.mapa img {{ max-height: 60mm; }} figure.alta img {{ max-height: 86mm; }}
table.larga {{ break-inside: auto; font-size: 8.2pt; }} table.larga td {{ padding: .16rem .35rem; }} table.larga tr {{ break-inside: avoid; }}
figcaption {{ font-size: 8.6pt; color: #5b6578; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8.7pt; margin: .5rem 0; break-inside: avoid; }}
th, td {{ border-bottom: 1px solid #d9d5cb; padding: .26rem .35rem; text-align: left; vertical-align: top; }}
th {{ border-bottom: 2px solid #14213d; font-size: 8pt; text-transform: uppercase; letter-spacing: .03em; }}
.n {{ text-align: right; white-space: nowrap; }} .pos {{ color: #123c6c; font-weight: 700; }} .neg {{ color: #7a3604; font-weight: 700; }}
.nota {{ font-size: 8.7pt; color: #3d4a63; }} a {{ color: #174a85; }}
dl.glosario dt {{ font-weight: 700; float: left; margin-right: .4rem; }} dl.glosario dd {{ margin: 0 0 .3rem; }}
</style></head><body>
<h1>Las fronteras invisibles</h1>
<p class="sub">Cuánto se tarda en resolver un aviso de un vecino de Madrid no se ordena por la renta del barrio. En zonas verdes, mobiliario urbano y calzadas cambia al cruzar el límite de un lote de contrato.</p>
<p class="autor">Antonio González Fernández · diciembre de 2026 · Estudio con datos abiertos del Ayuntamiento de Madrid (datos.madrid.es) · Acompaña a la web «¿Cuánto tarda mi barrio?»</p>

<div class="clave"><strong>En una página</strong><ul>
<li>En 2026 los vecinos dieron <strong>{miles(EN['avisos_en_analisis'])} avisos</strong> (del 1 de enero al 18 de diciembre). El {es(TOD.p7)} % tiene resolución registrada en 7 días y el {es(TOD.p30)} % en 30. El {es(100 - EN['pct_con_resolucion'])} % no tenía resolución registrada en la fecha de corte.</li>
<li><strong>Cautela principal: se mide el registro del cierre, no la reparación.</strong> En {EN['subcategorias_fuera_de_comparacion']} tipos de aviso ({miles(EN['avisos_fuera_de_comparacion'])} avisos) el cierre no se anota de forma fiable, y quedan fuera de todas las comparaciones. Con los {miles(EN['avisos_comparables'])} restantes: {es(ci['p7'])} % en 7 días, {es(ci['p30'])} % en 30 y la mitad resueltos en {es(ci['mediana'])} días.</li>
<li>Medir solo los avisos ya resueltos engaña. En calzadas y aceras la mediana de los resueltos es de {es(ing['Calzadas y aceras'])} días, pero a los 90 días solo el {es(gi.p90['Calzadas y aceras'])} % tiene resolución. Por eso aquí cuentan todos los avisos recibidos.</li>
<li>Descontado el tipo de aviso, <strong>no se aprecia relación con la renta del barrio</strong>: correlación de Spearman de {es(R['renta']['spearman_ajustado_30']['rho'], 2)} (30 días) y {es(R['renta']['spearman_ajustado_7']['rho'], 2)} (7 días) en los 131 barrios.</li>
<li>Sí hay un salto en <strong>los límites de los lotes de los contratos</strong>. Entre distritos que se tocan, la diferencia media entre barrios vecinos es de {es(FD.dif_distinto_lote_pp['zonas_verdes'])} puntos si los separa un límite de lote de zonas verdes y de {es(FD.dif_mismo_lote_pp['zonas_verdes'])} si comparten lote; en mobiliario, {es(FD.dif_distinto_lote_pp['mobiliario'])} frente a {es(FD.dif_mismo_lote_pp['mobiliario'])}; en calzadas y aceras, {es(FD.dif_distinto_lote_pp['pavimentos'])} frente a {es(FD.dif_mismo_lote_pp['pavimentos'])}. En limpieza la señal es débil; en recogida no existe, y en alumbrado los tres lotes quedan igual.</li>
<li>Esto no evalúa a ninguna empresa ni a ningún servicio municipal, y no prueba una causa: un lote es también una zona de la ciudad y una forma de anotar los cierres. Indica dónde conviene mirar.</li>
</ul></div>

<figure class="mapa"><img src="figuras/f0_mapa.png" alt="Mapa de los barrios de Madrid según la diferencia con lo normal en avisos de zonas verdes, con los límites de los lotes del contrato"><figcaption>Mapa de la web: avisos de zonas verdes y arbolado de 2026 resueltos en 30 días, diferencia de cada barrio con lo normal para sus avisos (azul, más cierres en plazo; naranja, menos; cortes en ±2, ±5, ±10 y ±15 puntos). La línea gruesa separa los seis lotes del contrato vigente hasta el 31 de octubre. Fuente: web/datos/barrios.json.</figcaption></figure>

<h2>1. Los datos y cómo se miden los plazos</h2>
<p>El conjunto «Avisos ciudadanos» del portal de datos abiertos publica dos ficheros por año: los avisos recibidos y los tramitados. No llevan identificador, pero la combinación de fecha y hora de recepción, subcategoría, vía, número, coordenadas y canal es prácticamente única: en 2026 hay {EN['claves_duplicadas_recibidos']} claves repetidas entre {miles(EN['filas_recibidos'])} filas de avisos recibidos, y los {miles(EN['filas_tramitados'])} tramitados encuentran su pareja ({EN['tramitados_sin_pareja_en_recibidos']} sin ella). Así se sabe, para cada aviso recibido, si tiene resolución y cuándo. De esas filas se quitan {EN['claves_duplicadas_recibidos']} repetidas, {EN['excluidos_pruebas_y_desactivadas']} de pruebas y {EN['excluidos_sin_distrito_o_barrio']} sin barrio: quedan los {miles(EN['avisos_en_analisis'])} avisos del análisis.</p>
<p>Se usan tres medidas, siempre sobre avisos recibidos: el porcentaje con resolución en 7, 30 y 90 días (solo entre los avisos que ya han tenido ese tiempo de seguimiento) y la mediana de Kaplan-Meier, que trata como abiertos los que no tienen resolución.</p>
<p><strong>Qué avisos se comparan.</strong> Un tipo de aviso queda fuera si menos del 25 % de sus avisos tiene resolución registrada en toda la ciudad, o si en tres o más distritos con 50 avisos o más no consta casi ninguna (menos del 1 %). Son {EN['subcategorias_fuera_de_comparacion']} tipos; los mayores, {EXC_TXT}. No sabemos por qué no consta el cierre: puede que no vuelva a este fichero. No deben leerse como avisos desatendidos. Esta regla importa: con los sacos de escombros dentro, la recogida de residuos parecía seguir sus lotes; sin ellos, no (apartado 3).</p>
<p>Para comparar territorios se descuenta la mezcla de avisos: a cada barrio se le calcula el porcentaje que tendría si cada uno de sus avisos se resolviera al ritmo de toda la ciudad para su subcategoría («lo normal»), y se resta de lo observado. Esa diferencia, en puntos porcentuales, es el indicador. Un modelo de regresión con efectos de subcategoría, mes, canal, día de la semana y franja horaria da prácticamente lo mismo (correlación de {es(R['barrios']['correlacion_ajustado_modelo_30'], 3)} entre los dos indicadores de barrio). El indicador de un barrio es bastante estable: la correlación entre el primer y el segundo semestre es de {es(EST_S['correlacion_entre_semestres'], 2)}, con una desviación típica de {es(EST_S['desv_tipica_de_la_diferencia_pp'])} puntos en la diferencia entre semestres. Con ese umbral y el margen de error del cálculo, {CL['plazo7']['con_diferencia_clara']} de los 131 barrios se separan con claridad de lo normal a 7 días ({CL['plazo7']['por_encima']} por encima y {CL['plazo7']['por_debajo']} por debajo).</p>
<figure class="media"><img src="figuras/f1_tipos.png" alt="Porcentaje de avisos con resolución registrada en 7, 30 y 90 días por tipo de aviso"><figcaption>Figura 1. Avisos recibidos en 2026 con resolución registrada en 7, 30 y 90 días, por tipo (solo tipos comparables). Fuente: resultados/ciudad_grupos.csv.</figcaption></figure>
<p>Una farola sin luz se resuelve en 7 días el {es(farola.p7)} % de las veces; un desperfecto en acera, el {es(acera.p7)} %, y a los 90 días el {es(acera.p90)} %. Calzadas y aceras es el grupo comparable con menos cierres registrados: se usa, pero con esa reserva.</p>

<h2>2. No se ordena por renta</h2>
<p>Sin ajustar, los barrios van del {es(R['barrios']['p7_min'])} % al {es(R['barrios']['p7_max'])} % de avisos resueltos en 7 días. Y sin ajustar sí parece haber relación con la renta: a 7 días la correlación es de {es(R['renta']['spearman_bruto_7']['rho'], 2)}, y el tramo de renta más alta resuelve el {es(rq.p7.iloc[3], 0)} % frente al {es(rq.p7.iloc[0], 0)} % del más bajo. Pero es mezcla de avisos (en los barrios de más renta pesan más los tipos lentos): al descontarla, la varianza entre barrios baja de {es(R['barrios']['var_p7_bruto'])} a {es(R['barrios']['var_dif7'])}. Lo que queda no se ordena por renta: los cuatro tramos de renta tienen diferencias de {', '.join(sg(v) for v in rq.dif30)} puntos a 30 días (del tramo más bajo al más alto). Con 131 barrios, una correlación así no se distingue de cero, aunque tampoco descarta una relación pequeña. Lo que sí cambia con la renta es cuánto se avisa: {', '.join(es(v, 0) for v in rq.avisos_por_1000)} avisos por 1.000 habitantes del tramo más bajo al más alto (ρ = {es(R['renta']['spearman_avisos_por_1000']['rho'], 2)}); el máximo está en el tercer tramo.</p>
<figure class="media"><img src="figuras/f2_renta.png" alt="Dispersión de la diferencia con lo normal frente a la renta por barrio"><figcaption>Figura 2. Cada punto es un barrio; el tamaño, sus avisos. Renta: Panel de indicadores de distritos y barrios (dato de 2023). Fuente: resultados/barrios.csv.</figcaption></figure>

<h2>3. El salto está en el límite de los lotes</h2>
<p>La limpieza, las zonas verdes, el mobiliario, los pavimentos, la recogida de residuos y el alumbrado se prestan con contratos divididos en lotes, y cada lote agrupa varios distritos contiguos. Si se ordenan los distritos por lote, en algunos servicios quedan juntos los del mismo lote y lejos los de otros (figura 3).</p>
<figure class="alta"><img src="figuras/f3_lotes.png" alt="Diferencia con lo normal por distrito, agrupados por lote, en cuatro servicios"><figcaption>Figura 3. Diferencia con lo normal a 30 días, por distrito y lote. Fuente: resultados/lotes_distritos_*_30.csv.</figcaption></figure>
<table><caption class="nota">Tabla 1. Zonas verdes y arbolado (avisos recibidos hasta el 31 de octubre de 2026)</caption>
<tr><th>Lote</th><th>Distritos</th><th class="n">Avisos</th><th class="n">30 días</th><th class="n">Lo normal</th><th class="n">Dif.</th></tr>{fila_lote(zv, 'zonas_verdes')}</table>
<table><caption class="nota">Tabla 2. Calzadas y aceras</caption>
<tr><th>Lote</th><th>Distritos</th><th class="n">Avisos</th><th class="n">30 días</th><th class="n">Lo normal</th><th class="n">Dif.</th></tr>{fila_lote(pv, 'pavimentos')}</table>
<table><caption class="nota">Tabla 3. Mobiliario urbano (avisos recibidos hasta el 31 de octubre de 2026)</caption>
<tr><th>Lote</th><th>Distritos</th><th class="n">Avisos</th><th class="n">30 días</th><th class="n">Lo normal</th><th class="n">Dif.</th></tr>{fila_lote(mb, 'mobiliario')}</table>
<p><strong>Por qué no basta con ese dibujo.</strong> El lote «explica» el {es(100 * L['zonas_verdes']['plazo30']['eta2'], 0)} % de las diferencias entre distritos en zonas verdes, el {es(100 * L['mobiliario']['plazo30']['eta2'], 0)} % en mobiliario, el {es(100 * L['pavimentos']['plazo30']['eta2'], 0)} % en calzadas y el {es(100 * L['limpieza']['plazo30']['eta2'], 0)} % en limpieza. Pero cualquier reparto de distritos contiguos explica mucho de casi todo: ese mismo reparto «explica» el {es(100 * PLA_renta, 0)} % de las diferencias de renta entre distritos y el {es(100 * PLA_sen, 0)} % en avisos de señales y semáforos, que son de otro contrato. Así que esa cifra no prueba nada por sí sola, y este estudio no se apoya en ella.</p>
<p><strong>La comprobación que separa mejor lote y zona: las fronteras.</strong> Se comparan barrios que comparten linde y pertenecen a distritos distintos, y se promedian por pareja de distritos (figura 4). Si lo que manda es la zona, da igual que entre ellos pase o no un límite de lote. No da igual en tres servicios, con claridad en dos:</p>
<table><caption class="nota">Tabla 4. Diferencia media entre barrios vecinos de distritos que se tocan (puntos, indicador a 30 días). p: prueba de permutación entre parejas de distritos.</caption>
<tr><th>Servicio</th><th class="n">Mismo lote</th><th class="n">Distinto lote</th><th class="n">Parejas</th><th class="n">p</th><th>Lectura</th></tr>{FILAS_FD}</table>
<figure class="media"><img src="figuras/f4_fronteras.png" alt="Diferencia media entre barrios vecinos de distritos distintos según compartan lote o no"><figcaption>Figura 4. Fuente: resultados/lotes_fronteras_distritos.csv.</figcaption></figure>
<p>En mobiliario hay menos parejas porque solo {int(FDc.barrios_con_50_avisos['mobiliario'])} barrios llegan a 50 avisos. Y su dibujo es llamativo: tres lotes rondan el 75 % y tres el 35 %, sin término medio (tabla 3). Un corte tan limpio hace pensar más en la forma de anotar el cierre que en el servicio. En alumbrado no se hace esta prueba, porque dos distritos están partidos entre dos lotes. <strong>Sensibilidad:</strong> repitiendo la tabla con todos los avisos, sin excluir ningún subtipo, zonas verdes ({es(FDT.dif_distinto_lote_pp['zonas_verdes'])} frente a {es(FDT.dif_mismo_lote_pp['zonas_verdes'])}), mobiliario ({es(FDT.dif_distinto_lote_pp['mobiliario'])} frente a {es(FDT.dif_mismo_lote_pp['mobiliario'])}), calzadas ({es(FDT.dif_distinto_lote_pp['pavimentos'])} frente a {es(FDT.dif_mismo_lote_pp['pavimentos'])}) y limpieza ({es(FDT.dif_distinto_lote_pp['limpieza'])} frente a {es(FDT.dif_mismo_lote_pp['limpieza'])}) dan lo mismo; solo cambia la recogida ({es(FDT.dif_distinto_lote_pp['recogida'])} frente a {es(FDT.dif_mismo_lote_pp['recogida'])}), por los sacos de escombros, cuyo cierre no consta en siete distritos (resultados/lotes_fronteras_distritos_todos_los_avisos.csv).</p>
<p>En limpieza el resultado depende de un solo lote: sin el lote 6 (Carabanchel, Usera y Villaverde, {sg(lm.dif['6'])} puntos), el reparto pasa de explicar el {es(100 * SL.eta2_todos['limpieza'], 0)} % al {es(100 * SL.eta2_sin_ese_lote['limpieza'], 0)} %. En zonas verdes, mobiliario y calzadas no depende de ninguno ({es(100 * SL.eta2_sin_ese_lote['zonas_verdes'], 0)} %, {es(100 * SL.eta2_sin_ese_lote['mobiliario'], 0)} % y {es(100 * SL.eta2_sin_ese_lote['pavimentos'], 0)} % quitando el lote que más pesa). En recogida (cubos y muebles), una vez fuera los sacos de escombros, los tres lotes resuelven igual ({', '.join(sg(v) for v in rc.dif)} puntos), y en alumbrado también ({', '.join(sg(v) for v in al.dif)}).</p>
<p>Una excepción que hay que decir: en zonas verdes, Chamartín ({sg(ZVD[5])} puntos) se parece a sus vecinos Tetuán y Chamberí, del lote 1 ({sg(ZVD[6])} y {sg(ZVD[7])}), y no al resto de su lote 2 (Arganzuela {sg(ZVD[2])}, Retiro {sg(ZVD[3])}, Salamanca {sg(ZVD[4])}). Ahí manda la zona, no el lote. El contrato siguiente de zonas verdes, licitado en 2026, une precisamente los lotes 1 y 2.</p>

<h2>4. El orden de los lotes cambia con los años</h2>
<p>Con la misma medida para 2023-2026 (avisos recibidos de enero a octubre, resolución por fechas, mismos subtipos comparables; media de cada lote ponderada por avisos), el orden de los lotes no es fijo. En zonas verdes, el lote 1 (Centro, Tetuán y Chamberí) pasa de {sg(LA.loc[('zonas_verdes', '1'), 2023], 0)} puntos en 2023 a {sg(LA.loc[('zonas_verdes', '1'), 2026], 0)} en 2026, mientras el lote 4 pasa de {sg(LA.loc[('zonas_verdes', '4'), 2023], 0)} a {sg(LA.loc[('zonas_verdes', '4'), 2026], 0)}, con el mismo contrato todo el periodo. En pavimentos el lote 5 queda por encima los cuatro años ({', '.join(sg(v, 0) for v in LA.loc[('pavimentos', '5')])}). En limpieza el lote 6 queda por debajo los cuatro ({', '.join(sg(v, 0) for v in LA.loc[('limpieza', '6')])}); es el único lote que se separa en ese servicio, y la prueba de fronteras ahí es débil (p = {es(FDc.p_permutacion['limpieza'], 3)}).</p>
<figure class="media"><img src="figuras/f5_evolucion.png" alt="Evolución 2023-2026 de la diferencia con lo normal por distrito, coloreada por lote"><figcaption>Figura 5. Tres servicios cuyo contrato cubre los cuatro años. Fuente: resultados/evolucion_lotes_media.csv.</figcaption></figure>
<p>Que un mismo territorio pase de ir por delante a ir por detrás sin cambiar de vecinos, de renta ni de contrato es compatible con algo propio del lote en cada momento (la gestión o la forma de anotar los cierres); estos datos no permiten distinguirlo.</p>

<h2>5. Lo que estos datos no prueban</h2>
<ul>
<li><strong>No evalúan a ninguna empresa ni a ningún servicio municipal.</strong> En cada lote cambian a la vez la organización del servicio, quién inspecciona, los criterios para anotar el cierre y el estado del arbolado, las aceras o el mobiliario. Una parte de las diferencias puede ser de registro y no de servicio.</li>
<li><strong>Lote y zona no se separan del todo.</strong> Son 21 distritos y los lotes son contiguos. La comparación de fronteras lo acota, no lo elimina (véase Chamartín).</li>
<li><strong>«Resuelto» no es «arreglado».</strong> La documentación del conjunto indica que un aviso se cierra también por cancelación (porque no procede o no es correcto) o por traslado a un organismo externo. El traslado sí se publica (17 casos en 2026); la cancelación, no.</li>
<li><strong>«Sin resolución registrada» no es «sin atender».</strong> Por eso se excluyen los tipos cuyo cierre no consta; la regla es sencilla y discutible, y la lista completa está en resultados/subcategorias_excluidas.csv.</li>
<li>El enlace entre ficheros es por clave compuesta. En 2023-2026 casa el 100 % de los tramitados (resultados/evolucion_enlace.csv). En 2021 y 2022 la hora viene en formato de 12 horas y no se puede enlazar con garantías, por lo que esos años quedan fuera. La documentación dice que el fichero de tramitados recoge avisos resueltos en el periodo aunque entraran antes; en los ficheros de 2023 a 2026 todos los tramitados corresponden a avisos recibidos ese mismo año.</li>
<li>Los distritos de cada lote se han leído en notas y acuerdos municipales, anuncios de contratación (Plataforma de Contratación del Sector Público y Diario Oficial de la Unión Europea) y un informe de la Oficina Nacional de Evaluación (anexo). Los contratos siguientes de zonas verdes (cinco lotes, previsto para el 1 de noviembre de 2026) y de mobiliario (tres lotes, previsto para el 27 de noviembre) cambian el reparto, y no se ha podido confirmar que arrancaran en esas fechas: por eso esos dos servicios se analizan hasta el 31 de octubre. El mapa de la portada sí cuenta todo el año.</li>
</ul>

<h2>6. Para qué sirve</h2>
<p>Para el vecino, saber qué esperar: no tarda lo mismo una farola que una acera, y eso se puede consultar por barrio en la web. Para el Ayuntamiento, un indicador sencillo y reproducible con sus propios datos abiertos: el porcentaje de avisos resueltos en plazo, ajustado por tipo y calculado por lote, permite seguir cada servicio mes a mes y ver pronto cuándo una zona se descuelga. Y dos mejoras de bajo coste para el conjunto de datos: un identificador de aviso común a los dos ficheros y el motivo del cierre (arreglado o cancelado) harían innecesarias casi todas las cautelas de este estudio.</p>

<h2>Glosario</h2>
<dl class="glosario nota">
<dt>Lo normal (esperado).</dt><dd>Porcentaje que tendría un barrio si cada uno de sus avisos se resolviera al ritmo de toda Madrid para ese mismo tipo.</dd>
<dt>Mediana de Kaplan-Meier.</dt><dd>Días que pasan hasta que la mitad de los avisos tiene resolución, contando como abiertos los que aún no la tienen.</dd>
<dt>Parte explicada por el lote (η²).</dt><dd>De 0 a 100 %: cuánto de las diferencias entre distritos desaparece si se agrupan por lote. Con grupos contiguos sale alta casi siempre.</dd>
<dt>Prueba de permutación (p).</dt><dd>Probabilidad de ver una diferencia igual o mayor si las etiquetas «mismo lote» y «distinto lote» se repartieran al azar entre las parejas de distritos. Es orientativa: cada distrito entra en varias parejas y solo hay 21 distritos, así que los valores muy pequeños exageran la seguridad.</dd>
</dl>

<h2>Anexo. Lotes y fuentes</h2>
<p class="nota">El reparto de distritos de los seis contratos se ha leído en la fuente oficial que se cita y coincide con el usado aquí; el de recogida coincide además con la columna «Lote» del inventario de contenedores del portal. No se recogen las adjudicatarias: el estudio compara lotes, no empresas.</p>
<table class="larga"><tr><th style="width:42%">Contrato y vigencia</th><th>Lotes y distritos</th></tr>{ANEXO}</table>
<p class="nota">Fuentes de los lotes: {FUENTES_L}</p>

<h2>Fuentes y reproducción</h2>
<p class="nota">Ayuntamiento de Madrid, Portal de Datos Abiertos (CC BY 4.0): Avisos ciudadanos (212411-0-madrid-avisa, ficheros de recibidos y tramitados de 2023 a 2026, descargados el 20 de diciembre de 2026); Barrios municipales de Madrid (300496-0-barrios-madrid) y Límites administrativos actuales (900012-0-limites-administrativos-mapas); Población por distrito y barrio a 1 de enero (300557-0-poblacion-distrito-barrio); Panel de indicadores de distritos y barrios (300087-0-indicadores-distritos); Callejero oficial (213605-0-callejero-oficial-madrid, para los nombres de las vías en la web). Contenedores de papel-cartón, vidrio, envases, orgánica y restos (300276-0-contenedor-papel-carton-todos, inventario de octubre de 2026): su columna «Lote» confirma el reparto de distritos del contrato de recogida (resultados/contenedores_lotes.json). Evolución de la ciudad con la medida comparable (enero-octubre, 30 días): {', '.join(f"{int(r.anio)}: {es(r.p30)} %" for _, r in evc.iterrows())}. Todo el código (Python) y los ficheros de resultados de los que sale cada cifra están en el repositorio del proyecto, carpetas analisis/ y resultados/.</p>
</body></html>"""

    (EST / "informe.html").write_text(html, encoding="utf-8")
    print("informe.html", len(html))


if __name__ == "__main__":
    main()
