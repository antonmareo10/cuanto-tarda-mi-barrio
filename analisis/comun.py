"""Rutas y utilidades comunes del análisis."""
from __future__ import annotations

import os
import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
# Los datos crudos (más de 1 GB) viven fuera del repositorio.
CRUDOS = Path(os.environ.get("CTMB_CRUDOS", r"C:\Users\anton\nosync\cuanto-tarda-mi-barrio\crudos"))
TRABAJO = Path(os.environ.get("CTMB_TRABAJO", r"C:\Users\anton\nosync\cuanto-tarda-mi-barrio\trabajo"))
RESULTADOS = RAIZ / "resultados"
WEB_DATOS = RAIZ / "web" / "datos"

ANIO = 2026

# Grupos de categorías (nivel 1) con nombre estable. El Ayuntamiento renombró
# varias categorías en mayo de 2026; se agrupan por identificador.
GRUPOS_N1 = {
    0: "Cubos y contenedores",
    8: "Limpieza",
    13: "Papeleras",
    18: "Retirada de muebles y enseres",
    25: "Zonas verdes y arbolado",
    34: "Fuentes",
    35: "Peticiones de nuevos elementos",
    36: "Peticiones de nuevos elementos",
    39: "Calzadas y aceras",
    40: "Peticiones de nuevos elementos",
    45: "Peticiones de nuevos elementos",
    48: "Alumbrado público",
    49: "Peticiones de nuevos elementos",
    52: "Peticiones de nuevos elementos",
    55: "Mobiliario y elementos urbanos",
    56: "Peticiones de nuevos elementos",
    62: "Áreas infantiles y de mayores",
    63: "Peticiones de nuevos elementos",
    64: "Peticiones de nuevos elementos",
    67: "Vehículos abandonados",
    68: "Señales y semáforos",
    70: "Peticiones de nuevos elementos",
    72: "Peticiones de nuevos elementos",
    74: "Otros",
    75: None,  # pruebas y categorías desactivadas: se excluyen
    83: "Aparcamiento regulado (SER)",
    105: "Vehículos abandonados",
    107: "Otros",
    180: "Ratas y cucarachas",
    181: "Ratas y cucarachas",
    185: "Otros",
}


def sin_tildes(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def clave(s: str) -> str:
    """Clave de comparación: minúsculas, sin tildes, espacios simples."""
    return " ".join(sin_tildes(s).lower().replace("-", " ").split())


def lee_csv(ruta: Path, **kw) -> pd.DataFrame:
    """Lee un CSV del portal (separador «;»); prueba UTF-8 y luego Latin-1."""
    try:
        d = pd.read_csv(ruta, sep=";", encoding="utf-8-sig", dtype=str, **kw)
    except UnicodeDecodeError:
        d = pd.read_csv(ruta, sep=";", encoding="latin-1", dtype=str, **kw)
    d.columns = [
        c.replace("FECHA_DE_RESOLUCION", "FECHA_RESOLUCION").replace("HORA_DE_RESOLUCION", "HORA_RESOLUCION")
        for c in d.columns
    ]
    return d
