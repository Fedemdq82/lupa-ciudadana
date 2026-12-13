"""Auditor de fichas (paso 3 de la cadena de ingesta/cadena.py).

Compara la ficha coloquial del Traductor contra las citas oficiales que sacó el
Extractor (no contra el texto completo: más barato y suficiente, porque cada
frase indica qué cita la respalda). Devuelve `Auditoria(aprobado, errores)`.

Hay dos capas:
1. Controles por código, sin IA y sin costo: cita_ids que no existen y
   palabras de la lista negra. Si fallan, la ficha se rechaza sin llamar al
   modelo.
2. El modelo barato, para alucinaciones y sesgo político.

Este módulo no se importa desde guardian/__init__.py: el workflow del guardián
instala solo requests y pyyaml, y no necesita pydantic.
"""
from __future__ import annotations

import json
from collections.abc import Callable

from ingesta import config, guia
from ingesta.esquemas import (
    Auditoria,
    ErrorAuditoria,
    Extraccion,
    FichaTraducida,
    esquema_json,
)

PROMPT = "auditar_coloquial"


def controles_locales(ficha: FichaTraducida, extraccion: Extraccion,
                      lista_negra: list[str] | None = None) -> list[ErrorAuditoria]:
    """Errores que se detectan sin IA."""
    errores = []
    ids = {c.id for c in extraccion.citas}
    for seccion, f in ficha.frases():
        malas = [i for i in f.cita_ids if i not in ids]
        if malas:
            errores.append(ErrorAuditoria(tipo="cita_invalida", frase=f.texto,
                                          explicacion=f"Cita inexistente en la extracción: {', '.join(malas)}"))
    for p in ficha.preguntas:
        if p.cita_id not in ids:
            errores.append(ErrorAuditoria(tipo="cita_invalida", frase=p.pregunta,
                                          explicacion=f"Cita inexistente en la extracción: {p.cita_id}"))
    terminos = guia.lista_negra() if lista_negra is None else lista_negra
    for seccion, f in ficha.frases():
        for t in guia.encontrar(f.texto, terminos):
            errores.append(ErrorAuditoria(tipo="lista_negra", frase=f.texto,
                                          explicacion=f"Usa «{t}», que está en la lista negra"))
    otros = [ficha.titulo, ficha.ejemplo_concreto, *ficha.no_informa, *ficha.puntos_revision_experta,
             *(p.pregunta for p in ficha.preguntas), *(o for p in ficha.preguntas for o in p.opciones)]
    for texto in filter(None, otros):
        for t in guia.encontrar(texto, terminos):
            errores.append(ErrorAuditoria(tipo="lista_negra", frase=texto,
                                          explicacion=f"Usa «{t}», que está en la lista negra"))
    return errores


def solicitud(ficha: FichaTraducida, extraccion: Extraccion, modelo: str, esfuerzo: str,
              guia_estilo: str | None) -> dict:
    sistema, _ = config.prompt(PROMPT)
    if guia_estilo:
        sistema += "\n\n<guia_estilo>\n" + guia_estilo + "\n</guia_estilo>"
    citas = {c.id: c.texto for c in extraccion.citas}
    contenido = (
        "<citas_oficiales>\n" + json.dumps(citas, ensure_ascii=False, indent=1) + "\n</citas_oficiales>\n\n"
        "<ficha>\n" + ficha.model_dump_json(indent=1) + "\n</ficha>\n\n"
        "Auditá la ficha contra las citas oficiales."
    )
    return {
        "model": modelo,
        "max_tokens": 8000,
        "system": sistema,
        "messages": [{"role": "user", "content": contenido}],
        "output_config": {"effort": esfuerzo,
                          "format": {"type": "json_schema", "schema": esquema_json(Auditoria)}},
    }


def auditar(ficha: FichaTraducida, extraccion: Extraccion, llamar: Callable[[dict], Auditoria],
            modelo: str, esfuerzo: str = "low", guia_estilo: str | None = None,
            lista_negra: list[str] | None = None) -> Auditoria:
    """`llamar(params)` manda el pedido y devuelve la Auditoria validada
    (en producción lo arma ingesta.cadena; en las pruebas es un mock)."""
    locales = controles_locales(ficha, extraccion, lista_negra)
    if locales:
        return Auditoria(aprobado=False, errores=locales)
    return llamar(solicitud(ficha, extraccion, modelo, esfuerzo, guia_estilo))
