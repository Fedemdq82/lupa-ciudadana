"""Generación de fichas en una cadena de 3 pasos, con frenos de costo.

    1. Extractor (modelo barato): texto oficial -> Extraccion (JSON con qué
       cambia, montos y plazos, grupos afectados y la cita textual exacta).
       Las citas se verifican por código contra el texto oficial.
    2. Traductor (modelo principal): recibe SOLO la Extraccion, nunca el texto
       legal, y redacta la ficha aplicando prompts/guia_estilo.md.
    3. Auditor (modelo barato, guardian/auditor.py): compara la ficha con las
       citas del paso 1 -> aprobado + errores.

Frenos de costo:
- Reintento único: si la ficha se rechaza (validador sin IA o Auditor), el
  Traductor recibe el feedback y lo intenta una sola vez más. Si vuelve a
  fallar, la ficha se guarda marcada para revisión manual.
- Límite de tamaño: una norma de más de `max_caracteres_por_llamada`
  (50.000) no se manda entera: se divide por secciones (artículos, capítulos,
  anexos). Si harían falta más de `max_secciones` pedidos, va a revisión
  manual sin llamar a la API.
- Caché por hash: antes de llamar a la API se busca el SHA-256 del texto en
  datos/cache_fichas/. Si esa norma ya se procesó, se reutiliza el resultado
  (y si solo se había hecho la extracción, se reutiliza esa parte). Si hay
  texto anterior (InfoLEG), entra en el hash: con o sin él son entradas distintas.

Modelos: config/ingesta.yaml (sección `cadena`), o las variables de entorno
LUPA_MODELO_BARATO y LUPA_MODELO_PRINCIPAL, que tienen prioridad.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel

from . import almacen, config, fichas, guia, metricas
from .esquemas import (
    Auditoria,
    Extraccion,
    FichaTraducida,
    ValidationError,
    esquema_json,
)
from .modelo import sha256

CACHE = almacen.RAIZ / "cache_fichas"
VERSION_CADENA = "3pasos-v1"

ENV_BARATO = "LUPA_MODELO_BARATO"
ENV_PRINCIPAL = "LUPA_MODELO_PRINCIPAL"

# Los precios y el cálculo de uso están en lotes.uso_de.


class ErrorPaso(Exception):
    """Un paso devolvió algo inutilizable (rechazo, respuesta cortada, JSON inválido)."""


# ------------------------------------------------------------------ config

@dataclass
class Ajustes:
    modelo_barato: str
    modelo_principal: str
    esfuerzo_barato: str = "low"
    esfuerzo_principal: str = "high"
    max_caracteres: int = 50_000
    max_secciones: int = 4
    reintentos: int = 1


def ajustes() -> Ajustes:
    c = config.ingesta().get("cadena") or {}
    return Ajustes(
        modelo_barato=os.environ.get(ENV_BARATO) or c.get("modelo_barato", "claude-haiku-5-5"),
        modelo_principal=os.environ.get(ENV_PRINCIPAL) or c.get("modelo_principal", "claude-opus-5-5"),
        esfuerzo_barato=c.get("esfuerzo_barato", "low"),
        esfuerzo_principal=c.get("esfuerzo_principal", "high"),
        max_caracteres=int(c.get("max_caracteres_por_llamada", 50_000)),
        max_secciones=int(c.get("max_secciones", 4)),
        # Tope duro: aunque la config diga otra cosa, nunca más de 1 reintento.
        reintentos=min(int(c.get("reintentos_traductor", 1)), 1),
    )


# ------------------------------------------------------------------ motor

Motor = Callable[[dict], object]  # params de messages.create -> mensaje con forma de la API


def motor_por_defecto() -> Motor:
    """Claude Code con la suscripción si está configurado; si no, la Messages
    API (sincrónica, porque cada paso depende del anterior)."""
    from . import motor_cli
    if motor_cli.disponible():
        return lambda params: motor_cli.ejecutar(params)[0]
    import anthropic
    cliente = anthropic.Anthropic()
    return lambda params: cliente.messages.create(**params)


def _texto(msg) -> str:
    if getattr(msg, "stop_reason", None) == "refusal":
        raise ErrorPaso("el modelo rechazó la solicitud")
    if getattr(msg, "stop_reason", None) == "max_tokens":
        raise ErrorPaso("respuesta cortada por max_tokens")
    t = "".join(b.text for b in msg.content if getattr(b, "type", None) == "text").strip()
    # Por si el motor de Claude Code envuelve el JSON en un bloque de código.
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", t)


@dataclass
class Registro:
    """Uso y costo de cada llamada de una ficha."""
    llamadas: list[dict] = field(default_factory=list)

    def anotar(self, paso: str, params: dict, msg) -> None:
        from .lotes import uso_de
        # La cadena hace pedidos sincrónicos: tarifa estándar, sin descuento de lote.
        uso = uso_de(params["model"], getattr(msg, "usage", None),
                     suscripcion=getattr(msg, "motor", None) == "claude_code")
        self.llamadas.append({"paso": paso, **uso})

    @property
    def usd(self) -> float:
        return round(sum(x["usd"] for x in self.llamadas), 6)


def _llamar_validado(motor: Motor, registro: Registro, paso: str, params: dict,
                     esquema: type[BaseModel]) -> BaseModel:
    msg = motor(params)
    registro.anotar(paso, params, msg)
    texto = _texto(msg)
    try:
        return esquema.model_validate_json(texto)
    except ValidationError as e:
        raise ErrorPaso(f"{paso}: el JSON no cumple el esquema: {_resumen_error(e)}") from e


def _resumen_error(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, x['loc'])) or 'raíz'}: {x['msg']}" for x in e.errors()[:8])


def _formato(esquema: type[BaseModel]) -> dict:
    return {"type": "json_schema", "schema": esquema_json(esquema)}


# ------------------------------------------------------------ freno: tamaño

_SECCION = re.compile(
    r"(?im)^(?=\s*(?:art[íi]culo|art\.|cap[íi]tulo|t[íi]tulo|secci[óo]n|anexo|considerando)\b)")


def dividir(texto: str, maximo: int) -> list[str]:
    """Parte el texto en trozos de hasta `maximo` caracteres, cortando en el
    comienzo de artículos, capítulos o anexos; si no hay, por párrafos; como
    último recurso, por largo. No se pierde ni se repite texto."""
    if len(texto) <= maximo:
        return [texto]
    piezas = [p for p in _SECCION.split(texto) if p]
    if len(piezas) == 1:
        piezas = re.split(r"(?<=\n)\s*\n", texto)
    trozos, actual = [], ""
    for p in piezas:
        while len(p) > maximo:  # una sección sola más larga que el máximo
            if actual:
                trozos.append(actual)
                actual = ""
            trozos.append(p[:maximo])
            p = p[maximo:]
        if len(actual) + len(p) > maximo:
            trozos.append(actual)
            actual = ""
        actual += p
    if actual:
        trozos.append(actual)
    return [t for t in trozos if t.strip()]


# --------------------------------------------------------------- freno: caché

def clave_cache(texto: str, contexto: str | None = None) -> str:
    """Hash del texto oficial y, si lo hay, del texto anterior que va de contexto.
    Así, si InfoLEG falló en una corrida y responde en otra, la ficha se rehace
    con el texto anterior en vez de quedar fija la versión sin él. Sin contexto
    la clave es la misma de siempre (sha256 del texto), y la caché vieja sirve."""
    if not contexto:
        return sha256(texto)
    return sha256(texto + "\n<texto_anterior>\n" + contexto)


def ruta_cache(hash_texto: str):
    return CACHE / f"{hash_texto}.json"


def leer_cache(hash_texto: str) -> dict:
    p = ruta_cache(hash_texto)
    return almacen.leer(p) if p.exists() else {}


def guardar_cache(hash_texto: str, datos: dict) -> None:
    almacen.escribir(ruta_cache(hash_texto), {**datos, "sha256": hash_texto, "actualizado": almacen.ahora()})


# ---------------------------------------------------------------- paso 1

def solicitud_extractor(titulo: str, texto: str, aj: Ajustes, seccion: tuple[int, int] | None = None,
                        contexto: str | None = None) -> dict:
    sistema, _ = config.prompt("extraer_ficha")
    aviso = f"\n\nEsta es la sección {seccion[0]} de {seccion[1]} del documento." if seccion else ""
    if contexto:
        # Texto vigente de las normas que este documento modifica: ayuda a
        # decir qué cambia, pero no es citable (las citas salen del documento).
        aviso += ("\n\n<texto_anterior>\nTexto vigente antes de este documento, solo como contexto "
                  "para describir qué cambia. No lo cites.\n" + contexto + "\n</texto_anterior>")
    return {
        "model": aj.modelo_barato,
        "max_tokens": 8000,
        "system": sistema,
        "messages": [{"role": "user", "content": [
            {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": texto},
             "title": titulo[:200]},
            {"type": "text", "text": "Extraé los datos de este documento oficial." + aviso},
        ]}],
        "output_config": {"effort": aj.esfuerzo_barato, "format": _formato(Extraccion)},
    }


def _verificar_citas(ext: Extraccion, texto: str) -> list[str]:
    return [c.id for c in ext.citas if not metricas.cita_verificada(c.texto, texto, minimo=10)]


def _unir(partes: list[Extraccion]) -> Extraccion:
    """Junta las extracciones de cada sección renombrando los ids (s1-c1...)."""
    if len(partes) == 1:
        return partes[0]
    datos = {"norma": next((p.norma for p in partes if p.norma), None),
             "tipo_documento": partes[0].tipo_documento,
             "que_cambia": [], "montos_y_plazos": [], "grupos_afectados": [], "no_informa": [], "citas": []}
    for n, p in enumerate(partes, 1):
        d = p.model_dump()
        for campo in ("que_cambia", "montos_y_plazos", "grupos_afectados"):
            for x in d[campo]:
                x["cita_id"] = f"s{n}-{x['cita_id']}"
                datos[campo].append(x)
        datos["citas"] += [{"id": f"s{n}-{c['id']}", "texto": c["texto"]} for c in d["citas"]]
        datos["no_informa"] += [x for x in d["no_informa"] if x not in datos["no_informa"]]
    return Extraccion.model_validate(datos)


def extraer(titulo: str, trozos: list[str], motor: Motor, aj: Ajustes, registro: Registro,
            contexto: str | None = None) -> Extraccion:
    partes = []
    for i, trozo in enumerate(trozos, 1):
        seccion = (i, len(trozos)) if len(trozos) > 1 else None
        ext = _llamar_validado(motor, registro, "extractor",
                               solicitud_extractor(titulo, trozo, aj, seccion, contexto), Extraccion)
        malas = _verificar_citas(ext, trozo)
        if malas:
            raise ErrorPaso(f"extractor: citas que no aparecen en el texto oficial: {', '.join(malas)}")
        partes.append(ext)
    return _unir(partes)


# ---------------------------------------------------------------- paso 2

def solicitud_traductor(ext: Extraccion, aj: Ajustes, guia_estilo: str | None,
                        feedback: str | None = None) -> dict:
    sistema, _ = config.prompt("traducir_ficha")
    if guia_estilo:
        sistema += "\n\n<guia_estilo>\n" + guia_estilo + "\n</guia_estilo>"
    texto = "<extraccion>\n" + ext.model_dump_json(indent=1) + "\n</extraccion>\n\nRedactá la ficha."
    if feedback:
        texto += ("\n\n<observaciones_auditor>\nTu versión anterior fue rechazada por esto. "
                  "Corregilo:\n" + feedback + "\n</observaciones_auditor>")
    # Solo el JSON del paso 1: el texto legal crudo nunca llega a este paso.
    return {
        "model": aj.modelo_principal,
        "max_tokens": 16000,
        "system": sistema,
        "messages": [{"role": "user", "content": texto}],
        "output_config": {"effort": aj.esfuerzo_principal, "format": _formato(FichaTraducida)},
    }


def _validador_sin_ia():
    """guardian/validacion.py (otro módulo, opcional). None si no está."""
    try:
        from guardian import validacion  # type: ignore
    except ImportError:
        return None
    return getattr(validacion, "validar_ficha", None)


def _feedback(errores: list[dict]) -> str:
    return "\n".join(f"- [{e['tipo']}] «{e['frase']}»: {e['explicacion']}" for e in errores)


# ------------------------------------------------------------ orquestación

@dataclass
class Resultado:
    estado: str                   # "aprobada" | "revision_manual"
    motivo: str | None = None
    extraccion: dict | None = None
    ficha: dict | None = None
    auditorias: list[dict] = field(default_factory=list)
    intentos_traductor: int = 0
    llamadas: list[dict] = field(default_factory=list)
    desde_cache: bool = False

    def dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


def generar(titulo: str, texto: str, motor: Motor | None = None, aj: Ajustes | None = None,
            guia_estilo: str | None = None, lista_negra: list[str] | None = None,
            usar_cache: bool = True, contexto: str | None = None) -> Resultado:
    """Corre la cadena completa para un texto oficial, con los tres frenos."""
    from guardian import auditor

    aj = aj or ajustes()
    hash_texto = clave_cache(texto, contexto)
    previo = leer_cache(hash_texto) if usar_cache else {}
    if previo.get("resultado"):
        return Resultado(**{**previo["resultado"], "desde_cache": True, "llamadas": []})

    trozos = dividir(texto, aj.max_caracteres)
    if len(trozos) > aj.max_secciones:
        r = Resultado("revision_manual", motivo=(
            f"Texto de {len(texto)} caracteres: harían falta {len(trozos)} secciones de hasta "
            f"{aj.max_caracteres} y el máximo es {aj.max_secciones}. No se llamó a la API."))
        if usar_cache:
            guardar_cache(hash_texto, {"resultado": r.dict()})
        return r

    motor = motor or motor_por_defecto()
    if guia_estilo is None:
        guia_estilo = guia.texto()
        if guia_estilo is None:
            print("  [cadena] falta prompts/guia_estilo.md: se usan solo las reglas del prompt del Traductor")
    if lista_negra is None:
        lista_negra = guia.lista_negra()
    registro = Registro()

    # Paso 1 (o caché de la extracción de una corrida anterior)
    if previo.get("extraccion"):
        ext = Extraccion.model_validate(previo["extraccion"])
    else:
        try:
            ext = extraer(titulo, trozos, motor, aj, registro, contexto)
        except ErrorPaso as e:
            r = Resultado("revision_manual", motivo=str(e), llamadas=registro.llamadas)
            if usar_cache:
                guardar_cache(hash_texto, {"resultado": r.dict()})
            return r
        if usar_cache:
            guardar_cache(hash_texto, {"extraccion": ext.model_dump()})

    validar = _validador_sin_ia()
    llamar_auditor = lambda params: _llamar_validado(motor, registro, "auditor", params, Auditoria)

    feedback, ficha, auditorias, intento = None, None, [], 0
    for intento in range(1, aj.reintentos + 2):  # 1 intento + como máximo 1 reintento
        try:
            ficha = _llamar_validado(motor, registro, "traductor",
                                     solicitud_traductor(ext, aj, guia_estilo, feedback), FichaTraducida)
        except ErrorPaso as e:
            aud = {"aprobado": False, "origen": "esquema",
                   "errores": [{"tipo": "otro", "frase": "", "explicacion": str(e)}]}
            auditorias.append(aud)
            feedback = _feedback(aud["errores"])
            continue
        if validar is not None:
            v = validar(ficha)
            if not v.aprobado:
                aud = {"aprobado": False, "origen": "validacion_sin_ia",
                       "errores": [{"tipo": "otro", "frase": "", "explicacion": x} for x in v.errores]}
                auditorias.append(aud)
                feedback = v.feedback() if hasattr(v, "feedback") else _feedback(aud["errores"])
                continue
        try:
            aud_m = auditor.auditar(ficha, ext, llamar_auditor, aj.modelo_barato, aj.esfuerzo_barato,
                                    guia_estilo, lista_negra)
            aud = {**aud_m.model_dump(), "origen": "auditor"}
        except ErrorPaso as e:
            aud = {"aprobado": False, "origen": "auditor",
                   "errores": [{"tipo": "otro", "frase": "", "explicacion": str(e)}]}
        auditorias.append(aud)
        if aud["aprobado"]:
            r = Resultado("aprobada", extraccion=ext.model_dump(), ficha=ficha.model_dump(),
                          auditorias=auditorias, intentos_traductor=intento, llamadas=registro.llamadas)
            break
        feedback = _feedback(aud["errores"])
    else:
        r = Resultado("revision_manual",
                      motivo=f"Rechazada en {intento} intento(s) del Traductor; requiere revisión manual",
                      extraccion=ext.model_dump(), ficha=ficha.model_dump() if ficha else None,
                      auditorias=auditorias, intentos_traductor=intento, llamadas=registro.llamadas)
    if usar_cache:
        guardar_cache(hash_texto, {"extraccion": ext.model_dump(), "resultado": r.dict()})
    return r


# ------------------------------------------------- ficha en el formato de siempre

SECCIONES = (("resumen", "Resumen"), ("que_cambia", "Qué cambia"), ("a_quien_afecta", "A quién afecta"),
             ("montos_y_plazos", "Montos y plazos"))


def a_bloques(ficha: FichaTraducida, ext: Extraccion) -> list[dict]:
    """Ficha -> bloques {texto, citas} como los de la API de citas, para que la
    app (piloto/automaticas.py) y las métricas sigan funcionando igual."""
    bloques = []
    for campo, titulo in SECCIONES:
        frases = getattr(ficha, campo)
        if frases:
            bloques.append({"texto": f"## {titulo}\n", "citas": []})
            for f in frases:
                citas = [{"texto_citado": ext.cita(i)} for i in f.cita_ids if ext.cita(i)]
                bloques.append({"texto": f.texto.strip() + "\n", "citas": citas})
        if campo == "a_quien_afecta" and ficha.ejemplo_concreto.strip():
            # Orden de la guía de estilo: el ejemplo va después de "A quién afecta".
            bloques.append({"texto": "## Un ejemplo concreto\n", "citas": []})
            bloques.append({"texto": ficha.ejemplo_concreto.strip() + "\n", "citas": []})
    if ficha.no_informa:
        bloques.append({"texto": "## Lo que el documento no informa\n", "citas": []})
        bloques += [{"texto": x.strip() + "\n", "citas": []} for x in ficha.no_informa]
    if ficha.puntos_revision_experta:
        bloques.append({"texto": "## Puntos para la revisión experta\n", "citas": []})
        bloques += [{"texto": "- " + x.strip() + "\n", "citas": []} for x in ficha.puntos_revision_experta]
    return bloques


def a_preguntas(ficha: FichaTraducida, ext: Extraccion) -> list[dict]:
    return [{"pregunta": p.pregunta, "opciones": p.opciones, "indice_correcta": p.indice_correcta,
             "cita_textual": ext.cita(p.cita_id) or "", "dificultad": p.dificultad}
            for p in ficha.preguntas if ext.cita(p.cita_id)]


def _texto_anterior(r: dict, texto: str) -> list[dict]:
    """Texto vigente de las normas que modifica (ingesta/texto_anterior.py,
    módulo opcional). Lista vacía si no está o no encuentra nada."""
    try:
        from . import texto_anterior
    except ImportError:
        return []
    try:
        return texto_anterior.preparar(r, texto) or []
    except Exception as e:  # noqa: BLE001 - es contexto opcional, no frena la ficha
        print(f"  [cadena] texto anterior no disponible para {r.get('id')}: {e}")
        return []


def procesar_item(r: dict, motor: Motor | None = None, aj: Ajustes | None = None) -> str:
    """Genera la ficha de un item clasificado y la guarda en datos/fichas/.
    Devuelve el estado final del item."""
    texto, origen = fichas.obtener_texto(r)
    if not texto:
        almacen.actualizar(r, estado="revision_manual", motivo="No se pudo obtener el texto oficial")
        return "revision_manual"
    titulo = r.get("norma") or r["titulo"]
    anterior = _texto_anterior(r, texto)
    contexto = None
    if anterior:
        from . import texto_anterior
        contexto = texto_anterior.como_contexto(anterior)
    res = generar(titulo, texto, motor=motor, aj=aj, contexto=contexto)
    aj = aj or ajustes()

    ficha = {
        "item_id": r["id"], "titulo": r["titulo"], "norma": r.get("norma"),
        "tipo": r["tipo"], "jurisdiccion": r.get("jurisdiccion_clave"),
        "clasificacion": r.get("clasificacion"), "url_oficial": r["url"],
        "documento": {"url": origen, "sha256": sha256(texto), "caracteres": len(texto)},
        "creada": almacen.ahora(),
        "cadena": {"version": VERSION_CADENA, "modelo_barato": aj.modelo_barato,
                   "modelo_principal": aj.modelo_principal, "desde_cache": res.desde_cache,
                   "intentos_traductor": res.intentos_traductor, "llamadas": res.llamadas,
                   "usd_estimado": round(sum(x["usd"] for x in res.llamadas), 6),
                   "usd_equivalente_api": round(sum(x.get("usd_api", x["usd"]) for x in res.llamadas), 6),
                   "tokens": {k: sum(x.get(k, 0) for x in res.llamadas)
                              for k in ("entrada", "cache_lectura", "cache_escritura", "salida")},
                   "prompts": {n: config.prompt(n)[1] for n in
                               ("extraer_ficha", "traducir_ficha", "auditar_coloquial")}},
        "extraccion": res.extraccion,
        "auditorias": res.auditorias,
    }
    if anterior:
        ficha["texto_anterior"] = anterior
    if res.ficha and res.extraccion:
        f = FichaTraducida.model_validate(res.ficha)
        ext = Extraccion.model_validate(res.extraccion)
        ficha["titulo_simple"] = f.titulo
        ficha["bloques"] = a_bloques(f, ext)
        ficha["preguntas"] = a_preguntas(f, ext)
        texto_plano = "".join(b["texto"] for b in ficha["bloques"])
        ficha["metricas"] = {**metricas.cobertura_citas(ficha["bloques"]),
                             "palabras_valorativas": metricas.palabras_valorativas(texto_plano)}

    if res.estado == "aprobada":
        ficha["estado"] = "en_revision_humana"  # aprobada por el auditor; nada se publica sin revisión
        ficha["alertas"] = []
        estado_item = "en_revision_humana"
    else:
        ficha["estado"] = "revision_manual"
        ficha["alertas"] = [res.motivo or "requiere revisión manual"]
        estado_item = "revision_manual"

    fichas.DIR.mkdir(parents=True, exist_ok=True)
    fichas.ruta(r["id"], "txt").write_text(texto, encoding="utf-8")
    almacen.escribir(fichas.ruta(r["id"]), ficha)
    md = fichas._markdown(ficha) if ficha.get("bloques") else f"# {r['titulo']}\n"
    if ficha["alertas"] or any(not a["aprobado"] for a in res.auditorias):
        md += "\n## Auditoría automática\n\n" + "".join(f"- Alerta: {a}\n" for a in ficha["alertas"])
        for a in res.auditorias:
            md += "".join(f"- {e['tipo']}: «{e['frase']}». {e['explicacion']}\n" for e in a["errores"])
    fichas.ruta(r["id"], "md").write_text(md, encoding="utf-8")
    cambios = {"estado": estado_item}
    if estado_item == "revision_manual":
        cambios["motivo"] = ficha["alertas"][0]
    almacen.actualizar(r, **cambios)
    return estado_item


def _registrar_costos(llamadas: list[dict]) -> None:
    if not llamadas:
        return
    from . import lotes
    lotes._registrar_costos({"id": f"cadena-{almacen.ahora()}", "tarea": "fichas_3_pasos"},
                            [{k: x[k] for k in ("modelo", "entrada", "cache_lectura", "cache_escritura",
                                                "salida", "usd", "usd_api") if k in x}
                             for x in llamadas])


def ejecutar(motor: Motor | None = None) -> dict:
    """Paso diario: genera las fichas de los candidatos elegidos."""
    elegidos = fichas.seleccionar()
    print(f"  {len(elegidos)} fichas para generar en 3 pasos")
    if not elegidos:
        return {}
    motor = motor or motor_por_defecto()
    cuenta: dict[str, int] = {}
    llamadas: list[dict] = []
    for r in elegidos:
        try:
            estado = procesar_item(r, motor=motor)
        except Exception as e:  # noqa: BLE001 - una ficha fallida no frena a las demás
            print(f"  [cadena] {r['id']}: {type(e).__name__}: {e}")
            continue
        cuenta[estado] = cuenta.get(estado, 0) + 1
        llamadas += (fichas.leer_ficha(r["id"]).get("cadena") or {}).get("llamadas", [])
        print(f"  {r['id']}: {estado}")
    _registrar_costos(llamadas)
    return cuenta


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(ejecutar(), ensure_ascii=False, indent=2))
