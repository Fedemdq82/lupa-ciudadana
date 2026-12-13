"""Paso previo opcional al Extractor: traer el texto vigente de lo que se modifica.

Muchas normas son cortas y solo dicen "Sustitúyese el artículo 5° de la Ley
N° 24.240 por el siguiente: ...". Sin el texto anterior, quien la lee (persona
o modelo) no puede saber qué cambia. Este paso:

1. Decide si vale la pena buscar: el texto menciona modificaciones explícitas
   ("modifícase", "sustitúyese", "derógase", "incorpórase"...) o es corto.
2. Detecta con expresiones regulares el artículo (e inciso) y la norma citada.
3. Busca el texto actualizado de esa norma en fuentes oficiales (InfoLEG, que
   hoy se publica en argentina.gob.ar/normativa) y recorta el artículo.
4. Devuelve una lista `texto_anterior` para que el Extractor compare
   "antes vs. ahora".

Manejo de errores estricto: nada de este módulo puede frenar la ingesta. Si
la búsqueda falla, da timeout, el sitio rechaza la conexión o el artículo no
aparece, la referencia queda con `texto_vigente=None` y un `motivo`, y el
pipeline sigue igual que si este paso no existiera. La función pública
`preparar()` nunca lanza excepciones.

Interfaz para el Extractor (paso 1):
    entradas = texto_anterior.preparar(registro, texto)   # list[dict], quizá vacía
    bloque = texto_anterior.como_contexto(entradas)       # str o None, para el prompt

El texto anterior es solo contexto de comparación: no es la norma nueva y no
se debe citar como si lo fuera.
"""
from __future__ import annotations

import re
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Callable, Iterable, Protocol

import requests
from bs4 import BeautifulSoup

from . import almacen, config, http
from .modelo import slug

# ------------------------------------------------------------------ config

POR_DEFECTO = {
    "activo": True,
    "max_caracteres_corto": 3000,      # debajo de esto se buscan también citas sueltas
    "timeout_segundos": 10,            # por pedido HTTP
    "tiempo_total_segundos": 30,       # tope para todas las búsquedas de una norma
    "max_referencias": 5,              # artículos distintos a buscar por norma
    "max_caracteres_articulo": 4000,   # recorte del texto vigente de cada artículo
}


def ajustes() -> dict:
    try:
        propios = (config.ingesta() or {}).get("texto_anterior") or {}
    except Exception:  # noqa: BLE001 - sin config se usan los valores por defecto
        propios = {}
    return {**POR_DEFECTO, **propios}


# --------------------------------------------------------------- detección

def _sin_tildes(t: str) -> str:
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c))


# Verbos con que las normas argentinas modifican otras. Se buscan sin tildes y
# sin distinguir mayúsculas: "Modifícase", "SUSTITÚYESE", "derógase", etc.
VERBOS = {
    "modifica": r"(?:modific(?:ase|anse)|modifiqu(?:ese|ense))",
    "sustituye": r"sustitu(?:yese|yase|yense|yanse)",
    "reemplaza": r"(?:reemplaz(?:ase|anse)|reemplac(?:ese|ense))",
    "deroga": r"(?:derog(?:ase|anse)|derogu(?:ese|ense)|dej(?:ase|ese|anse|ense)\s+sin\s+efecto)",
    "incorpora": r"incorpor(?:ase|ese|anse|ense)",
    "agrega": r"(?:agreg(?:ase|anse)|agregu(?:ese|ense))",
}
RE_VERBO = re.compile(r"\b(" + "|".join(VERBOS.values()) + r")\b", re.IGNORECASE)

_NUM_ART = r"(\d+)\s*(?:°|º|o\b|\.)?\s*(bis|ter|quater|quinquies)?"
RE_ARTICULOS = re.compile(
    r"\b(?:art(?:iculos?|s?\.))\s*(?:n(?:°|º|o\.?|ro\.?|\.)\s*)?"
    + _NUM_ART
    + r"((?:\s*(?:,|y|e)\s*" + r"\d+\s*(?:°|º|o\b|\.)?\s*(?:bis|ter|quater|quinquies)?)*)",
    re.IGNORECASE,
)
RE_INCISO = re.compile(r"\binc(?:iso|\.)\s*([a-z]{1,2}|\d{1,2})\s*\)?", re.IGNORECASE)

TIPOS_NORMA = r"(ley|decreto[- ]ley|decreto|dnu|resolucion|decision administrativa)"
RE_NORMA = re.compile(
    r"\b(?:de\s+la|del|de)\s+" + TIPOS_NORMA
    + r"\s*(?:n(?:°|º|o\.?|ro\.?|\.|umero)\s*)?(\d{1,3}(?:\.\d{3})+|\d+)(?:\s*/\s*(\d{2,4}))?",
    re.IGNORECASE,
)

