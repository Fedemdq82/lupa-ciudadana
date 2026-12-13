"""Esquemas pydantic de la cadena de fichas en 3 pasos (ver ingesta/cadena.py).

Cada paso devuelve JSON estricto: campos fijos, sin campos de más
(`extra="forbid"`). Si el modelo devuelve otra cosa, la validación falla y la
cadena lo trata como un error del paso, nunca como una ficha válida.

    Paso 1 Extractor  -> Extraccion
    Paso 2 Traductor  -> FichaTraducida   (solo ve la Extraccion, nunca el texto legal)
    Paso 3 Auditor    -> Auditoria        (guardian/auditor.py)
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

__all__ = [
    "Auditoria",
    "Cambio",
    "Cita",
    "ErrorAuditoria",
    "Extraccion",
    "FichaTraducida",
    "Frase",
    "GrupoAfectado",
    "MontoPlazo",
    "Pregunta",
    "ValidationError",
    "esquema_json",
]


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------ paso 1

class Cita(Estricto):
    id: str = Field(description="Identificador corto y único, por ejemplo c1, c2")
    texto: str = Field(description="Fragmento copiado carácter por carácter del documento oficial")


class Cambio(Estricto):
    descripcion: str = Field(description="Qué cambia, en una oración neutral")
    cita_id: str


class MontoPlazo(Estricto):
    tipo: Literal["monto", "plazo", "fecha", "porcentaje", "cantidad", "otro"]
    valor: str = Field(description="El valor tal como figura en el documento")
    descripcion: str
    cita_id: str


class GrupoAfectado(Estricto):
    grupo: str
    como: str = Field(description="Cómo lo alcanza la norma, según el documento")
    cita_id: str


class Extraccion(Estricto):
    norma: str | None = None
    tipo_documento: str = Field(description="ley, decreto, resolución, proyecto de ley, etc.")
    que_cambia: list[Cambio] = Field(min_length=1)
    montos_y_plazos: list[MontoPlazo] = Field(default_factory=list)
    grupos_afectados: list[GrupoAfectado] = Field(default_factory=list)
    no_informa: list[str] = Field(default_factory=list,
                                  description="Datos relevantes que el documento no informa, ej. costo fiscal")
    citas: list[Cita] = Field(min_length=1)

    @model_validator(mode="after")
    def _citas_consistentes(self) -> Extraccion:
        ids = [c.id for c in self.citas]
        if len(ids) != len(set(ids)):
            raise ValueError("hay ids de cita repetidos")
        usados = {x.cita_id for x in [*self.que_cambia, *self.montos_y_plazos, *self.grupos_afectados]}
        faltan = sorted(usados - set(ids))
        if faltan:
            raise ValueError(f"cita_id sin cita correspondiente: {', '.join(faltan)}")
        return self

    def cita(self, cita_id: str) -> str | None:
        return next((c.texto for c in self.citas if c.id == cita_id), None)


# ------------------------------------------------------------------ paso 2

class Frase(Estricto):
    texto: str
    cita_ids: list[str] = Field(min_length=1, description="Ids de las citas del paso 1 que respaldan la frase")


class Pregunta(Estricto):
    pregunta: str
    opciones: list[str] = Field(min_length=4, max_length=4)
    indice_correcta: int = Field(ge=0, le=3)
    cita_id: str
    dificultad: Literal["facil", "media", "dificil"]


class FichaTraducida(Estricto):
    titulo: str
    resumen: list[Frase] = Field(min_length=1)
    que_cambia: list[Frase] = Field(min_length=1)
    a_quien_afecta: list[Frase] = Field(default_factory=list)
    montos_y_plazos: list[Frase] = Field(default_factory=list)
    ejemplo_concreto: str = Field(default="", description=(
        "Caso hipotético cotidiano que usa solo reglas de que_cambia; empieza con 'Caso hipotético'. "
        "Sin citas, porque es una ilustración"))
    no_informa: list[str] = Field(default_factory=list)
    puntos_revision_experta: list[str] = Field(default_factory=list,
                                               description="Preguntas abiertas para especialistas; sin citas")
    preguntas: list[Pregunta] = Field(default_factory=list)

    def frases(self) -> list[tuple[str, Frase]]:
        return [(s, f) for s in ("resumen", "que_cambia", "a_quien_afecta", "montos_y_plazos")
                for f in getattr(self, s)]

    def ids_citados(self) -> set[str]:
        return {i for _, f in self.frases() for i in f.cita_ids} | {p.cita_id for p in self.preguntas}

    def texto_plano(self) -> str:
        """Todo lo que lee el ciudadano, sin ids de cita."""
        partes = [self.titulo, *(f.texto for _, f in self.frases()), self.ejemplo_concreto, *self.no_informa,
                  *self.puntos_revision_experta]
        for p in self.preguntas:
            partes += [p.pregunta, *p.opciones]
        return "\n".join(partes)


# ------------------------------------------------------------------ paso 3

class ErrorAuditoria(Estricto):
    tipo: Literal["alucinacion", "sesgo_politico", "lista_negra", "cita_invalida", "otro"]
    frase: str = Field(description="La frase exacta de la ficha")
    explicacion: str


class Auditoria(Estricto):
    aprobado: bool
    errores: list[ErrorAuditoria] = Field(default_factory=list)

    @model_validator(mode="after")
    def _coherente(self) -> Auditoria:
        # Un "aprobado" con errores no es aprobado.
        if self.errores:
            self.aprobado = False
        return self


# ---------------------------------------------------------- esquema para la API

_NO_SOPORTADAS = {"minItems", "maxItems", "minLength", "maxLength", "minimum", "maximum",
                  "exclusiveMinimum", "exclusiveMaximum", "default", "title", "pattern"}


def _limpiar(nodo):
    if isinstance(nodo, dict):
        return {k: _limpiar(v) for k, v in nodo.items() if k not in _NO_SOPORTADAS}
    if isinstance(nodo, list):
        return [_limpiar(v) for v in nodo]
    return nodo


def esquema_json(modelo: type[BaseModel]) -> dict:
    """JSON Schema para `output_config.format`. Las restricciones numéricas y de
    largo se sacan (la salida estructurada no las admite todas) y se verifican
    igual al validar con pydantic. Todos los campos quedan como requeridos."""
    esquema = _limpiar(modelo.model_json_schema())

    def requeridos(nodo):
        if isinstance(nodo, dict):
            if nodo.get("type") == "object" and "properties" in nodo:
                nodo["required"] = list(nodo["properties"])
                nodo["additionalProperties"] = False
            for v in nodo.values():
                requeridos(v)
        elif isinstance(nodo, list):
            for v in nodo:
                requeridos(v)
    requeridos(esquema)
    return esquema
