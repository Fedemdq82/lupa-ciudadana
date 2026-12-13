"""Validación determinística de fichas, sin IA.

Corre justo después del Paso 2 (Traductor) y antes del Paso 3 (Auditor). Es
Python puro (solo biblioteca estándar): no llama a ningún modelo, así que es
gratis, instantánea y cualquiera puede repetir el resultado.

Revisa dos cosas:

1. Lista negra: que no aparezca ningún término de la jerga prohibida que define
   ``prompts/guia_estilo.md`` (sección cuyo título contiene "Lista negra").
2. Legibilidad en español: longitud promedio de oración e índice de
   Flesch-Szigriszt (IFSZ), con la escala INFLESZ (Barrio-Cantalejo, 2008):

       IFSZ = 206,835 − 62,3 × (sílabas / palabras) − (palabras / oraciones)

       < 40 muy difícil · 40-55 algo difícil · 55-65 normal
       65-80 bastante fácil · > 80 muy fácil

Si la ficha no pasa, el resultado trae un ``feedback()`` en castellano para
pasarle al Traductor en el reintento. ``traducir_validado`` arma ese circuito
con un tope de reintentos (1 por defecto, igual que el freno de costo del
pipeline). Si después del reintento sigue sin pasar, la ficha va a revisión
manual y no hace falta pagar el Auditor.

Uso manual:  python -m guardian.validacion ficha.md [otra.json ...]
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

RAIZ = Path(__file__).resolve().parent.parent
GUIA_ESTILO = RAIZ / "prompts" / "guia_estilo.md"


# ------------------------------------------------------------------ umbrales

@dataclass(frozen=True)
class Umbrales:
    # La guía pide oraciones de menos de 18 palabras.
    max_palabras_por_oracion: float = 18.0
    # 55 es el piso de "normal" en la escala INFLESZ.
    min_flesch_szigriszt: float = 55.0
    # Oraciones que se listan en el feedback como "a partir": más de esto.
    oracion_larga: int = 18
    # Con menos palabras el índice no es confiable: se informa pero no rechaza.
    min_palabras_para_indice: int = 30


# ------------------------------------------------------------ normalización

def normalizar(t: str) -> str:
    """Minúsculas y sin tildes, para comparar términos ("Derógase" = "derogase")."""
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


def _limpiar_celda(t: str) -> str:
    t = re.sub(r"[*_`]+", "", t)
    t = t.strip().strip("\"'«»“”‘’").strip()
    return t


# ---------------------------------------------------------- lista negra

RE_TITULO = re.compile(r"^(#{1,6})\s+(.*)$")
RE_FLECHA = re.compile(r"\s*(?:→|->|=>|⇒)\s*")
RE_GUION = re.compile(r"\s*(?:—|–|:)\s*")
RE_NOTA = re.compile(r"\s+[—–]\s+.*$")  # "→ reemplazo — aparece en 8 normas"
RE_SEPARADOR_TABLA = re.compile(r"^\|?\s*:?-{2,}")


def _variantes(celda: str) -> list[str]:
    """'sustitúyase / sustitúyese' -> dos términos. Saca aclaraciones entre paréntesis."""
    celda = re.sub(r"\([^)]*\)", "", celda)
    out = []
    for parte in re.split(r"\s*[/;,]\s*", celda):
        parte = _limpiar_celda(parte)
        if parte and any(c.isalpha() for c in parte):
            out.append(parte)
    return out


def parsear_lista_negra(markdown: str) -> dict[str, str | None]:
    """Términos prohibidos -> reemplazo sugerido (o None si no lo dice).

    Busca la sección cuyo título contiene "lista negra" y lee hasta el próximo
    título del mismo nivel o superior. Entiende tablas markdown (término en la
    primera columna, reemplazo en la segunda) y viñetas del tipo
    ``- término → reemplazo`` / ``- término: reemplazo`` / ``- término``.
    """
    lineas = markdown.splitlines()
    inicio, nivel = None, 0
    for i, linea in enumerate(lineas):
        m = RE_TITULO.match(linea.strip())
        if m and "lista negra" in normalizar(m.group(2)):
            inicio, nivel = i + 1, len(m.group(1))
            break
    if inicio is None:
        return {}

    terminos: dict[str, str | None] = {}
    encabezado_visto = False
    for linea in lineas[inicio:]:
        s = linea.strip()
        m = RE_TITULO.match(s)
        if m and len(m.group(1)) <= nivel:
            break
        if not s or m:
            continue
        if s.startswith("|"):
            if RE_SEPARADOR_TABLA.match(s.replace(" ", "")):
                encabezado_visto = True
                continue
            celdas = [c.strip() for c in s.strip("|").split("|")]
            if not encabezado_visto:
                # Primera fila antes del separador: es el encabezado de la tabla.
                continue
            prohibido = celdas[0] if celdas else ""
            reemplazo = _limpiar_celda(celdas[1]) if len(celdas) > 1 else ""
        elif re.match(r"^([-*+]|\d+[.)])\s+", s):
            encabezado_visto = False
            cuerpo = re.sub(r"^([-*+]|\d+[.)])\s+", "", s)
            partes = RE_FLECHA.split(cuerpo, maxsplit=1)
            if len(partes) == 1:
                partes = RE_GUION.split(cuerpo, maxsplit=1)
            prohibido = partes[0]
            reemplazo = _limpiar_celda(RE_NOTA.sub("", partes[1])) if len(partes) > 1 else ""
        else:
            continue
        for t in _variantes(prohibido):
            terminos.setdefault(t, reemplazo or None)
    return terminos


def cargar_lista_negra(ruta: Path | str | None = None) -> dict[str, str | None]:
    """Lee la lista negra de la guía de estilo. Si el archivo no existe devuelve {}
    (la validación lo informa como aviso en vez de romper el pipeline)."""
    p = Path(ruta) if ruta else GUIA_ESTILO
    if not p.exists():
        return {}
    return parsear_lista_negra(p.read_text(encoding="utf-8"))


def _patron(termino: str) -> re.Pattern:
    palabras = normalizar(termino).split(" ")
    cuerpo = r"\s+".join(re.escape(p) for p in palabras)
    if len(palabras) == 1 and palabras[0].isalpha():
        cuerpo += r"(?:s|es)?"  # "inciso" también atrapa "incisos"
    return re.compile(rf"(?<![\w]){cuerpo}(?![\w])")


def buscar_prohibidas(texto: str, lista_negra: dict[str, str | None]) -> list[dict]:
    """Cada término de la lista que aparece, con su reemplazo y cuántas veces."""
    plano = normalizar(texto)
    hallados = []
    for termino, reemplazo in lista_negra.items():
        n = len(_patron(termino).findall(plano))
        if n:
            hallados.append({"termino": termino, "reemplazo": reemplazo, "apariciones": n})
    return hallados


# ------------------------------------------------------------ legibilidad

ABREVIATURAS = {
    "art", "arts", "inc", "incs", "dr", "dra", "sr", "sra", "srta", "ing", "lic",
    "prof", "nro", "num", "n", "pag", "pags", "cap", "dec", "res", "disp", "exp",
    "expte", "ej", "etc", "aprox", "av", "gral", "mun", "prov", "nac", "sec",
    "s.a", "s.r.l", "ee.uu", "a.c", "d.c", "ley", "vs", "cf", "cfr", "op", "cit",
}

RE_PALABRA = re.compile(r"[a-záéíóúüñ]+", re.IGNORECASE)


def limpiar_markdown(texto: str) -> str:
    """Saca lo que no es prosa: notas al pie, enlaces, marcas, URLs.
    Los títulos y viñetas cuentan como oraciones aparte."""
    t = re.sub(r"\[\^[^\]]*\]", "", texto)                 # [^1]
    t = re.sub(r"⟦.*?⟧", "", t, flags=re.DOTALL)           # citas en línea del motor
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)        # [texto](url)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[*_`>#|]+", " ", t)
    return t


def dividir_oraciones(texto: str) -> list[str]:
    """Oraciones del texto. Corta en . ! ? … y en saltos de línea (títulos,
    viñetas), sin cortar en abreviaturas como "art." o en "1.500"."""
    oraciones = []
    for bloque in re.split(r"\n+", limpiar_markdown(texto)):
        bloque = re.sub(r"^\s*([-*+•]|\d+[.)])\s+", "", bloque).strip()
        if not bloque:
            continue
        actual, pos = [], 0
        for m in re.finditer(r"[.!?…]+(?=\s|$)", bloque):
            trozo = bloque[pos:m.end()]
            previa = re.findall(r"([\w.]+)[.]+$", trozo)
            if m.group().startswith(".") and len(m.group()) == 1 and previa:
                if normalizar(previa[0]).rstrip(".") in ABREVIATURAS:
                    actual.append(trozo)
                    pos = m.end()
                    continue
            actual.append(trozo)
            oraciones.append("".join(actual).strip())
            actual, pos = [], m.end()
        resto = "".join(actual) + bloque[pos:]
        if resto.strip():
            oraciones.append(resto.strip())
    return [o for o in oraciones if RE_PALABRA.search(o)]


def palabras(texto: str) -> list[str]:
    return RE_PALABRA.findall(texto)


FUERTES = set("aeoáéóíú")   # í y ú con tilde rompen el diptongo (hiato)
VOCALES = FUERTES | set("iuü")


def contar_silabas(palabra: str) -> int:
    """Sílabas de una palabra en español, contando núcleos vocálicos.

    Dos vocales fuertes seguidas (a, e, o, o débil con tilde) van en sílabas
    distintas; débil + cualquiera forman diptongo o triptongo. La "y" es vocal
    al final de la palabra ("hoy", "ley") o sola."""
    p = palabra.lower()
    if p == "y":
        return 1
    if p.endswith("y"):
        p = p[:-1] + "i"
    n, previa = 0, ""
    for c in p:
        if c in VOCALES:
            if not previa or (previa in FUERTES and c in FUERTES):
                n += 1
            previa = c
        else:
            previa = ""
    return max(n, 1)


def escala_inflesz(indice: float) -> str:
    if indice < 40:
        return "muy difícil"
    if indice < 55:
        return "algo difícil"
    if indice < 65:
        return "normal"
    if indice <= 80:
        return "bastante fácil"
    return "muy fácil"


def legibilidad(texto: str, umbrales: Umbrales | None = None) -> dict:
    u = umbrales or Umbrales()
    oraciones = dividir_oraciones(texto)
    lista = palabras(" ".join(oraciones))
    n_or, n_pal = len(oraciones), len(lista)
    n_sil = sum(contar_silabas(p) for p in lista)
    if not n_or or not n_pal:
        return {"oraciones": 0, "palabras": 0, "silabas": 0, "promedio_palabras_oracion": 0.0,
                "silabas_por_palabra": 0.0, "flesch_szigriszt": None, "escala": None,
                "oraciones_largas": []}
    promedio = n_pal / n_or
    indice = 206.835 - 62.3 * (n_sil / n_pal) - promedio
    largas = [o for o in oraciones if len(palabras(o)) > u.oracion_larga]
    return {
        "oraciones": n_or,
        "palabras": n_pal,
        "silabas": n_sil,
        "promedio_palabras_oracion": round(promedio, 1),
        "silabas_por_palabra": round(n_sil / n_pal, 2),
        "flesch_szigriszt": round(indice, 1),
        "escala": escala_inflesz(indice),
        "oraciones_largas": largas,
    }


# ------------------------------------------------------------- la ficha

# Claves que no son prosa para el vecino. Se comparan por partes del nombre
# ("cita_ids" -> {"cita", "ids"}), así "medidas" no cae por contener "id".
CLAVES_IGNORADAS = {"url", "urls", "id", "ids", "cita", "citas", "cita_ids", "fuente", "fuentes",
                    "sha", "sha256", "hash", "modelo", "prompt", "fecha", "estado", "metricas"}
# Secciones que se leen aparte: las preguntas son fragmentos (falsean el promedio
# de oración) y los puntos de revisión experta no van dirigidos al vecino.
SECCIONES_APARTE = {"preguntas", "preguntas_descartadas", "puntos_revision_experta"}


def _clave_ignorada(clave: str) -> bool:
    k = normalizar(clave).replace(" ", "_")
    return k in SECCIONES_APARTE or bool(set(k.split("_")) & CLAVES_IGNORADAS)


def texto_de_ficha(ficha: Any) -> str:
    """Junta el texto legible de la ficha, venga como venga del Traductor:
    str, dict (con 'bloques' del formato actual o campos sueltos), lista o
    modelo pydantic. Ignora claves que no son prosa (urls, ids, citas)."""
    if ficha is None:
        return ""
    if isinstance(ficha, str):
        return ficha
    if hasattr(ficha, "model_dump"):
        return texto_de_ficha(ficha.model_dump())
    if isinstance(ficha, dict):
        if isinstance(ficha.get("bloques"), list):
            return "".join(b.get("texto", "") for b in ficha["bloques"] if isinstance(b, dict))
        partes = []
        for clave, valor in ficha.items():
            if _clave_ignorada(str(clave)):
                continue
            t = texto_de_ficha(valor)
            if t.strip():
                partes.append(t.strip())
        return "\n".join(partes)
    if isinstance(ficha, (list, tuple)):
        return "\n".join(t for t in (texto_de_ficha(x).strip() for x in ficha) if t)
    return ""


@dataclass
class ResultadoValidacion:
    aprobado: bool
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    prohibidas: list[dict] = field(default_factory=list)
    legibilidad: dict = field(default_factory=dict)

    def dict(self) -> dict:
        return asdict(self)

    def feedback(self) -> str:
        """Indicaciones concretas para el Traductor en el reintento."""
        if self.aprobado:
            return ""
        lineas = ["La ficha no pasó la validación automática. Corregí esto y mantené el contenido:"]
        for p in self.prohibidas:
            r = f" Usá en su lugar: «{p['reemplazo']}»." if p.get("reemplazo") else " Decilo en lenguaje común."
            lineas.append(f"- No uses «{p['termino']}» (aparece {p['apariciones']} vez/veces).{r}")
        lg = self.legibilidad
        if any(e.startswith("Legibilidad") or e.startswith("Oraciones") for e in self.errores):
            lineas.append(
                f"- Simplificá la redacción: promedio de {lg.get('promedio_palabras_oracion')} palabras "
                f"por oración e índice Flesch-Szigriszt {lg.get('flesch_szigriszt')} "
                f"({lg.get('escala')}). Usá oraciones cortas, voz activa y palabras de uso diario.")
            for o in lg.get("oraciones_largas", [])[:5]:
                lineas.append(f"  · Partí esta oración en dos o más: «{o}»")
        return "\n".join(lineas)


def validar_ficha(ficha: Any, lista_negra: dict[str, str | None] | None = None,
                  umbrales: Umbrales | None = None) -> ResultadoValidacion:
    """Valida la salida del Traductor. Sin lista_negra la lee de la guía de estilo."""
    u = umbrales or Umbrales()
    texto = texto_de_ficha(ficha)
    errores, avisos = [], []

    if lista_negra is None:
        lista_negra = cargar_lista_negra()
    if not lista_negra:
        avisos.append("No se encontró la lista negra en prompts/guia_estilo.md: no se revisó la jerga.")

    if not texto.strip():
        return ResultadoValidacion(False, ["La ficha está vacía."], avisos)

    prohibidas = buscar_prohibidas(texto, lista_negra)
    if prohibidas:
        errores.append("Lista negra: " + ", ".join(f"«{p['termino']}»" for p in prohibidas))

    lg = legibilidad(texto, u)
    if lg["promedio_palabras_oracion"] > u.max_palabras_por_oracion:
        errores.append(f"Oraciones largas: {lg['promedio_palabras_oracion']} palabras en promedio "
                       f"(máximo {u.max_palabras_por_oracion:g}).")
    if lg["palabras"] < u.min_palabras_para_indice:
        avisos.append(f"Texto corto ({lg['palabras']} palabras): el índice Flesch-Szigriszt es orientativo.")
    elif lg["flesch_szigriszt"] is not None and lg["flesch_szigriszt"] < u.min_flesch_szigriszt:
        errores.append(f"Legibilidad baja: Flesch-Szigriszt {lg['flesch_szigriszt']} ({lg['escala']}), "
                       f"mínimo {u.min_flesch_szigriszt:g}.")

    return ResultadoValidacion(not errores, errores, avisos, prohibidas, lg)


# ----------------------------------------------------- punto de enganche

def traducir_validado(traducir: Callable[[str | None], Any], *, reintentos: int = 1,
                      lista_negra: dict[str, str | None] | None = None,
                      umbrales: Umbrales | None = None) -> tuple[Any, ResultadoValidacion, int]:
    """Llama al Traductor, valida y, si no pasa, reintenta con el feedback.

    ``traducir(feedback)`` recibe None la primera vez y el texto de
    ``ResultadoValidacion.feedback()`` en los reintentos. Devuelve
    (ficha, resultado, reintentos_usados). Si ``resultado.aprobado`` es False
    la ficha va a revisión manual y no conviene pasarla al Auditor."""
    if lista_negra is None:
        lista_negra = cargar_lista_negra()
    feedback = None
    usados = 0
    while True:
        ficha = traducir(feedback)
        resultado = validar_ficha(ficha, lista_negra, umbrales)
        if resultado.aprobado or usados >= reintentos:
            return ficha, resultado, usados
        feedback = resultado.feedback()
        usados += 1


# ------------------------------------------------------------------ CLI

def main(argv: list[str] | None = None) -> int:
    rutas = argv if argv is not None else sys.argv[1:]
    if not rutas:
        print(__doc__.strip().splitlines()[-1])
        return 2
    lista_negra = cargar_lista_negra()
    peor = 0
    for r in rutas:
        p = Path(r)
        contenido = p.read_text(encoding="utf-8")
        ficha = json.loads(contenido) if p.suffix == ".json" else contenido
        res = validar_ficha(ficha, lista_negra)
        lg = res.legibilidad
        print(f"{p.name}: {'APROBADA' if res.aprobado else 'RECHAZADA'} · "
              f"{lg.get('promedio_palabras_oracion')} pal/oración · "
              f"IFSZ {lg.get('flesch_szigriszt')} ({lg.get('escala')})")
        for e in res.errores:
            print(f"  ✗ {e}")
        for a in res.avisos:
            print(f"  · {a}")
        peor = peor or (0 if res.aprobado else 1)
    return peor


if __name__ == "__main__":
    raise SystemExit(main())
