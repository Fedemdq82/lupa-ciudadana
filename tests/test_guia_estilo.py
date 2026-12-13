"""La guía de estilo (prompts/guia_estilo.md) cumple sus propias reglas.

Los ejemplos dorados son la vara para el redactor y el auditor: si un cambio
en la guía mete una oración larga, un término de la lista negra o una cita que
no está en el documento oficial, esta prueba falla.
"""
import json
import re
import unicodedata
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
GUIA = RAIZ / "prompts" / "guia_estilo.md"
MAX_PALABRAS = 17
SECCIONES_FIJAS = ["Qué cambia", "A quién afecta", "Un ejemplo concreto"]


def _normalizar(texto):
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"\s+", " ", sin_acentos.lower()).strip()


def _espacios(texto):
    return re.sub(r"\s+", " ", texto).strip()


def _texto():
    return GUIA.read_text(encoding="utf-8")


def lista_negra():
    """Devuelve [(variantes, reemplazo)] de la sección "Lista negra"."""
    entradas, adentro = [], False
    for linea in _texto().splitlines():
        if linea.startswith("#"):
            adentro = "lista negra" in linea.lower()
            continue
        if adentro and linea.startswith("- "):
            termino, _, resto = linea[2:].partition(" → ")
            reemplazo = resto.split(" — ")[0].strip()
            variantes = [v.strip() for v in termino.split(" / ") if v.strip()]
            entradas.append((variantes, reemplazo))
    return entradas


def ejemplos():
    """Cada ejemplo dorado: fuente, fragmentos crudos, ficha y citas."""
    bloques = re.split(r"^### Ejemplo \d+\.", _texto(), flags=re.M)[1:]
    salida = []
    for bloque in bloques:
        fuente = re.search(r"Fuente: `([^`]+)`", bloque).group(1)
        crudo = re.search(r"```text\n(.*?)```", bloque, flags=re.S).group(1)
        ficha = re.search(r"<!-- ficha:inicio -->(.*?)<!-- ficha:fin -->", bloque, flags=re.S).group(1)
        respaldo = bloque.split("<!-- ficha:fin -->", 1)[1]
        citas = dict(re.findall(r'^- \[(\d+)\] "(.*)"$', respaldo, flags=re.M))
        salida.append({"fuente": fuente, "crudo": crudo, "ficha": ficha, "citas": citas})
    return salida


def oraciones(ficha):
    """Oraciones de la ficha, sin títulos. Cada viñeta y cada párrafo se parte en oraciones."""
    unidades, parrafo = [], []
    for linea in ficha.splitlines() + [""]:
        limpia = linea.strip()
        es_vineta = bool(re.match(r"^[-*] ", limpia)) and not limpia.startswith("**")
        if not limpia or limpia.startswith("#") or es_vineta:
            if parrafo:
                unidades.append(" ".join(parrafo))
                parrafo = []
            if es_vineta:
                unidades.append(limpia[2:])
            continue
        parrafo.append(limpia)
    salida = []
    for unidad in unidades:
        unidad = re.sub(r"\[\d+\]", "", unidad).replace("**", "").strip("* ")
        salida += [o for o in re.split(r"(?<=[.!?])\s+", unidad) if o.strip()]
    return salida


def palabras(oracion):
    return [t for t in oracion.split() if re.search(r"\w", t)]


def texto_fuente(ruta):
    archivo = RAIZ / ruta
    if not archivo.exists():
        pytest.skip(f"{ruta} ya no está en datos/")
    return _espacios(json.loads(archivo.read_text(encoding="utf-8"))["texto"])


def test_lista_negra_tiene_al_menos_25_terminos_con_reemplazo():
    entradas = lista_negra()
    assert len(entradas) >= 25
    for variantes, reemplazo in entradas:
        assert variantes and reemplazo, variantes
        for v in variantes:
            assert not re.search(r"[`:()]", v), f"término con formato que rompe el parser: {v}"


def test_hay_tres_ejemplos_dorados():
    assert len(ejemplos()) == 3


@pytest.mark.parametrize("n", range(3))
def test_ficha_tiene_las_secciones_fijas_en_orden(n):
    titulos = re.findall(r"^## (.+)$", ejemplos()[n]["ficha"], flags=re.M)
    posiciones = [titulos.index(s) for s in SECCIONES_FIJAS]
    assert posiciones == sorted(posiciones)


@pytest.mark.parametrize("n", range(3))
def test_oraciones_de_menos_de_18_palabras(n):
    largas = [o for o in oraciones(ejemplos()[n]["ficha"]) if len(palabras(o)) > MAX_PALABRAS]
    assert not largas, "\n".join(f"{len(palabras(o))}: {o}" for o in largas)


@pytest.mark.parametrize("n", range(3))
def test_ficha_sin_terminos_de_la_lista_negra(n):
    ficha = _normalizar(ejemplos()[n]["ficha"])
    encontrados = [
        v
        for variantes, _ in lista_negra()
        for v in variantes
        if re.search(r"(?<!\w)" + re.escape(_normalizar(v)) + r"(?!\w)", ficha)
    ]
    assert not encontrados


@pytest.mark.parametrize("n", range(3))
def test_cada_marca_de_cita_tiene_respaldo(n):
    ejemplo = ejemplos()[n]
    usadas = set(re.findall(r"\[(\d+)\]", ejemplo["ficha"]))
    assert usadas == set(ejemplo["citas"])


@pytest.mark.parametrize("n", range(3))
def test_citas_y_texto_crudo_son_literales(n):
    ejemplo = ejemplos()[n]
    fuente = texto_fuente(ejemplo["fuente"])
    fragmentos = [f for f in ejemplo["crudo"].split("[…]") if f.strip()]
    for fragmento in list(ejemplo["citas"].values()) + fragmentos:
        assert _espacios(fragmento) in fuente, fragmento[:80]