# Códigos y leyes que se citan por su nombre y no por su número.
ALIAS = {
    r"codigo civil y comercial(?: de la nacion)?": ("Ley", "26994"),
    r"codigo penal(?: de la nacion)?": ("Ley", "11179"),
    r"ley de contrato de trabajo": ("Ley", "20744"),
    r"ley de defensa del consumidor": ("Ley", "24240"),
    r"ley de procedimientos? administrativos?": ("Ley", "19549"),
    r"ley general de sociedades": ("Ley", "19550"),
}
RE_ALIAS = re.compile(r"\b(?:de\s+la|del)\s+(" + "|".join(ALIAS) + r")", re.IGNORECASE)

# Una referencia a "la presente ley" no es a una norma previa.
RE_PRESENTE = re.compile(r"\b(?:de\s+la|del)\s+(?:presente|presentes?)\b", re.IGNORECASE)

VENTANA = 220  # caracteres después del verbo donde se busca artículo y norma


@dataclass
class Referencia:
    accion: str                    # modifica, sustituye, deroga, incorpora, menciona...
    articulo: str                  # "5", "14 bis"
    tipo_norma: str                # "Ley", "Decreto"...
    numero_norma: str              # "24240" (sin puntos)
    anio_norma: str | None = None  # "2001" si vino como 1023/01
    inciso: str | None = None
    cita_detectada: str = ""       # fragmento del texto nuevo que originó la búsqueda

    @property
    def norma(self) -> str:
        n = f"{self.tipo_norma} {self.numero_norma}"
        return f"{n}/{self.anio_norma}" if self.anio_norma else n

    @property
    def clave(self) -> tuple:
        return (self.tipo_norma.lower(), self.numero_norma, self.articulo.lower())


def _accion(verbo: str) -> str:
    v = _sin_tildes(verbo).lower()
    return next((nombre for nombre, patron in VERBOS.items() if re.fullmatch(patron, v)),
                "modifica")


def _tipo_bonito(t: str) -> str:
    t = _sin_tildes(t).lower().replace("-", " ")
    return {"ley": "Ley", "decreto": "Decreto", "dnu": "Decreto", "decreto ley": "Decreto-Ley",
            "resolucion": "Resolución", "decision administrativa": "Decisión Administrativa"}[t]


def _anio(a: str | None) -> str | None:
    if not a:
        return None
    return a if len(a) == 4 else (f"19{a}" if int(a) > 50 else f"20{a}")


def _articulos(m: re.Match) -> list[str]:
    numeros = [f"{m.group(1)} {m.group(2)}".strip().lower() if m.group(2) else m.group(1)]
    for extra in re.finditer(r"(\d+)\s*(?:°|º|o\b|\.)?\s*(bis|ter|quater|quinquies)?",
                             m.group(3) or "", re.IGNORECASE):
        numeros.append(f"{extra.group(1)} {extra.group(2)}".strip().lower()
                       if extra.group(2) else extra.group(1))
    return numeros


def _norma_en(fragmento: str) -> tuple[str, str, str | None] | None:
    """Primera norma previa citada en el fragmento, salvo "la presente"."""
    candidatos = []
    if (m := RE_NORMA.search(fragmento)):
        candidatos.append((m.start(), (_tipo_bonito(m.group(1)), m.group(2).replace(".", ""),
                                       _anio(m.group(3)))))
    if (m := RE_ALIAS.search(fragmento)):
        nombre = m.group(1).lower()
        tipo, numero = next(v for k, v in ALIAS.items() if re.fullmatch(k, nombre))
        candidatos.append((m.start(), (tipo, numero, None)))
    if (p := RE_PRESENTE.search(fragmento)):
        candidatos.append((p.start(), None))
    if not candidatos:
        return None
    return min(candidatos, key=lambda c: c[0])[1]


