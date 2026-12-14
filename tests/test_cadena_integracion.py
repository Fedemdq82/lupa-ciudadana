"""Cadena de fichas de punta a punta con los módulos reales: texto anterior
(ingesta/texto_anterior.py), validador sin IA (guardian/validacion.py) y la
lista negra de prompts/guia_estilo.md. Solo el modelo y InfoLEG son falsos.

La norma es real: Decreto 1484/2026, que sustituye partes de los anexos de los
artículos 1° y 2° del Decreto 50/2019.
"""
import json
import shutil
from types import SimpleNamespace

import pytest
from conftest import FIXTURES

from guardian import validacion
from ingesta import almacen, cadena, fichas, texto_anterior

ID = "boletin_oficial--351542"
C1 = ("Sustitúyese del Anexo I -Organigrama de Aplicación de la Administración Nacional "
      "centralizada hasta nivel de Subsecretaría-")
C2 = "SUBSECRETARÍA DE COORDINACIÓN DE ASUNTOS LEGALES DE GOBIERNO"
C3 = "El presente decreto entrará en vigencia el día de su dictado."

EXTRACCION = {
    "norma": "Decreto 1484/2026", "tipo_documento": "decreto",
    "que_cambia": [{"descripcion": "Cambia el organigrama de la Secretaría Legal y Técnica", "cita_id": "c1"},
                   {"descripcion": "Suma una subsecretaría de asuntos legales de gobierno", "cita_id": "c2"}],
    "montos_y_plazos": [{"tipo": "fecha", "valor": "el día de su dictado", "descripcion": "rige",
                         "cita_id": "c3"}],
    "grupos_afectados": [{"grupo": "Secretaría Legal y Técnica", "como": "cambia su estructura",
                          "cita_id": "c1"}],
    "no_informa": ["costo fiscal"],
    "citas": [{"id": "c1", "texto": C1}, {"id": "c2", "texto": C2}, {"id": "c3", "texto": C3}],
}


def _ficha(resumen: str) -> dict:
    return {
        "titulo": "Cambios en la Secretaría Legal y Técnica",
        "resumen": [{"texto": resumen, "cita_ids": ["c1"]}],
        "que_cambia": [{"texto": "Se crea una subsecretaría nueva para coordinar asuntos legales.",
                        "cita_ids": ["c2"]}],
        "a_quien_afecta": [{"texto": "Afecta a la Secretaría Legal y Técnica.", "cita_ids": ["c1"]}],
        "montos_y_plazos": [{"texto": "Rige desde el día en que se firmó.", "cita_ids": ["c3"]}],
        "no_informa": ["El decreto no dice cuánto cuesta."],
    }


CON_JERGA = _ficha("Sustitúyese el organigrama conforme al Decreto 50, en el marco de la reestructuración.")
LIMPIA = _ficha("El decreto cambia el organigrama de la Secretaría Legal y Técnica.")


def _msg(datos):
    return SimpleNamespace(model="m", stop_reason="end_turn",
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5),
                           content=[SimpleNamespace(type="text", citations=None,
                                                    text=json.dumps(datos, ensure_ascii=False))])


class Motor:
    def __init__(self, traductor):
        self.colas = {"extractor": [EXTRACCION], "traductor": list(traductor),
                      "auditor": [{"aprobado": True, "errores": []}]}
        self.pedidos = []

    def __call__(self, params):
        s = params["system"]
        paso = "extractor" if "paso 1 de 3" in s else "traductor" if "paso 2 de 3" in s else "auditor"
        self.pedidos.append((paso, params))
        return _msg(self.colas[paso].pop(0))


class InfolegFalso:
    """Texto actualizado del Decreto 50/2019, sin red."""
    pedidos = 0

    def __init__(self, **_):
        pass

    def texto_norma(self, ref):
        InfolegFalso.pedidos += 1
        texto = ("ARTÍCULO 1°.- Apruébase el Organigrama de Aplicación (Anexo I).\n"
                 "ARTÍCULO 2°.- Apruébanse los Objetivos (Anexo II).\n")
        return texto, "https://servicios.infoleg.gob.ar/falso/texto"


