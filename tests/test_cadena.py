"""Cadena de fichas en 3 pasos: todo con mocks, sin llamadas a la API."""
import json
from types import SimpleNamespace

import pytest

from guardian import auditor
from ingesta import almacen, cadena, guia
from ingesta.esquemas import (
    Auditoria,
    Extraccion,
    FichaTraducida,
    ValidationError,
    esquema_json,
)
from ingesta.modelo import Item, Jurisdiccion

DOC = ("ARTÍCULO 1°.- Elévase el mínimo no imponible a PESOS UN MILLÓN ($1.000.000).\n"
       "ARTÍCULO 2°.- Lo dispuesto rige desde el 1° de enero de 2027 para los trabajadores "
       "en relación de dependencia.\n")

EXTRACCION = {
    "norma": "Decreto 1/2026", "tipo_documento": "decreto",
    "que_cambia": [{"descripcion": "Sube el mínimo no imponible", "cita_id": "c1"}],
    "montos_y_plazos": [{"tipo": "monto", "valor": "$1.000.000", "descripcion": "nuevo mínimo",
                         "cita_id": "c1"},
                        {"tipo": "fecha", "valor": "1° de enero de 2027", "descripcion": "vigencia",
                         "cita_id": "c2"}],
    "grupos_afectados": [{"grupo": "trabajadores en relación de dependencia", "como": "alcanzados",
                          "cita_id": "c2"}],
    "no_informa": ["costo fiscal"],
    "citas": [{"id": "c1", "texto": "Elévase el mínimo no imponible a PESOS UN MILLÓN"},
              {"id": "c2", "texto": "rige desde el 1° de enero de 2027 para los trabajadores"}],
}


def ficha(**cambios) -> dict:
    f = {
        "titulo": "Sube el mínimo no imponible",
        "resumen": [{"texto": "El decreto sube el mínimo no imponible a un millón de pesos.",
                     "cita_ids": ["c1"]}],
        "que_cambia": [{"texto": "El mínimo no imponible pasa a ser de un millón de pesos.",
                        "cita_ids": ["c1"]}],
        "a_quien_afecta": [{"texto": "Alcanza a quienes trabajan en relación de dependencia.",
                            "cita_ids": ["c2"]}],
        "montos_y_plazos": [{"texto": "Rige desde el 1 de enero de 2027.", "cita_ids": ["c2"]}],
        "no_informa": ["El documento no informa el costo fiscal."],
        "puntos_revision_experta": ["¿Qué efecto tendrá sobre la recaudación?"],
        "preguntas": [{"pregunta": "¿A cuánto sube el mínimo?", "opciones": ["$1.000.000", "$2", "$3", "$4"],
                       "indice_correcta": 0, "cita_id": "c1", "dificultad": "facil"}],
    }
    f.update(cambios)
    return f


APROBADA = {"aprobado": True, "errores": []}
RECHAZADA = {"aprobado": False, "errores": [{"tipo": "alucinacion", "frase": "x", "explicacion": "no dice eso"}]}


def msg(datos, modelo="m", stop="end_turn"):
    texto = datos if isinstance(datos, str) else json.dumps(datos, ensure_ascii=False)
    return SimpleNamespace(model=modelo, stop_reason=stop,
                           content=[SimpleNamespace(type="text", text=texto, citations=None)],
                           usage=SimpleNamespace(input_tokens=1000, output_tokens=200))


class MotorFalso:
    """Devuelve respuestas según el paso (que se deduce del prompt de sistema) y
    guarda cada pedido para revisarlo."""

    def __init__(self, extractor=None, traductor=None, auditor=None):
        self.colas = {"extractor": list(extractor or [EXTRACCION]),
                      "traductor": list(traductor or [ficha()]),
                      "auditor": list(auditor or [APROBADA])}
        self.pedidos = []

    @staticmethod
    def paso(params):
        s = params["system"]
        return "extractor" if "paso 1 de 3" in s else "traductor" if "paso 2 de 3" in s else "auditor"

    def __call__(self, params):
        paso = self.paso(params)
        self.pedidos.append((paso, params))
        cola = self.colas[paso]
        r = cola.pop(0) if len(cola) > 1 else cola[0]
        return r if isinstance(r, SimpleNamespace) else msg(r, params["model"])

    def cuantos(self, paso):
        return sum(1 for p, _ in self.pedidos if p == paso)


AJ = cadena.Ajustes(modelo_barato="barato-x", modelo_principal="principal-y")


@pytest.fixture(autouse=True)
def cache_aislado(monkeypatch, tmp_path):
    monkeypatch.setattr(cadena, "CACHE", tmp_path / "cache_fichas")


