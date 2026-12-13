"""Lectura de prompts/guia_estilo.md: el texto completo (para el Traductor y el
Auditor) y la lista negra de palabras, que además se controla por código.

La guía se escribe aparte. Si todavía no existe, la cadena sigue con las
reglas de redacción de prompts/traducir_ficha.md y con la lista de palabras
valorativas de ingesta/metricas.py, y lo avisa en el log.

Formato esperado de la lista negra dentro de la guía: un encabezado que
contenga "lista negra" y debajo una viñeta por palabra o expresión, por ejemplo

    ## 2. Lista negra de jerga jurídica
    - sustitúyese / sustitúyase → se reemplaza por — aparece en 8 normas
    - **casta**: no usar

Las variantes separadas por " / " antes de la flecha cuentan cada una.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import metricas
from .config import RAIZ_REPO

RUTA = RAIZ_REPO / "prompts" / "guia_estilo.md"

_ENCABEZADO = re.compile(r"^(#{1,6})\s+(.*)$")
_VINETA = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
_CORTE = re.compile(r"\s+(?:→|->|—|–|=)\s+|:\s|\s\(")


def texto(ruta: Path | None = None) -> str | None:
    p = ruta or RUTA
    try:
        return p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def lista_negra_de(guia: str | None) -> list[str]:
    """Palabras de la sección "lista negra" de la guía, normalizadas."""
    if not guia:
        return []
    salida, nivel = [], None
    for linea in guia.splitlines():
        m = _ENCABEZADO.match(linea)
        if m:
            if nivel is not None and len(m.group(1)) <= nivel:
                nivel = None
            if "lista negra" in metricas.normalizar(m.group(2)):
                nivel = len(m.group(1))
            continue
        if nivel is None:
            continue
        v = _VINETA.match(linea)
        if not v:
            continue
        cabeza = _CORTE.split(v.group(1), maxsplit=1)[0]
        for termino in cabeza.split(" / "):  # variantes: "sustitúyese / sustitúyase → ..."
            termino = metricas.normalizar(re.sub(r"[`*_\"“”«»']", "", termino)).strip(" .,;")
            if termino:
                salida.append(termino)
    return sorted(set(salida))


def lista_negra(ruta: Path | None = None) -> list[str]:
    """Lista negra de la guía más las palabras valorativas de siempre."""
    return sorted(set(lista_negra_de(texto(ruta))) | set(metricas.PALABRAS_VALORATIVAS))


def encontrar(texto_ficha: str, terminos: list[str]) -> list[str]:
    """Términos de la lista que aparecen como palabra o expresión completa."""
    t = " " + " ".join(re.findall(r"[a-z0-9ñ]+", metricas.normalizar(texto_ficha))) + " "
    return sorted({x for x in terminos
                   if f" {' '.join(re.findall(r'[a-z0-9ñ]+', x))} " in t})