@pytest.fixture
def item(monkeypatch, tmp_path):
    monkeypatch.setattr(cadena, "CACHE", tmp_path / "cache_fichas")
    monkeypatch.setattr(texto_anterior, "BuscadorInfoleg", InfolegFalso)
    destino = almacen.RAIZ / "items" / "boletin_oficial" / "2026-12"
    destino.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "decreto_1484_2026.json", destino / f"{ID}.json")
    r = almacen.buscar(ID)
    r["clasificacion"] = {"candidato_asunto": True, "importancia": 9}
    return r


def test_guia_real_tiene_lista_negra_para_el_validador():
    lista = validacion.cargar_lista_negra()
    assert {"sustitúyese", "conforme", "en el marco de"} <= set(lista)


def test_punta_a_punta_con_validador_y_texto_anterior_reales(item):
    m = Motor(traductor=[CON_JERGA, LIMPIA])
    assert cadena.procesar_item(item, motor=m) == "en_revision_humana"

    # Orden: Extractor -> Traductor -> (validador rechaza) -> Traductor -> Auditor
    assert [p for p, _ in m.pedidos] == ["extractor", "traductor", "traductor", "auditor"]

    # El texto vigente del Decreto 50 llega al Extractor como contexto, no como documento
    contenido = m.pedidos[0][1]["messages"][0]["content"]
    assert "Apruébase el Organigrama" not in contenido[0]["source"]["data"]
    assert "<texto_anterior>" in json.dumps(contenido, ensure_ascii=False)

    # El Traductor no ve el texto oficial; el reintento trae la lista negra de la guía
    assert "CONSIDERANDO" not in json.dumps(m.pedidos[1][1], ensure_ascii=False)
    reintento = json.dumps(m.pedidos[2][1], ensure_ascii=False)
    assert "sustitúyese" in reintento and "según" in reintento

    f = fichas.leer_ficha(ID)
    assert [a["origen"] for a in f["auditorias"]] == ["validacion_sin_ia", "auditor"]
    assert "Lista negra" in f["auditorias"][0]["errores"][0]["explicacion"]
    assert [(e["norma"], e["articulo"]) for e in f["texto_anterior"]] == [("Decreto 50", "1"),
                                                                         ("Decreto 50", "2")]
    assert all(e["texto_vigente"] for e in f["texto_anterior"])
    assert f["estado"] == "en_revision_humana" and f["bloques"]
    assert fichas.ruta(ID, "md").exists()


def test_validador_rechaza_dos_veces_va_a_revision_sin_auditor(item):
    m = Motor(traductor=[CON_JERGA, CON_JERGA])
    assert cadena.procesar_item(item, motor=m) == "revision_manual"
    assert [p for p, _ in m.pedidos] == ["extractor", "traductor", "traductor"]


def test_cache_se_rehace_cuando_aparece_el_texto_anterior(item, monkeypatch):
    class InfolegCaido(InfolegFalso):
        def texto_norma(self, ref):
            raise ConnectionError("sin red")

    monkeypatch.setattr(texto_anterior, "BuscadorInfoleg", InfolegCaido)
    m1 = Motor(traductor=[LIMPIA])
    cadena.procesar_item(item, motor=m1)
    assert "<texto_anterior>" not in json.dumps(m1.pedidos[0][1], ensure_ascii=False)

    # InfoLEG vuelve: la entrada cambia, así que no se usa la caché de la corrida sin contexto
    monkeypatch.setattr(texto_anterior, "BuscadorInfoleg", InfolegFalso)
    m2 = Motor(traductor=[LIMPIA])
    cadena.procesar_item(almacen.buscar(ID), motor=m2)
    assert m2.pedidos and m2.pedidos[0][0] == "extractor"
    assert "<texto_anterior>" in json.dumps(m2.pedidos[0][1], ensure_ascii=False)

    # Tercera corrida igual a la segunda: sale de la caché, sin llamadas
    m3 = Motor(traductor=[LIMPIA])
    cadena.procesar_item(almacen.buscar(ID), motor=m3)
    assert m3.pedidos == []