@pytest.fixture(autouse=True)
def sin_validador_externo(monkeypatch):
    # guardian/validacion.py lo arma otro cambio: acá se prueba sin él salvo que
    # un test lo pida.
    monkeypatch.setattr(cadena, "_validador_sin_ia", lambda: None)


def generar(motor, texto=DOC, **kw):
    kw.setdefault("aj", AJ)
    kw.setdefault("guia_estilo", "## Lista negra\n- motosierra → recorte\n")
    kw.setdefault("lista_negra", ["motosierra", "historica"])
    kw.setdefault("usar_cache", False)
    return cadena.generar("Decreto 1/2026", texto, motor=motor, **kw)


# ------------------------------------------------------------------ esquemas

def test_esquemas_estrictos():
    Extraccion.model_validate(EXTRACCION)
    with pytest.raises(ValidationError):
        Extraccion.model_validate({**EXTRACCION, "campo_de_mas": 1})
    with pytest.raises(ValidationError):  # cita_id que no existe
        Extraccion.model_validate({**EXTRACCION, "que_cambia": [{"descripcion": "x", "cita_id": "c9"}]})
    with pytest.raises(ValidationError):  # frase sin cita
        FichaTraducida.model_validate(ficha(resumen=[{"texto": "x", "cita_ids": []}]))
    # "aprobado" con errores no es aprobado
    assert Auditoria.model_validate({**RECHAZADA, "aprobado": True}).aprobado is False


def test_esquema_json_para_la_api():
    s = esquema_json(FichaTraducida)
    texto = json.dumps(s)
    assert "minItems" not in texto and "maximum" not in texto
    assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])


# ------------------------------------------------------------ camino feliz

def test_cadena_completa_y_aislamiento_del_traductor():
    m = MotorFalso()
    r = generar(m)
    assert r.estado == "aprobada" and r.intentos_traductor == 1
    assert [p for p, _ in m.pedidos] == ["extractor", "traductor", "auditor"]
    modelos = {p: params["model"] for p, params in m.pedidos}
    assert modelos == {"extractor": "barato-x", "traductor": "principal-y", "auditor": "barato-x"}
    # El Traductor nunca ve el texto legal crudo: solo el JSON del paso 1.
    _, params_trad = next(x for x in m.pedidos if x[0] == "traductor")
    crudo = json.dumps(params_trad, ensure_ascii=False)
    assert "ARTÍCULO 1°" not in crudo and '"type": "document"' not in crudo
    assert "<extraccion>" in params_trad["messages"][0]["content"]
    assert "motosierra" in params_trad["system"]  # guía de estilo aplicada
    # El Auditor recibe las citas del paso 1, no el documento entero.
    _, params_aud = next(x for x in m.pedidos if x[0] == "auditor")
    assert "ARTÍCULO 2°" not in json.dumps(params_aud, ensure_ascii=False)
    assert "rige desde el 1° de enero de 2027" in params_aud["messages"][0]["content"]
    assert len(r.llamadas) == 3 and all(x["usd"] == 0 for x in r.llamadas)  # modelos sin precio


def test_modelos_por_variable_de_entorno(monkeypatch):
    monkeypatch.setenv(cadena.ENV_BARATO, "modelo-env-barato")
    monkeypatch.setenv(cadena.ENV_PRINCIPAL, "modelo-env-principal")
    aj = cadena.ajustes()
    assert (aj.modelo_barato, aj.modelo_principal) == ("modelo-env-barato", "modelo-env-principal")
    monkeypatch.delenv(cadena.ENV_BARATO)
    monkeypatch.delenv(cadena.ENV_PRINCIPAL)
    aj = cadena.ajustes()
    assert aj.modelo_barato == "claude-haiku-5-5" and aj.modelo_principal == "claude-opus-5-5"
    assert aj.max_caracteres == 50_000 and aj.reintentos == 1


# ------------------------------------------------------- freno: reintentos

def test_reintento_unico_con_feedback():
    m = MotorFalso(auditor=[RECHAZADA, APROBADA])
    r = generar(m)
    assert r.estado == "aprobada" and r.intentos_traductor == 2
    segundo = [params for p, params in m.pedidos if p == "traductor"][1]
    assert "no dice eso" in segundo["messages"][0]["content"]


def test_dos_rechazos_va_a_revision_manual_sin_tercer_intento():
    m = MotorFalso(auditor=[RECHAZADA])
    r = generar(m)
    assert r.estado == "revision_manual" and r.intentos_traductor == 2
    assert m.cuantos("traductor") == 2 and m.cuantos("auditor") == 2
    assert r.ficha is not None and len(r.auditorias) == 2


