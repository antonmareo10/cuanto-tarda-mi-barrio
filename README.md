# ¿Cuánto tarda mi barrio?

**Web:** https://cuanto-tarda-mi-barrio.vercel.app · **Vídeo (2 min 25 s):** https://cuanto-tarda-mi-barrio.vercel.app/video/video_demo.mp4

Pon tu calle o tu barrio y mira cuánto se tarda en resolver cada tipo de aviso de los vecinos de Madrid (limpieza, aceras, farolas, arbolado…), comparado con el resto de la ciudad. Hecho con datos abiertos del Ayuntamiento de Madrid.

- **Web** (`web/`): estática, sin servidor, sin dependencias, sin cookies ni rastreadores. Buscador de calles y barrios, ficha por barrio y distrito, mapa de los 131 barrios, ranking, evolución y método.
- **Estudio** (`estudio/informe.pdf`): «Las fronteras invisibles». El tiempo de respuesta no se ordena por la renta del barrio; en zonas verdes, mobiliario urbano y calzadas cambia al cruzar el límite de un lote de contrato.
- **Análisis** (`analisis/`) y **resultados** (`resultados/`): cada cifra de la web y del estudio sale de un fichero de `resultados/`.

## Vídeo

[![Vídeo de demostración (2 min 25 s, sin sonido)](web/video/video_demo_poster.png)](https://cuanto-tarda-mi-barrio.vercel.app/video/video_demo.mp4)

`web/video/video_demo.mp4`: 2 minutos y 25 segundos, 1920 × 1080, sin locución, con rótulos en pantalla. Enseña el buscador y la ficha de un barrio, el mapa de zonas verdes con los límites de los lotes, la tabla de barrios con su margen de error y el método. Se rehace con `python video/hacer_video.py --url cuanto-tarda-mi-barrio.vercel.app` (necesita Playwright, Pillow, NumPy y ffmpeg).

## Verla en local

```
cd web
python -m http.server 8765
```

y abrir http://127.0.0.1:8765/

## Datos (datos.madrid.es, CC BY 4.0)

| Conjunto | Uso |
|---|---|
| Avisos ciudadanos (212411-0-madrid-avisa), recibidos y tramitados 2023-2026 | Plazos de resolución |
| Barrios municipales de Madrid (300496-0-barrios-madrid) y Límites administrativos actuales (900012-0-limites-administrativos-mapas) | Nombres y mapa |
| Población por distrito y barrio a 1 de enero (300557-0-poblacion-distrito-barrio) | Avisos por habitante |
| Panel de indicadores de distritos y barrios (300087-0-indicadores-distritos) | Renta por barrio |
| Callejero oficial del Ayuntamiento de Madrid (213605-0-callejero-oficial-madrid), viales vigentes | Nombre oficial de las vías del buscador |
| Contenedores de papel-cartón, vidrio, envases, orgánica y restos (300276-0-contenedor-papel-carton-todos), inventario de octubre de 2026 | Su columna «Lote» confirma el reparto de distritos del contrato de recogida |

Los lotes de los contratos (qué distritos agrupa cada lote) están en `analisis/lotes_contratos.json`, con la fuente oficial donde se ha leído cada reparto. No se recogen las adjudicatarias: se comparan lotes, no empresas.

## Rehacer el análisis

Los ficheros crudos (más de 1 GB) no están en el repositorio. Se descargan del portal y se guardan en la carpeta que indique la variable `CTMB_CRUDOS` con estos nombres: `rAAAA.csv` (recibidos) y `tAAAA.csv` (tramitados) para 2023-2026, `barrios_topo.json`, `barrios.csv`, `poblacion.csv`, `panel_acumulado.csv`, `viales.csv` (viales vigentes del callejero) y `contenedores.csv` (inventario de contenedores). El portal limita las descargas seguidas: de una en una y con pausas.

```
pip install -r requirements.txt
cd analisis
python 00_referencia.py           # barrios, población, renta y mapa
python 01_prepara_2026.py         # enlaza recibidos y tramitados
python 02_analisis_2026.py        # ciudad, barrios, distritos, renta y lotes
python 03_lotes_comprobaciones.py # fronteras, placebos, peso de cada lote y estabilidad
python 04_evolucion.py            # 2023-2026
python 05_exporta_web.py          # JSON de la web
python 06_estudio.py              # informe
python 07_pdf.py                  # PDF del informe
python 08_contenedores.py         # lotes de recogida según el inventario de contenedores
```

## Pruebas

`python pruebas/prueba_web.py http://127.0.0.1:8765/` recorre la web en Chromium, Firefox y WebKit a 390 y 1280 px: consola sin errores, ninguna petición externa, sin desbordamiento horizontal, buscador con teclado, mapa, ranking, enlaces directos y accesibilidad con axe-core.

## Método, en corto

- Se cuentan todos los avisos **recibidos**, tengan o no resolución. Medir solo los resueltos engaña.
- Medidas: % con resolución en 7, 30 y 90 días (entre avisos con ese seguimiento) y mediana de Kaplan-Meier.
- Quedan fuera de las comparaciones los tipos de aviso cuyo cierre no se anota de forma fiable (lista y regla en `resultados/subcategorias_excluidas.csv`).
- Comparación entre barrios descontando la mezcla de avisos (estandarización indirecta por subcategoría), con intervalo del 95 % y un umbral de estabilidad entre semestres.
- Lotes de contratos: se comparan barrios vecinos a un lado y otro de un límite de lote, por parejas de distritos. No se evalúa a ninguna empresa.
- «Resuelto» no siempre es «arreglado» (también se cierra por cancelación o traslado) y «sin resolución registrada» no siempre es «sin atender».

Código con licencia MIT. Datos: Ayuntamiento de Madrid (CC BY 4.0). Autor: Antonio González Fernández.