def _referencias_en(texto_plano: str, original: str, inicio: int, fin: int,
                    accion: str) -> list[Referencia]:
    # Se mira un poco más allá del fin para no cortar un número ("Decreto 10|23/01"),
    # pero la norma tiene que empezar dentro de la ventana.
    fragmento = texto_plano[inicio:fin + 40]
    norma = _norma_en(fragmento)
    if not norma:
        return []
    tipo, numero, anio = norma
    # Posición de la norma citada; el artículo es la última mención antes de ella
    # ("ARTÍCULO 1°.- Sustitúyese el artículo 5° de la Ley X" -> artículo 5).
    m_norma = min((p for p in (RE_NORMA.search(fragmento), RE_ALIAS.search(fragmento)) if p),
                  key=lambda p: p.start())
    m_norma_pos = m_norma.start()
    if m_norma_pos > fin - inicio:
        return []
    previos = [m for m in RE_ARTICULOS.finditer(fragmento) if m.start() < m_norma_pos]
    if not previos:
        return []
    m_art = previos[-1]
    m_inc = RE_INCISO.search(fragmento[:m_norma_pos])
    cita = re.sub(r"\s+", " ", original[inicio:inicio + m_norma.end()]).strip()
    return [Referencia(accion=accion, articulo=a, tipo_norma=tipo, numero_norma=numero,
                       anio_norma=anio, inciso=m_inc.group(1).lower() if m_inc else None,
                       cita_detectada=cita)
            for a in _articulos(m_art)]


def menciona_modificaciones(texto: str) -> bool:
    return bool(RE_VERBO.search(_sin_tildes(texto or "")))


def detectar_referencias(texto: str, *, incluir_menciones: bool = False,
                         maximo: int | None = None) -> list[Referencia]:
    """Artículos de normas previas que el texto modifica, sustituye o deroga.

    Con `incluir_menciones` (textos cortos) también se toman las citas sueltas
    del tipo "el artículo 3° de la Ley N° 27.430" aunque no haya verbo.
    """
    if not texto:
        return []
    plano = _sin_tildes(texto)  # mismas posiciones que el original carácter a carácter
    if len(plano) != len(texto):  # caracteres combinados raros: se trabaja sobre el plano
        texto = plano
    refs: list[Referencia] = []
    for m in RE_VERBO.finditer(plano):
        refs += _referencias_en(plano, texto, m.start(), min(len(plano), m.end() + VENTANA),
                                _accion(m.group(1)))
    if incluir_menciones:
        for m in RE_ARTICULOS.finditer(plano):
            refs += _referencias_en(plano, texto, m.start(), min(len(plano), m.end() + 80),
                                    "menciona")
    unicas, vistas = [], set()
    for r in refs:
        if r.clave not in vistas:
            vistas.add(r.clave)
            unicas.append(r)
    return unicas[:maximo] if maximo else unicas


def debe_buscar(texto: str, max_caracteres_corto: int) -> bool:
    return bool(texto) and (menciona_modificaciones(texto) or len(texto) <= max_caracteres_corto)


# ------------------------------------------------- recorte del artículo