def test_reintentos_de_config_no_pasan_de_uno(monkeypatch):
    from ingesta import config
    base = config.ingesta()
    monkeypatch.setattr(config, "ingesta", lambda: {**base, "cadena": {"reintentos_traductor": 5}})
    assert cadena.ajustes().reintentos == 1


def test_json_invalido_del_traductor_consume_el_reintento():
    m = MotorFalso(traductor=[{"titulo": "sin campos"}, ficha()])
    r = generar(m)
    assert r.estado == "aprobada" and r.intentos_traductor == 2
    assert r.auditorias[0]["origen"] == "esquema"


def test_lista_negra_rechaza_sin_llamar_al_auditor():
    mala = ficha(resumen=[{"texto": "Una medida histórica para el bolsillo.", "cita_ids": ["c1"]}])
    m = MotorFalso(traductor=[mala, ficha()])
    r = generar(m)
    assert r.estado == "aprobada"
    assert m.cuantos("auditor") == 1  # el primer intento lo frenó el control local
    assert r.auditorias[0]["errores"][0]["tipo"] == "lista_negra"


def test_validador_sin_ia_comparte_el_presupuesto(monkeypatch):
    class Res:
        def __init__(self, ok):
            self.aprobado, self.errores = ok, [] if ok else ["frase demasiado larga"]

        def feedback(self):
            return "Acortá las frases."

    resultados = [Res(False), Res(False)]
    monkeypatch.setattr(cadena, "_validador_sin_ia", lambda: (lambda f: resultados.pop(0)))
    m = MotorFalso()
    r = generar(m)
    assert r.estado == "revision_manual"
    assert m.cuantos("traductor") == 2 and m.cuantos("auditor") == 0
    assert "Acortá las frases." in [p for k, p in m.pedidos if k == "traductor"][1]["messages"][0]["content"]


# ---------------------------------------------------------- paso 1: citas

def test_cita_inventada_por_el_extractor_va_a_revision():
    mala = {**EXTRACCION, "citas": [EXTRACCION["citas"][0],
                                    {"id": "c2", "texto": "esto no figura en el documento oficial"}]}
    m = MotorFalso(extractor=[mala])
    r = generar(m)
    assert r.estado == "revision_manual" and "c2" in r.motivo
    assert m.cuantos("traductor") == 0


def test_respuesta_cortada_o_rechazada():
    m = MotorFalso(extractor=[msg(EXTRACCION, stop="max_tokens")])
    assert generar(m).estado == "revision_manual"
    m = MotorFalso(extractor=[msg("", stop="refusal")])
    assert "rechazó" in generar(m).motivo


# ---------------------------------------------------------- freno: tamaño

def test_dividir_por_articulos_sin_perder_texto():
    texto = "".join(f"ARTÍCULO {i}°.- " + "texto " * 30 + "\n" for i in range(1, 40))
    trozos = cadena.dividir(texto, 1000)
    assert all(len(t) <= 1000 for t in trozos) and "".join(trozos) == texto
    assert all(t.lstrip().startswith("ARTÍCULO") for t in trozos)
    assert cadena.dividir("corto", 1000) == ["corto"]
    sin_secciones = "a" * 2500
    assert "".join(cadena.dividir(sin_secciones, 1000)) == sin_secciones


def test_norma_larga_se_divide_y_se_unen_las_citas():
    aj = cadena.Ajustes(modelo_barato="b", modelo_principal="p", max_caracteres=120)  # DOC tiene 188: dos artículos
    parte1 = {**EXTRACCION, "montos_y_plazos": [], "grupos_afectados": [],
              "que_cambia": [EXTRACCION["que_cambia"][0]], "citas": [EXTRACCION["citas"][0]]}
    parte2 = {**EXTRACCION, "que_cambia": [{"descripcion": "vigencia", "cita_id": "c2"}],
              "montos_y_plazos": [], "grupos_afectados": [], "citas": [EXTRACCION["citas"][1]]}
    m = MotorFalso(extractor=[parte1, parte2],
                   traductor=[ficha(resumen=[{"texto": "Sube el mínimo.", "cita_ids": ["s1-c1"]}],
                                    que_cambia=[{"texto": "Rige en 2027.", "cita_ids": ["s2-c2"]}],
                                    a_quien_afecta=[], montos_y_plazos=[],
                                    preguntas=[])])
    r = generar(m, aj=aj)
    assert m.cuantos("extractor") == 2
    assert {c["id"] for c in r.extraccion["citas"]} == {"s1-c1", "s2-c2"}
    for paso, params in m.pedidos:
        if paso == "extractor":
            assert len(params["messages"][0]["content"][0]["source"]["data"]) <= aj.max_caracteres
    assert r.estado == "aprobada"


