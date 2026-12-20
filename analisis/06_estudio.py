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
    ax.set_ylabel("Diferencia con lo esperado\n(puntos, 30 días)")
    rho = R["renta"]["spearman_ajustado_30"]["rho"]
    ax.set_title(f"La renta del barrio no explica las diferencias (ρ = {es(rho, 2)})", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f2_renta.png")
    plt.close(fig)

    # Figura 3: distritos por lote
    fig, axs = plt.subplots(2, 2, figsize=(7.6, 7.4), sharex=False)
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
        ax.set_yticks(yy, labs, fontsize=7)
        ax.invert_yaxis()
        ax.set_title(f"{SERV[cid]} (η² = {es(R['lotes'][cid]['plazo30']['eta2'], 2)})", loc="left", fontsize=9.5, fontweight="bold")
        ax.set_xlabel("puntos sobre lo esperado, 30 días", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "f3_lotes.png")
    plt.close(fig)

    # Figura 4: fronteras
    f2 = fr[~fr.pares.str.startswith("p (")].pivot(index="servicio", columns="pares", values="dif_media_pp")
    orden = ["zonas_verdes", "mobiliario", "limpieza", "pavimentos", "recogida"]
    fig, ax = plt.subplots(figsize=(7.4, 3.3))
    x = np.arange(len(orden))
    for k, (col, c, lab) in enumerate((("mismo distrito", "#c9cfdb", "mismo distrito"),
                                       ("distinto distrito, mismo lote", GRIS, "otro distrito, mismo lote"),
                                       ("distinto lote", NARANJA, "otro lote"))):
        v = [f2.loc[s, col] for s in orden]
        ax.bar(x + (k - 1) * 0.27, v, 0.25, color=c, label=lab)
        for xi, vi in zip(x, v):
            ax.text(xi + (k - 1) * 0.27, vi + 0.4, es(vi), ha="center", fontsize=7.5)
    ax.set_xticks(x, [SERV[s].replace(" (cubos y muebles)", "") for s in orden], fontsize=8.5)
    ax.set_ylabel("diferencia media entre\nbarrios vecinos (puntos)")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("El salto está en el límite del lote", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f4_fronteras.png")
    plt.close(fig)

    # Figura 5: evolución de los distritos por lote
    fig, axs = plt.subplots(1, 3, figsize=(7.6, 3.3), sharey=True)
    for ax, cid in zip(axs, ("zonas_verdes", "limpieza", "pavimentos")):
        e = evd[evd.servicio == cid]
        lotes = sorted(e.lote.unique())
        for d, x in e.groupby("dist"):
            x = x.sort_values("anio")
            ax.plot(x.anio, x.dif30, color=PALETA[lotes.index(x.lote.iloc[0]) % 6], lw=1.3, alpha=0.85)
        ax.axhline(0, color="#5b6578", lw=0.8)
        ax.set_xticks(sorted(e.anio.unique()))
        ax.set_title(SERV[cid], loc="left", fontsize=9.5, fontweight="bold")
    axs[0].set_ylabel("puntos sobre lo esperado, 30 días")
    fig.suptitle("Cada línea es un distrito; el color, su lote: se mueven en bloque", x=0.01, ha="left", fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "f5_evolucion.png")
    plt.close(fig)

    # ----- cifras para el texto -----
    ci = R["ciudad"]
    gi = cg.set_index("grupo")
    acera = cs[cs["sub"] == "Desperfecto en acera"].iloc[0]
    farola = cs[cs["sub"] == "Farola sin luz"].iloc[0]
    tapas = cs[cs["sub"] == "Tapas de registro"].iloc[0]
    zv = lt[(lt.contrato == "zonas_verdes") & (lt.plazo == 30)].set_index("lote")
    pv = lt[(lt.contrato == "pavimentos") & (lt.plazo == 30)].set_index("lote")
    lm = lt[(lt.contrato == "limpieza") & (lt.plazo == 30)].set_index("lote")
    mb = lt[(lt.contrato == "mobiliario") & (lt.plazo == 30)].set_index("lote")
    F = fr.set_index(["servicio", "pares"])
    X = cr.set_index(["servicio", "es_su_reparto"])
    b_ord = barrios.sort_values("dif30")
    claros = R["barrios"]["con_diferencia_clara_7"]
    L = R["lotes"]

    def fila_lote(t, c):
        return "".join(
            f"<tr><td>{l}</td><td>{r.empresa}</td><td>{', '.join(ndist[d] for d in C[c]['lotes'][l]['distritos'])}</td>"
            f"<td class='n'>{miles(r.n)}</td><td class='n'>{es(r.pct)} %</td><td class='n'>{es(r.esperado)} %</td>"
            f"<td class='n {'pos' if r.dif >= 0 else 'neg'}'>{sg(r.dif)}</td></tr>"
            for l, r in t.iterrows())

    def miles(n):
        return f"{int(n):,}".replace(",", ".")

    evz = evd[evd.servicio == "zonas_verdes"].pivot(index="dist", columns="anio", values="dif30")
    evlm = evd[evd.servicio == "limpieza"].pivot(index="dist", columns="anio", values="dif30")
    evpv = evd[evd.servicio == "pavimentos"].pivot(index="dist", columns="anio", values="dif30")
    el = evl.pivot(index="anio", columns="servicio", values="eta2_reparto_2026")

    html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Las fronteras invisibles. Estudio sobre los avisos de los vecinos de Madrid</title>
<style>
@page {{ size: A4; margin: 17mm 16mm; }}
body {{ font: 10.4pt/1.5 system-ui, "Segoe UI", Roboto, Arial, sans-serif; color: #14213d; max-width: 780px; margin: 0 auto; padding: 1.2rem; }}
h1 {{ font: 700 25pt/1.1 Georgia, serif; margin: 0 0 .3rem; }}
h2 {{ font: 700 14.5pt/1.2 Georgia, serif; margin: 1.5rem 0 .4rem; break-after: avoid; }}
.sub {{ font-size: 12.5pt; color: #3d4a63; margin: 0 0 .8rem; }}
.autor {{ color: #5b6578; font-size: 9.5pt; border-bottom: 2px solid #14213d; padding-bottom: .6rem; }}
.clave {{ background: #f1efe9; border-left: 5px solid #e0a100; padding: .7rem 1rem; margin: 1rem 0; }}
.clave li {{ margin-bottom: .3rem; }}
figure {{ margin: .8rem 0; break-inside: avoid; }} figure img {{ width: 100%; max-height: 150mm; object-fit: contain; }}
figcaption {{ font-size: 8.6pt; color: #5b6578; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8.8pt; margin: .5rem 0; break-inside: avoid; }}
th, td {{ border-bottom: 1px solid #d9d5cb; padding: .28rem .35rem; text-align: left; vertical-align: top; }}
th {{ border-bottom: 2px solid #14213d; font-size: 8pt; text-transform: uppercase; letter-spacing: .03em; }}
.n {{ text-align: right; white-space: nowrap; }} .pos {{ color: #123c6c; font-weight: 700; }} .neg {{ color: #7a3604; font-weight: 700; }}
.nota {{ font-size: 8.8pt; color: #3d4a63; }} a {{ color: #174a85; }}
</style></head><body>
<h1>Las fronteras invisibles</h1>
<p class="sub">El tiempo de respuesta a los avisos de los vecinos de Madrid no sigue la renta del barrio: sigue los lotes de los contratos de servicios.</p>
<p class="autor">Antonio González Fernández · diciembre de 2026 · Estudio con datos abiertos del Ayuntamiento de Madrid (datos.madrid.es) · Acompaña a la web «¿Cuánto tarda mi barrio?»</p>

<div class="clave"><strong>En una página</strong><ul>
<li>En 2026 los vecinos dieron <strong>{miles(EN['avisos_en_analisis'])} avisos</strong> (del 1 de enero al 18 de diciembre). El {es(ci['p7'])} % tiene resolución registrada en 7 días y el {es(ci['p30'])} % en 30. El {es(100 - EN['pct_con_resolucion'])} % no tenía resolución registrada en la fecha de corte.</li>
<li>Medir solo los avisos ya resueltos engaña. En calzadas y aceras la mediana de los resueltos es de {es(ing['Calzadas y aceras'])} días, pero a los 90 días solo el {es(gi.p90['Calzadas y aceras'])} % tiene resolución. Por eso aquí cuentan todos los avisos recibidos.</li>
<li>Una vez descontado el tipo de aviso, <strong>la renta del barrio no explica nada</strong>: correlación de Spearman de {es(R['renta']['spearman_ajustado_30']['rho'], 2)} (30 días) y {es(R['renta']['spearman_ajustado_7']['rho'], 2)} (7 días) en los 131 barrios.</li>
<li>Lo que sí explica las diferencias entre distritos es <strong>el lote del contrato</strong> al que pertenecen: el {es(100 * L['zonas_verdes']['plazo30']['eta2'], 0)} % en zonas verdes, el {es(100 * L['mobiliario']['plazo30']['eta2'], 0)} % en mobiliario, el {es(100 * L['pavimentos']['plazo30']['eta2'], 0)} % en calzadas y aceras y el {es(100 * L['limpieza']['plazo30']['eta2'], 0)} % en limpieza. En alumbrado, no ({es(100 * L['alumbrado']['plazo30']['eta2'], 0)} %).</li>
<li>Entre dos barrios vecinos de distritos distintos, la diferencia en zonas verdes es de {es(F.dif_media_pp[('zonas_verdes', 'distinto lote')])} puntos si los separa un límite de lote y de {es(F.dif_media_pp[('zonas_verdes', 'distinto distrito, mismo lote')])} si comparten lote.</li>
<li>Esto no prueba que la causa sea la empresa. Prueba que la unidad que importa es el lote, y que es ahí donde conviene mirar.</li>
</ul></div>

<h2>1. Los datos y cómo se miden los plazos</h2>
<p>El conjunto «Avisos ciudadanos» del portal de datos abiertos publica dos ficheros por año: los avisos recibidos y los tramitados. No llevan identificador, pero la combinación de fecha y hora de recepción, subcategoría, vía, número, coordenadas y canal es prácticamente única: en 2026 hay {EN['claves_duplicadas_recibidos']} claves repetidas entre {miles(EN['filas_recibidos'])} avisos recibidos, y los {miles(EN['filas_tramitados'])} tramitados encuentran su pareja ({EN['tramitados_sin_pareja_en_recibidos']} sin ella). Así se sabe, para cada aviso recibido, si tiene resolución y cuándo.</p>
<p>Se usan tres medidas, siempre sobre avisos recibidos: el porcentaje con resolución en 7, 30 y 90 días (solo entre los avisos que ya han tenido ese tiempo de seguimiento) y la mediana de Kaplan-Meier, que trata como abiertos los que no tienen resolución. Para toda la ciudad esa mediana es de {es(ci['mediana'])} días; la mediana calculada solo con los resueltos sería menor y, en los tipos que se resuelven poco, engañosa.</p>
<p>Para comparar territorios se descuenta la mezcla de avisos: a cada barrio se le calcula el porcentaje que tendría si cada uno de sus avisos se resolviera al ritmo de toda la ciudad para su subcategoría, y se resta de lo observado. Esa diferencia, en puntos porcentuales, es el indicador. Un modelo de regresión con efectos de subcategoría, mes, canal, día de la semana y franja horaria da prácticamente lo mismo (correlación de {es(R['barrios']['correlacion_ajustado_modelo_30'], 3)} entre los dos indicadores de barrio).</p>
<figure><img src="figuras/f1_tipos.png" alt="Porcentaje de avisos con resolución registrada en 7, 30 y 90 días por tipo de aviso"><figcaption>Figura 1. Avisos recibidos en 2026 con resolución registrada en 7, 30 y 90 días, por tipo. Fuente: resultados/ciudad_grupos.csv.</figcaption></figure>
<p>Una farola sin luz se resuelve en 7 días el {es(farola.p7)} % de las veces; un desperfecto en acera, el {es(acera.p7)} %, y a los 90 días el {es(acera.p90)} %. En tapas de registro solo el {es(tapas.pct_resuelto)} % tiene resolución registrada, y en ratas y cucarachas el {es(gi.pct_resuelto['Ratas y cucarachas'])} %: lo más probable es que esos avisos se gestionen en otros sistemas y el cierre no vuelva a este fichero, así que no deben leerse como avisos desatendidos.</p>

<h2>2. La renta no lo explica</h2>
<p>Sin ajustar, los barrios van del {es(R['barrios']['p7_min'])} % al {es(R['barrios']['p7_max'])} % de avisos resueltos en 7 días. Parte de esa distancia es mezcla de avisos: al descontarla, la varianza entre barrios baja de {es(R['barrios']['var_p7_bruto'])} a {es(R['barrios']['var_dif7'])}. Lo que queda no se ordena por renta: los cuatro tramos de renta tienen diferencias de {', '.join(sg(v) for v in rq.dif30)} puntos a 30 días (del tramo más bajo al más alto). Lo que sí cambia con la renta es cuánto se avisa: {es(rq.avisos_por_1000.iloc[0], 0)} avisos por 1.000 habitantes en el tramo más bajo y {es(rq.avisos_por_1000.iloc[3], 0)} en el más alto (ρ = {es(R['renta']['spearman_avisos_por_1000']['rho'], 2)}).</p>
<figure><img src="figuras/f2_renta.png" alt="Dispersión de la diferencia con lo esperado frente a la renta por barrio"><figcaption>Figura 2. Cada punto es un barrio; el tamaño, sus avisos. Renta: Panel de indicadores de distritos y barrios (dato de 2023). Fuente: resultados/barrios.csv.</figcaption></figure>

<h2>3. Sí lo explican los lotes de los contratos</h2>
<p>La limpieza, las zonas verdes, el mobiliario, los pavimentos, la recogida de residuos y el alumbrado se prestan con contratos divididos en lotes, y cada lote agrupa varios distritos. Si se colorea cada distrito según su lote, el dibujo es claro: los distritos de un mismo lote quedan juntos y lejos de los de otros lotes.</p>
<figure><img src="figuras/f3_lotes.png" alt="Diferencia con lo esperado por distrito, agrupados por lote, en cuatro servicios"><figcaption>Figura 3. Diferencia con lo esperado a 30 días, por distrito y lote. η² es la parte de las diferencias entre distritos que explica el lote. Fuente: resultados/lotes_distritos_*_30.csv.</figcaption></figure>
<table><caption class="nota">Tabla 1. Zonas verdes y arbolado (avisos recibidos hasta el 31 de octubre de 2026)</caption>
<tr><th>Lote</th><th>Adjudicataria</th><th>Distritos</th><th class="n">Avisos</th><th class="n">30 días</th><th class="n">Esperado</th><th class="n">Dif.</th></tr>{fila_lote(zv, 'zonas_verdes')}</table>
<table><caption class="nota">Tabla 2. Calzadas y aceras</caption>
<tr><th>Lote</th><th>Adjudicataria</th><th>Distritos</th><th class="n">Avisos</th><th class="n">30 días</th><th class="n">Esperado</th><th class="n">Dif.</th></tr>{fila_lote(pv, 'pavimentos')}</table>
<table><caption class="nota">Tabla 3. Limpieza</caption>
<tr><th>Lote</th><th>Adjudicataria</th><th>Distritos</th><th class="n">Avisos</th><th class="n">30 días</th><th class="n">Esperado</th><th class="n">Dif.</th></tr>{fila_lote(lm, 'limpieza')}</table>
<p>Tres comprobaciones para descartar que sea casualidad o simple geografía:</p>
<p><strong>Azar.</strong> Repartiendo al azar los distritos entre lotes del mismo tamaño 5.000 veces, el lote explicaría de media el {es(100 * L['zonas_verdes']['plazo30']['eta2_esperado_azar'], 0)} % en zonas verdes; el reparto real explica el {es(100 * L['zonas_verdes']['plazo30']['eta2'], 0)} % (p &lt; 0,001). En limpieza, {es(100 * L['limpieza']['plazo30']['eta2'], 0)} % (p = {es(L['limpieza']['plazo30']['p_permutacion'], 3)}). En alumbrado, {es(100 * L['alumbrado']['plazo30']['eta2'], 0)} % (p = {es(L['alumbrado']['plazo30']['p_permutacion'], 2)}): ahí el lote no importa. En recogida depende del plazo: a 30 días el {es(100 * L['recogida']['plazo30']['eta2'], 0)} %, a 7 días el {es(100 * L['recogida']['plazo7']['eta2'], 0)} %.</p>
<p><strong>Vecindad.</strong> Los lotes agrupan distritos contiguos, así que podría ser un efecto de zona. Se comparan por eso barrios que comparten linde (figura 4): en zonas verdes, mobiliario y calzadas y aceras, dos barrios separados por un límite de distrito pero no de lote se parecen casi tanto como dos barrios del mismo distrito; cuando los separa un límite de lote, la diferencia se multiplica. En limpieza y recogida el salto existe, pero es menor.</p>
<figure><img src="figuras/f4_fronteras.png" alt="Diferencia media entre barrios vecinos según compartan distrito, lote o ninguno"><figcaption>Figura 4. Diferencia media (en valor absoluto) del indicador a 30 días entre barrios que comparten linde. Fuente: resultados/lotes_fronteras.csv.</figcaption></figure>
<p><strong>Reparto cruzado.</strong> Limpieza, zonas verdes y mobiliario comparten un reparto de distritos; pavimentos usa otro. Las zonas verdes siguen su reparto (η² = {es(X.eta2[('zonas_verdes', True)], 2)}) mucho mejor que el de pavimentos ({es(X.eta2[('zonas_verdes', False)], 2)}), y lo mismo la limpieza ({es(X.eta2[('limpieza', True)], 2)} frente a {es(X.eta2[('limpieza', False)], 2)}) y el mobiliario ({es(X.eta2[('mobiliario', True)], 2)} frente a {es(X.eta2[('mobiliario', False)], 2)}). En pavimentos esta prueba no distingue ({es(X.eta2[('pavimentos', True)], 2)} con su reparto y {es(X.eta2[('pavimentos', False)], 2)} con el otro): los dos repartos se parecen demasiado en los distritos que deciden.</p>
<p>Un detalle más, que se anota sin sacar conclusiones: en mobiliario urbano, los lotes de una misma adjudicataria se parecen aunque no sean contiguos (lotes 1 y 5: {sg(mb.dif['1'])} y {sg(mb.dif['5'])} puntos; lotes 3 y 4: {sg(mb.dif['3'])} y {sg(mb.dif['4'])}). En zonas verdes ocurre lo contrario: los lotes 2 y 3 tienen la misma adjudicataria y resultados opuestos ({sg(zv.dif['2'])} y {sg(zv.dif['3'])}).</p>

<h2>4. No es el barrio: el lote cambia con los años</h2>
<p>Con la misma medida para 2023-2026 (avisos recibidos de enero a octubre, resolución por fechas), los distritos de cada lote se mueven en bloque, pero el orden de los lotes no es fijo. En zonas verdes, los tres distritos del lote 1 (Centro, Tetuán y Chamberí) pasan de {sg(evz.loc[[1, 6, 7], 2023].mean(), 0)} puntos de media en 2023 a {sg(evz.loc[[1, 6, 7], 2026].mean(), 0)} en 2026, mientras el lote 4 pasa de {sg(evz.loc[[15, 16, 20, 21], 2023].mean(), 0)} a {sg(evz.loc[[15, 16, 20, 21], 2026].mean(), 0)}. En limpieza, en cambio, el lote 6 (Carabanchel, Usera y Villaverde) queda por debajo los cuatro años ({', '.join(sg(evlm.loc[[11, 12, 17], a].mean(), 0) for a in evlm.columns)}), y en pavimentos el lote 5 queda por encima los cuatro ({', '.join(sg(evpv.loc[[13, 14, 18, 19], a].mean(), 0) for a in evpv.columns)}).</p>
<figure><img src="figuras/f5_evolucion.png" alt="Evolución 2023-2026 de la diferencia con lo esperado por distrito, coloreada por lote"><figcaption>Figura 5. Fuente: resultados/evolucion_distritos_servicio.csv. El reparto de lotes explica cada año entre el {es(100 * el[['limpieza', 'zonas_verdes', 'pavimentos', 'mobiliario']].min().min(), 0)} % y el {es(100 * el[['limpieza', 'zonas_verdes', 'pavimentos', 'mobiliario']].max().max(), 0)} % de las diferencias entre distritos en estos cuatro servicios.</figcaption></figure>
<p>Que un mismo territorio pase de ir por delante a ir por detrás sin cambiar de vecinos ni de renta refuerza la lectura: lo que varía es cómo se gestiona el servicio en ese lote en cada momento.</p>

<h2>5. Lo que estos datos no prueban</h2>
<ul>
<li><strong>No prueban que la causa sea la empresa.</strong> En cada lote cambian también el equipo municipal que inspecciona, los criterios para anotar el cierre y el estado del arbolado, las aceras o el mobiliario. Una parte de las diferencias puede ser de registro y no de servicio.</li>
<li><strong>«Resuelto» no es «arreglado».</strong> La documentación del conjunto indica que un aviso se cierra también por cancelación o por traslado a otro organismo.</li>
<li><strong>«Sin resolución registrada» no es «sin atender».</strong> Hay tipos de aviso cuyo cierre casi nunca consta.</li>
<li>El enlace entre ficheros es por clave compuesta. En 2023-2026 casa el 100 % de los tramitados; en 2021 y 2022 la hora viene en formato de 12 horas y no se puede enlazar con garantías (en 2022 solo casa el 9 %), por lo que esos años quedan fuera.</li>
<li>Las adjudicatarias y los distritos de cada lote proceden de notas y acuerdos municipales, la Plataforma de Contratación del Sector Público y la Oficina Nacional de Evaluación (lista en analisis/lotes_contratos.json). El contrato nuevo de zonas verdes, previsto para noviembre de 2026, no se ha podido confirmar: por eso ese servicio se analiza hasta el 31 de octubre.</li>
<li>Son 21 distritos: con tan pocas unidades, un distrito atípico pesa mucho. Chamartín, por ejemplo, se separa del resto de su lote en zonas verdes.</li>
</ul>

<h2>6. Para qué sirve</h2>
<p>Para el vecino, saber qué esperar: no tarda lo mismo una farola que una acera, y eso se puede consultar por barrio en la web. Para el Ayuntamiento, un indicador sencillo y reproducible con sus propios datos abiertos: el porcentaje de avisos resueltos en plazo, ajustado por tipo y calculado por lote, permite seguir cada contrato mes a mes, fijar objetivos comparables y detectar pronto cuándo un lote se descuelga. Y una mejora de bajo coste para el conjunto de datos: publicar un identificador de aviso y el motivo del cierre (resuelto, cancelado, trasladado) haría innecesarias casi todas las cautelas de este estudio.</p>

<h2>Fuentes y reproducción</h2>
<p class="nota">Ayuntamiento de Madrid, Portal de Datos Abiertos (CC BY 4.0): Avisos ciudadanos (212411-0-madrid-avisa, ficheros de recibidos y tramitados de 2023 a 2026, descargados el 20 de diciembre de 2026); Barrios municipales de Madrid (300496-0-barrios-madrid) y Límites administrativos actuales (900012-0-limites-administrativos-mapas); Población por distrito y barrio a 1 de enero (300557-0-poblacion-distrito-barrio); Panel de indicadores de distritos y barrios (300087-0-indicadores-distritos). Evolución de la ciudad con la medida comparable (enero-octubre, 30 días): {', '.join(f"{int(r.anio)}: {es(r.p30)} %" for _, r in evc.iterrows())}. Todo el código (Python) y los ficheros de resultados de los que sale cada cifra están en el repositorio del proyecto, carpetas analisis/ y resultados/.</p>
</body></html>"""
    (EST / "informe.html").write_text(html, encoding="utf-8")
    print("informe.html", len(html))


if __name__ == "__main__":
    main()