def _limpiar(t: str) -> str:
    return re.sub(r"[ \t\xa0]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()


def _patron_articulo(articulo: str) -> str:
    partes = articulo.split()
    numero = partes[0]
    sufijo = rf"\s*{partes[1]}" if len(partes) > 1 else r"(?!\s*(?:bis|ter|quater|quinquies)\b)"
    return (rf"\b(?:art(?:iculo|\.)|art)\s*(?:n(?:°|º|o\.?|ro\.?|\.)\s*)?{numero}"
            rf"(?!\d)\s*(?:°|º|o\b)?\s*\.?{sufijo}")


def extraer_articulo(texto_norma: str, articulo: str, maximo: int = 4000) -> str | None:
    """Recorta el artículo pedido del texto actualizado de una norma.

    Toma desde "ARTICULO 5°" hasta el próximo "ARTICULO n". Devuelve None si no
    aparece. Busca sin tildes pero devuelve el texto original.
    """
    if not texto_norma:
        return None
    plano = _sin_tildes(texto_norma)
    if len(plano) != len(texto_norma):
        texto_norma = plano
    inicio = re.search(r"(?:^|\n)\s*" + _patron_articulo(articulo), plano, re.IGNORECASE)
    if not inicio:
        inicio = re.search(_patron_articulo(articulo), plano, re.IGNORECASE)
    if not inicio:
        return None
    desde = inicio.start()
    siguiente = re.compile(r"\n\s*(?:art(?:iculo|\.))\s*(?:n(?:°|º|o\.?|ro\.?|\.)\s*)?\d+", re.IGNORECASE)
    m_fin = siguiente.search(plano, inicio.end())
    hasta = m_fin.start() if m_fin else len(plano)
    recorte = _limpiar(texto_norma[desde:hasta])
    if len(recorte) > maximo:
        recorte = recorte[:maximo].rstrip() + " […]"
    return recorte or None


# ------------------------------------------------------------- búsqueda

class SinTiempo(Exception):
    """Se agotó el tiempo total del paso: no se hacen más pedidos."""


class Buscador(Protocol):
    def texto_norma(self, ref: Referencia) -> tuple[str, str] | None:
        """(texto actualizado completo, url) o None si no lo encuentra."""


def url_texto_infoleg(id_norma: str | int) -> str:
    """URL del texto actualizado en InfoLEG a partir del id de la norma."""
    n = int(id_norma)
    bloque = n // 5000 * 5000
    return (f"https://servicios.infoleg.gob.ar/infolegInternet/anexos/"
            f"{bloque}-{bloque + 4999}/{n}/texact.htm")


def indice_local(items: Iterable[dict] | None = None) -> dict[tuple[str, str], str]:
    """(tipo, número) -> URL del texto actualizado, desde las normas de InfoLEG
    ya descargadas por el conector semanal (si las hay)."""
    indice: dict[tuple[str, str], str] = {}
    for r in items if items is not None else almacen.items(fuente="infoleg"):
        norma = (r.get("norma") or "").split()
        if len(norma) < 2:
            continue
        tipo = _sin_tildes(" ".join(norma[:-1])).lower()
        numero = norma[-1].split("/")[0].replace(".", "")
        url = r.get("url_texto")
        if not url and str(r.get("id_externo", "")).isdigit():
            url = url_texto_infoleg(r["id_externo"])
        if url:
            indice.setdefault((tipo, numero), url)
    return indice


class BuscadorInfoleg:
    """Busca el texto actualizado en InfoLEG.

    1. Índice local: normas de InfoLEG ya guardadas por el conector semanal.
    2. Sitio oficial: argentina.gob.ar/normativa/<tipo>-<número>, que redirige
       a la ficha de InfoLEG; el texto actualizado está en "<ficha>/texto".

    Los pedidos no reintentan (el reintento con espera de `http.sesion()` puede
    tardar minutos) y respetan un tiempo total: si se agota, se corta.
    """

    NORMATIVA = "https://www.argentina.gob.ar/normativa"

    def __init__(self, timeout: float = 10, tiempo_total: float = 30,
                 sesion: requests.Session | None = None,
                 indice: dict[tuple[str, str], str] | None = None,
                 reloj: Callable[[], float] = time.monotonic):
        self.timeout = timeout
        self.reloj = reloj
        self.limite = reloj() + tiempo_total
        self.sesion = sesion or self._sesion_sin_reintentos()
        self._indice = indice
        self._cache: dict[tuple[str, str], tuple[str, str] | None] = {}

    @staticmethod
    def _sesion_sin_reintentos() -> requests.Session:
        s = http.sesion()
        sin = requests.adapters.HTTPAdapter(max_retries=0)
        s.mount("https://", sin)
        s.mount("http://", sin)
        return s

    def _get(self, url: str) -> requests.Response:
        restante = self.limite - self.reloj()
        if restante <= 0:
            raise SinTiempo("se agotó el tiempo total de búsqueda")
        return http.get(self.sesion, url, timeout=min(self.timeout, restante))

    def _texto_html(self, html: str) -> str:
        soup = BeautifulSoup(html, "lxml")
        for basura in soup(["script", "style", "nav", "header", "footer"]):
            basura.decompose()
        return soup.get_text("\n", strip=True)

    def _desde_indice(self, ref: Referencia) -> tuple[str, str] | None:
        if self._indice is None:
            try:
                self._indice = indice_local()
            except Exception:  # noqa: BLE001
                self._indice = {}
        url = self._indice.get((_sin_tildes(ref.tipo_norma).lower(), ref.numero_norma))
        if not url:
            return None
        r = self._get(url)
        return self._texto_html(r.text), url

    def _desde_sitio(self, ref: Referencia) -> tuple[str, str] | None:
        ficha = self._get(f"{self.NORMATIVA}/{slug(ref.tipo_norma)}-{ref.numero_norma}")
        url = ficha.url.rstrip("/")
        if not url.endswith("/texto"):
            url += "/texto"
        r = self._get(url)
        return self._texto_html(r.text), url

    def texto_norma(self, ref: Referencia) -> tuple[str, str] | None:
        clave = (ref.tipo_norma.lower(), ref.numero_norma)
        if clave in self._cache:
            return self._cache[clave]
        resultado, error = None, None
        for estrategia in (self._desde_indice, self._desde_sitio):
            try:
                resultado = estrategia(ref)
            except SinTiempo:
                raise
            except Exception as e:  # noqa: BLE001 - se prueba la siguiente estrategia
                error = e
                continue
            if resultado:
                break
        if not resultado and error:
            self._cache[clave] = None
            raise error
        self._cache[clave] = resultado
        return resultado


# ---------------------------------------------------------- paso completo

@dataclass
class TextoAnterior:
    norma: str
    articulo: str
    accion: str
    inciso: str | None = None
    cita_detectada: str = ""
    texto_vigente: str | None = None
    fuente_url: str | None = None
    motivo: str | None = None      # por qué no hay texto_vigente, si falta
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        if not d["extra"]:
            d.pop("extra")
        return d


def _motivo(e: Exception) -> str:
    if isinstance(e, SinTiempo):
        return "tiempo total agotado"
    if isinstance(e, requests.Timeout):
        return "timeout"
    if isinstance(e, http.SoloDesdeArgentina):
        return "el sitio solo acepta conexiones desde Argentina"
    if isinstance(e, requests.HTTPError) and e.response is not None:
        return f"HTTP {e.response.status_code}"
    if isinstance(e, requests.ConnectionError):
        return "sin conexión con la fuente"
    return f"error: {type(e).__name__}"


def buscar_textos(texto: str, *, buscador: Buscador | None = None,
                  ajustes_: dict | None = None) -> list[TextoAnterior]:
    """Detecta referencias y busca el texto vigente de cada una. Nunca lanza."""
    try:
        aj = {**POR_DEFECTO, **(ajustes_ or ajustes())}
        if not aj["activo"] or not debe_buscar(texto, aj["max_caracteres_corto"]):
            return []
        refs = detectar_referencias(texto, maximo=aj["max_referencias"],
                                    incluir_menciones=len(texto) <= aj["max_caracteres_corto"])
        if not refs:
            return []
        buscador = buscador or BuscadorInfoleg(timeout=aj["timeout_segundos"],
                                               tiempo_total=aj["tiempo_total_segundos"])
    except Exception as e:  # noqa: BLE001
        print(f"  [texto_anterior] se omite el paso: {_motivo(e)}")
        return []

    salida, sin_tiempo = [], False
    for ref in refs:
        entrada = TextoAnterior(norma=ref.norma, articulo=ref.articulo, accion=ref.accion,
                                inciso=ref.inciso, cita_detectada=ref.cita_detectada)
        if sin_tiempo:
            entrada.motivo = "tiempo total agotado"
            salida.append(entrada)
            continue
        try:
            encontrado = buscador.texto_norma(ref)
            if not encontrado:
                entrada.motivo = "norma no encontrada"
            else:
                texto_norma, url = encontrado
                entrada.fuente_url = url
                entrada.texto_vigente = extraer_articulo(texto_norma, ref.articulo,
                                                         aj["max_caracteres_articulo"])
                if not entrada.texto_vigente:
                    entrada.motivo = "artículo no encontrado en el texto actualizado"
        except Exception as e:  # noqa: BLE001 - nunca frena la ingesta
            entrada.motivo = _motivo(e)
            sin_tiempo = isinstance(e, SinTiempo)
        salida.append(entrada)
    return salida


def preparar(registro: dict, texto: str, *, buscador: Buscador | None = None) -> list[dict]:
    """Entrada del pipeline: lista `texto_anterior` lista para guardar en la
    ficha y pasar al Extractor. Vacía si no hay nada que comparar. Nunca lanza."""
    try:
        entradas = buscar_textos(texto, buscador=buscador)
        if entradas:
            ok = sum(1 for e in entradas if e.texto_vigente)
            print(f"  [texto_anterior] {registro.get('id', '?')}: {ok}/{len(entradas)} "
                  f"artículos con texto vigente")
        return [e.to_dict() for e in entradas]
    except Exception as e:  # noqa: BLE001
        print(f"  [texto_anterior] se omite el paso: {_motivo(e)}")
        return []


def como_contexto(entradas: list[dict] | None) -> str | None:
    """Bloque de texto para el prompt del Extractor. None si no hay texto vigente."""
    con_texto = [e for e in (entradas or []) if e.get("texto_vigente")]
    if not con_texto:
        return None
    partes = ["TEXTO ANTERIOR (vigente antes de esta norma, según InfoLEG). Es solo "
              "para comparar qué cambia: no es la norma nueva y no se cita como tal."]
    for e in con_texto:
        inciso = f", inciso {e['inciso']})" if e.get("inciso") else ""
        partes.append(f"\n--- Artículo {e['articulo']}{inciso} de la {e['norma']} "
                      f"({e['accion']}) — fuente: {e.get('fuente_url') or 'InfoLEG'}\n"
                      f"{e['texto_vigente']}")
    return "\n".join(partes)