def test_demasiadas_secciones_no_llama_a_la_api():
    aj = cadena.Ajustes(modelo_barato="b", modelo_principal="p", max_caracteres=50_000, max_secciones=4)
    enorme = "".join(f"ARTÍCULO {i}°.- " + "x" * 1000 + "\n" for i in range(260))  # > 250.000
    m = MotorFalso()
    r = generar(m, texto=enorme, aj=aj)
    assert r.estado == "revision_manual" and "No se llamó a la API" in r.motivo
    assert m.pedidos == []


# ------------------------------------------------------------ freno: caché

def test_cache_por_hash_no_paga_dos_veces():
    m = MotorFalso()
    r1 = generar(m, usar_cache=True)
    assert r1.estado == "aprobada" and len(m.pedidos) == 3
    assert cadena.ruta_cache(cadena.sha256(DOC)).exists()
    r2 = generar(m, usar_cache=True)
    assert r2.desde_cache and r2.estado == "aprobada" and r2.llamadas == []
    assert len(m.pedidos) == 3  # ninguna llamada nueva


def test_cache_reutiliza_la_extraccion():
    texto = DOC + "\nARTÍCULO 3°.- De forma.\n"
    h = cadena.sha256(texto)
    cadena.guardar_cache(h, {"extraccion": EXTRACCION})
    m = MotorFalso()
    r = generar(m, texto=texto, usar_cache=True)
    assert r.estado == "aprobada" and m.cuantos("extractor") == 0


def test_revision_manual_tambien_queda_en_cache():
    texto = DOC + "\nARTÍCULO 4°.- Comuníquese.\n"
    m = MotorFalso(auditor=[RECHAZADA])
    assert generar(m, texto=texto, usar_cache=True).estado == "revision_manual"
    n = len(m.pedidos)
    assert generar(m, texto=texto, usar_cache=True).desde_cache and len(m.pedidos) == n


# --------------------------------------------------------------- auditor

def test_auditor_controles_locales():
    ext = Extraccion.model_validate(EXTRACCION)
    f = FichaTraducida.model_validate(ficha(
        que_cambia=[{"texto": "Llega la motosierra al mínimo.", "cita_ids": ["c7"]}]))
    errores = auditor.controles_locales(f, ext, ["motosierra"])
    assert {e.tipo for e in errores} == {"cita_invalida", "lista_negra"}
    llamado = []
    a = auditor.auditar(f, ext, lambda p: llamado.append(p), "b", lista_negra=["motosierra"])
    assert a.aprobado is False and llamado == []


def test_auditor_llama_al_modelo_si_pasa_los_controles():
    ext = Extraccion.model_validate(EXTRACCION)
    f = FichaTraducida.model_validate(ficha())
    pedidos = []
    a = auditor.auditar(f, ext, lambda p: pedidos.append(p) or Auditoria(**APROBADA), "barato",
                        guia_estilo="GUIA", lista_negra=[])
    assert a.aprobado and pedidos[0]["model"] == "barato"
    assert "GUIA" in pedidos[0]["system"]
    assert pedidos[0]["output_config"]["format"]["type"] == "json_schema"


# ---------------------------------------------------------- guía de estilo

def test_lista_negra_desde_la_guia(tmp_path):
    g = ("# Guía\n\n## 1. Tono\n- frases cortas\n\n"
         "## 2. Lista negra de jerga jurídica\n"
         "- sustitúyese / sustitúyase → se reemplaza por — aparece en 8 normas\n"
         "- `motosierra` → recorte\n"
         "- **casta**: no usar\n\n"
         "## 3. Ejemplos dorados\n- esto no es lista negra\n")
    assert guia.lista_negra_de(g) == ["casta", "motosierra", "sustituyase", "sustituyese"]
    assert guia.lista_negra_de(None) == []
    # Sin el archivo, quedan las palabras valorativas de siempre.
    assert "historica" in guia.lista_negra(tmp_path / "no-existe.md")
    assert guia.encontrar("Sustitúyese el artículo 3", ["sustituyese"]) == ["sustituyese"]
    assert guia.encontrar("Una justicia rápida", ["justa"]) == []  # palabra completa


def test_sin_guia_de_estilo_la_cadena_sigue(monkeypatch):
    monkeypatch.setattr(guia, "RUTA", guia.RUTA.parent / "no-existe-guia.md")
    m = MotorFalso()
    r = cadena.generar("Decreto 1/2026", DOC, motor=m, aj=AJ, usar_cache=False)
    assert r.estado == "aprobada"
    _, params = next(x for x in m.pedidos if x[0] == "traductor")
    assert "<guia_estilo>" not in params["system"]


