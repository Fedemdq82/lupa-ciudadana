"""Filtro de publicaciones sin interés público, antes de la IA.

Buena parte del Boletín Oficial es administrativa o de forma: nombramientos,
renuncias, prórrogas de cargos, correcciones de errores, edictos y trámites
de un particular. No le cambian nada a nadie y llenan la app de ruido.

Este módulo decide, sin IA y con reglas públicas (config/filtro.yaml), qué
hacer con cada norma de un boletín:

1. Reglas fijas. Se busca la parte que "manda" (lo que sigue a RESUELVE:,
   DECRETA:, etc., o el Artículo 1°) y se mira con qué frase empieza.
   "Desígnase..." se descarta; "Establécese...", "Fíjase...", "Derógase..."
   pasan siempre. El rubro del boletín también cuenta: las leyes pasan
   siempre y los edictos se descartan.
2. Puntaje de impacto. Para lo que quedó en duda, se cuenta cuántos de cinco
   grupos aparecen: plata, impuestos, precios, derechos y servicios. Con 0
   se archiva; con 1 o más va a la IA, que tiene la última palabra.
3. Archivo, no basura. Lo descartado no se borra: el item queda en estado
   "archivado" con el motivo y la regla, y se agrega una línea a
   datos/archivo/<AAAA-MM>.csv para que cualquiera lo audite.

Los proyectos de ley (Diputados, Senado, Legislatura) no pasan por acá: son
iniciativas, no actos administrativos.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from functools import cache
from pathlib import Path

import yaml

from . import almacen, config

ESTADO_ARCHIVADO = "archivado"
LARGO_DISPOSITIVA = 6000   # cuánto de la parte que manda se mira para el puntaje
LARGO_RESUMEN = 160
MINIMO_TEXTO = 300   # con menos texto que esto no se puede juzgar por reglas

# Fórmulas con las que empieza la parte que manda ("EL MINISTRO ... RESUELVE:").
RE_FORMULA = re.compile(
    r"\b(resuelve|resuelven|resolvio|ha resuelto|han resuelto|ha dispuesto|decreta|dispone|disponen|acuerda|acuerdan|acordaron|"
    r"ordena|sanciona(?: con fuerza de)?\s*(?:ley|ordenanza)|ley|ordenanza)\s*:", re.IGNORECASE)
RE_ARTICULO_1 = re.compile(r"\bart(?:[ií]culo|\.)\s*1\s*(?:[°º]|o\b)?\s*[\.\-–—:]*\s*", re.IGNORECASE)
# Lo que va antes del texto del primer artículo: "ARTÍCULO 1°.-", "Art. 1º:",
# "1.-", "1 -", "1º.", "I." (también con errores de tipeo como "ARTÍTULO").
RE_ENCABEZADO_ART = re.compile(
    r"^[\s\-–—\.:,°º]*(?:art\w*\.?\s*(?:n[°º]\s*)?)?(?:\d+|[ivx]+(?=[\s\.\-–—:]))?"
    r"\s*(?:[°º]|o\b)?[\s\-–—\.:,°º]*", re.IGNORECASE)
RE_CONSIDERANDO = re.compile(r"\bconsiderando\b", re.IGNORECASE)


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin tildes y con espacios simples, para comparar reglas."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class Reglas:
    rubros_pasan: list[str]
    rubros_descartar: dict[str, str]
    descartar: list[tuple[re.Pattern, str, str]]
    pasa: list[tuple[re.Pattern, str, str]]
    rescate: list[str]
    impacto: dict[str, re.Pattern]
    puntaje_minimo_duda: int
    categorias_archivar: list[str]


def _compilar(d: dict) -> list[tuple[re.Pattern, str, str]]:
    # Anclado al comienzo: la regla mira con qué frase EMPIEZA el texto.
    return [(re.compile(rf"^(?:{normalizar(p)})"), motivo, p) for p, motivo in (d or {}).items()]


@cache
def reglas(ruta: Path | None = None) -> Reglas:
    ruta = ruta or config.RAIZ_REPO / "config" / "filtro.yaml"
    d = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    return Reglas(
        rubros_pasan=[normalizar(r) for r in d.get("rubros_pasan_siempre") or []],
        rubros_descartar={normalizar(k): v for k, v in (d.get("rubros_descartar") or {}).items()},
        descartar=_compilar(d.get("descartar")),
        pasa=_compilar(d.get("pasa")),
        rescate=[normalizar(p) for p in d.get("rescate") or []],
        impacto={k: re.compile(normalizar(v)) for k, v in (d.get("impacto") or {}).items()},
        puntaje_minimo_duda=int(d.get("puntaje_minimo_duda", 1)),
        categorias_archivar=list(d.get("categorias_archivar") or []),
    )


# ------------------------------------------------------------ lectura

def parte_dispositiva(texto: str | None) -> str:
    """Lo que la norma efectivamente manda, sin VISTO ni CONSIDERANDO.
    Devuelve "" si no encuentra dónde empieza."""
    t = texto or ""
    desde = 0
    m = RE_CONSIDERANDO.search(t)
    if m:
        desde = m.end()
    f = RE_FORMULA.search(t, desde)
    if f:
        resto = t[f.end():]
        return RE_ENCABEZADO_ART.sub("", resto, count=1).strip()
    a = RE_ARTICULO_1.search(t, desde)
    if a:
        return RE_ENCABEZADO_ART.sub("", t[a.end():], count=1).strip()
    return ""


def sumario_descriptivo(r: dict) -> str:
    """Del sumario del Boletín nacional ("DECTO-2026-1444-APN-PTE - Desígnase
    Subsecretaria...") queda solo la parte que describe el acto."""
    s = r.get("sumario_oficial") or ""
    return s.split(" - ", 1)[1].strip() if " - " in s else ""


def _rubro(r: dict) -> str:
    return normalizar((r.get("extra") or {}).get("rubro"))


def _una_linea(texto: str) -> str:
    t = re.sub(r"\s+", " ", texto or "").strip()
    # Corta en el primer punto que cierra una oración, no en "Sr." o "Dr.".
    corte = re.search(r"(?:[^\W\d_]{4}|\))(\.)\s", t[:LARGO_RESUMEN + 40])
    if corte and corte.start(1) < LARGO_RESUMEN:
        return t[:corte.start(1) + 1]
    return t if len(t) <= LARGO_RESUMEN else t[:LARGO_RESUMEN - 1].rstrip() + "…"


def resumen(r: dict, dispositiva: str | None = None) -> str:
    """Una línea que dice qué hace la publicación, con sus propias palabras."""
    d = dispositiva if dispositiva is not None else parte_dispositiva(r.get("texto"))
    base = d or sumario_descriptivo(r) or r.get("sumario_oficial") or r.get("titulo") or ""
    quien = r.get("norma") or r.get("titulo") or ""
    org = f" ({r['organismo']})" if r.get("organismo") else ""
    return f"{quien}{org}: {_una_linea(base)}"


# ------------------------------------------------------------ decisión

@dataclass
class Decision:
    decision: str                 # "descartar" | "pasa" | "duda"
    motivo: str
    regla: str | None = None      # la frase o rubro que decidió, para auditar
    puntaje: int = 0
    senales: list[str] = field(default_factory=list)
    resumen: str = ""

    def dict(self) -> dict:
        return asdict(self)


def puntaje_impacto(texto: str, rg: Reglas | None = None) -> tuple[int, list[str]]:
    rg = rg or reglas()
    t = normalizar(texto)
    senales = [g for g, rx in rg.impacto.items() if rx.search(t)]
    return len(senales), senales


def _primera(candidatos: list[str], lista) -> tuple[str, str] | None:
    for c in candidatos:
        for rx, motivo, patron in lista:
            if c and rx.search(c):
                return motivo, patron
    return None


def aplica(r: dict) -> bool:
    """Solo normas ya publicadas de un boletín (no proyectos, no consultas)."""
    return r.get("tipo") == "norma_vigente" and str(r.get("fuente", "")).startswith("boletin")


def evaluar(r: dict, rg: Reglas | None = None) -> Decision:
    rg = rg or reglas()
    dispositiva = parte_dispositiva(r.get("texto"))
    disp_n = normalizar(dispositiva[:LARGO_DISPOSITIVA])
    candidatos = [normalizar(dispositiva[:400]), normalizar(sumario_descriptivo(r)),
                  normalizar(r.get("titulo"))]
    # Para el puntaje: lo que manda; si no se encontró (avisos, edictos), el
    # comienzo del texto junto con el sumario y el título.
    base_puntaje = disp_n or " ".join(candidatos[1:] + [normalizar(r.get("sumario_oficial")),
                                                       normalizar((r.get("texto") or "")[:LARGO_DISPOSITIVA])])
    puntaje, senales = puntaje_impacto(base_puntaje, rg)
    linea = resumen(r, dispositiva)

    def dec(decision, motivo, regla=None):
        return Decision(decision, motivo, regla, puntaje, senales, linea)

    rubro = _rubro(r)
    # El conector marca es_dnu si el texto menciona un DNU, y una resolución
    # puede citarlo en el VISTO: solo cuenta en decretos.
    es_dnu = bool((r.get("extra") or {}).get("es_dnu")) and rubro.startswith("decreto")
    if es_dnu or rubro in rg.rubros_pasan:
        return dec("pasa", "Ley o DNU: pasa siempre", "decreto de necesidad y urgencia" if es_dnu
                   else f"rubro: {rubro}")

    # Manda el primer texto que dice algo: la parte dispositiva, después el
    # sumario y por último el título.
    motivo_desc = None
    # En cada texto se prueban primero las reglas de descarte, que son más
    # específicas ("Modifícase el organigrama" no es "Modifícase la ley").
    for c in candidatos:
        motivo_desc = _primera([c], rg.descartar)
        if motivo_desc:
            break
        hit = _primera([c], rg.pasa)
        if hit:
            return dec("pasa", hit[0], hit[1])
    if not motivo_desc:
        motivo_desc = next(((m, f"rubro: {k}") for k, m in rg.rubros_descartar.items()
                            if rubro.startswith(k)), None)
    rescatada = next((p for p in rg.rescate if p in base_puntaje), None)
    if motivo_desc:
        if rescatada:
            return dec("duda", f"{motivo_desc[0]}, pero menciona \"{rescatada}\": no se descarta por regla",
                       motivo_desc[1])
        return dec("descartar", motivo_desc[0], motivo_desc[1])

    if not dispositiva and len(normalizar(r.get("texto"))) < MINIMO_TEXTO:
        return dec("duda", "Sin texto para leer: la decide la IA con el título")
    if puntaje < rg.puntaje_minimo_duda:
        return dec("descartar", "Sin señales de impacto (no toca plata, impuestos, precios, "
                   "derechos ni servicios)", "puntaje de impacto")
    return dec("duda", f"La decide la IA (puntaje de impacto {puntaje}: {', '.join(senales)})")


# ------------------------------------------------------------ archivo

COLUMNAS = ["fecha", "fuente", "norma", "organismo", "resumen", "motivo", "regla", "decidio", "url", "id"]


def ruta_archivo(fecha: str | None) -> Path:
    return almacen.RAIZ / "archivo" / f"{(fecha or 'sin-fecha')[:7]}.csv"


def archivar(r: dict, motivo: str, regla: str | None, decidio: str, linea: str | None = None) -> dict:
    """Pasa el item a "archivado" (no se borra) y suma una línea al CSV del mes."""
    linea = linea or resumen(r)
    almacen.actualizar(r, estado=ESTADO_ARCHIVADO, archivo={
        "motivo": motivo, "regla": regla, "decidio": decidio, "resumen": linea, "fecha": almacen.ahora()})
    p = ruta_archivo(r.get("fecha"))
    p.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not p.exists()
    with p.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        w.writerow({"fecha": r.get("fecha"), "fuente": r.get("fuente"), "norma": r.get("norma"),
                    "organismo": r.get("organismo"), "resumen": linea, "motivo": motivo,
                    "regla": regla, "decidio": decidio, "url": r.get("url"), "id": r.get("id")})
    return r


def filtrar(items: list[dict]) -> list[dict]:
    """Aplica las reglas a los items nuevos. Archiva los descartados, anota la
    decisión en los demás y devuelve los que siguen a la IA."""
    rg = reglas()
    siguen = []
    for r in items:
        if not aplica(r):
            siguen.append(r)
            continue
        d = evaluar(r, rg)
        if d.decision == "descartar":
            archivar(r, d.motivo, d.regla, "reglas", d.resumen)
            continue
        almacen.actualizar(r, filtro=d.dict())
        siguen.append(r)
    return siguen


def archivar_si_administrativo(r: dict, clasificacion: dict) -> bool:
    """Después de la IA: si la vio administrativa o ceremonial, se archiva con
    el motivo que dio la IA. Solo para normas de boletín (ver aplica)."""
    if not aplica(r) or clasificacion.get("categoria") not in reglas().categorias_archivar:
        return False
    if (r.get("filtro") or {}).get("decision") == "pasa":
        return False  # las reglas dijeron que cambia algo: queda para revisión humana
    archivar(r, f"La IA la clasificó como {clasificacion['categoria']}: "
             f"{clasificacion.get('motivo_importancia', '')}".strip(), "clasificación con IA", "ia")
    return True


# ------------------------------------------------------------ informe

def informe(items: list[dict]) -> dict:
    """Cuántas se descartarían, pasarían o quedarían en duda, sin tocar nada."""
    from collections import Counter
    rg = reglas()
    por_fuente: dict[str, Counter] = {}
    motivos: dict[str, Counter] = {}
    for r in items:
        if not aplica(r):
            continue
        d = evaluar(r, rg)
        por_fuente.setdefault(r["fuente"], Counter())[d.decision] += 1
        clave = d.motivo if d.decision != "duda" else "En duda: la decide la IA"
        motivos.setdefault(r["fuente"], Counter())[(d.decision, clave)] += 1
    return {"por_fuente": por_fuente, "motivos": motivos}


def imprimir_informe(inf: dict) -> None:
    for fuente, c in inf["por_fuente"].items():
        total = sum(c.values())
        print(f"\n{fuente}: {total} publicaciones")
        for dec in ("descartar", "pasa", "duda"):
            print(f"  {dec:10} {c[dec]:5}  {100 * c[dec] / total:5.1f}%")
        print("  Detalle:")
        for (dec, motivo), n in inf["motivos"][fuente].most_common():
            print(f"    {n:5}  {dec:10} {motivo}")