# ---------------------------------------------- integración con datos/fichas

def _item(id_externo):
    return Item(fuente="boletin_oficial", id_externo=id_externo, tipo="norma_vigente",
                titulo="Decreto 1/2026", fecha="2026-12-01", url="https://ejemplo.gob.ar/d1",
                jurisdiccion=Jurisdiccion(), norma="Decreto 1/2026", texto=DOC)


def test_procesar_item_guarda_ficha_compatible_con_la_app():
    from ingesta import fichas
    from piloto import automaticas
    r = almacen.guardar_item(_item("cadena-1"))
    m = MotorFalso(traductor=[ficha(preguntas=[
        {"pregunta": f"P{d}", "opciones": ["a", "b", "c", "d"], "indice_correcta": 0,
         "cita_id": "c1", "dificultad": d} for d in ("facil", "media", "dificil")])])
    estado = cadena.procesar_item(r, motor=m, aj=AJ)
    assert estado == "en_revision_humana"
    f = fichas.leer_ficha(r["id"])
    assert f["estado"] == "en_revision_humana" and f["cadena"]["intentos_traductor"] == 1
    assert f["metricas"]["porcentaje_con_cita"] == 100.0
    assert almacen.buscar(r["id"])["estado"] == "en_revision_humana"
    app = automaticas.convertir(f, almacen.buscar(r["id"]), temas={})
    assert app is not None and len(app["preguntas"]) == 3


def test_procesar_item_rechazado_queda_para_revision_manual():
    from ingesta import fichas
    from piloto import automaticas
    r = almacen.guardar_item(_item("cadena-2"))
    m = MotorFalso(auditor=[RECHAZADA])
    assert cadena.procesar_item(r, motor=m, aj=AJ) == "revision_manual"
    f = fichas.leer_ficha(r["id"])
    assert f["estado"] == "revision_manual" and f["alertas"]
    assert "Auditoría automática" in fichas.ruta(r["id"], "md").read_text()
    item = almacen.buscar(r["id"])
    assert item["estado"] == "revision_manual" and item["motivo"]
    assert automaticas.convertir(f, item, temas={}) is None  # no llega a la app


def test_procesar_sin_credenciales_no_falla(monkeypatch, capsys):
    from ingesta import __main__ as cli
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    llamado = []
    monkeypatch.setattr(cadena, "ejecutar", lambda *a, **k: llamado.append(1))
    cli.procesar(SimpleNamespace(esperar=0))
    assert llamado == [] and "se omite" in capsys.readouterr().out


def test_texto_anterior_va_al_extractor_como_contexto_no_citable():
    m = MotorFalso()
    generar(m, contexto="ARTÍCULO 5° (texto vigente): El mínimo es de PESOS QUINIENTOS MIL.")
    _, ext = m.pedidos[0]
    bloques = ext["messages"][0]["content"]
    assert bloques[0]["type"] == "document" and "QUINIENTOS" not in bloques[0]["source"]["data"]
    assert "<texto_anterior>" in bloques[1]["text"] and "QUINIENTOS" in bloques[1]["text"]
    _, trad = next(x for x in m.pedidos if x[0] == "traductor")
    assert "QUINIENTOS" not in json.dumps(trad, ensure_ascii=False)


def test_ejemplo_concreto_va_despues_de_a_quien_afecta_y_sin_cita():
    ext = Extraccion.model_validate(EXTRACCION)
    f = FichaTraducida.model_validate(ficha(ejemplo_concreto="Caso hipotético: una persona que cobra un sueldo."))
    bloques = cadena.a_bloques(f, ext)
    titulos = [b["texto"].strip() for b in bloques if b["texto"].startswith("## ")]
    assert titulos.index("## Un ejemplo concreto") == titulos.index("## A quién afecta") + 1
    from ingesta import metricas
    assert metricas.cobertura_citas(bloques)["porcentaje_con_cita"] == 100.0
    mala = FichaTraducida.model_validate(ficha(ejemplo_concreto="Caso hipotético con motosierra."))
    assert [e.tipo for e in auditor.controles_locales(mala, ext, ["motosierra"])] == ["lista_negra"]


def test_lista_negra_de_la_guia_real_si_esta():
    if not guia.RUTA.exists():
        pytest.skip("prompts/guia_estilo.md todavía no está en esta rama")
    assert len(guia.lista_negra_de(guia.texto())) >= 10
