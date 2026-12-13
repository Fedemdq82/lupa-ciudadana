"""Paso previo "texto anterior": detección por regex, recorte del artículo y
búsqueda en InfoLEG. Todo con mocks: ninguna prueba sale a internet."""
from unittest import mock

import pytest
import requests

from ingesta import fichas, http, texto_anterior as ta

NORMA_MODIFICATORIA = """ARTÍCULO 1°.- Sustitúyese el artículo 5° de la Ley N° 24.240 por el siguiente:
"ARTÍCULO 5°.- Texto nuevo del artículo."
ARTÍCULO 2°.- Derógase el inciso b) del art. 14 bis del Decreto N° 1023/01.
ARTÍCULO 3°.- Modifíquense los artículos 7º y 8º de la Ley Nº 27.430.
ARTÍCULO 4°.- Sustitúyese el artículo 2 de la presente ley.
ARTÍCULO 5°.- Comuníquese, publíquese, dése a la Dirección Nacional del Registro Oficial y archívese."""

TEXTO_ACTUALIZADO_24240 = """Ley 24.240 - Defensa del Consumidor
ARTICULO 4º — Información. El proveedor está obligado a suministrar información.
ARTICULO 5º — Protección al Consumidor. Las cosas y servicios deben ser suministrados
de forma tal que no presenten peligro alguno para la salud.
ARTICULO 5º bis — Artículo inventado para la prueba.
ARTICULO 6º — Cosas y Servicios Riesgosos."""

AJUSTES = {**ta.POR_DEFECTO}


class BuscadorFalso:
    """Devuelve textos por número de norma; si el valor es una excepción, la lanza."""

    def __init__(self, respuestas: dict):
        self.respuestas = respuestas
        self.pedidos = []

    def texto_norma(self, ref):
        self.pedidos.append(ref.norma)
        r = self.respuestas.get(ref.numero_norma)
        if isinstance(r, Exception):
            raise r
        return r


# ---------------------------------------------------------------- detección

def test_detecta_sustitucion_derogacion_y_varios_articulos():
    refs = ta.detectar_referencias(NORMA_MODIFICATORIA)
    vistos = [(r.accion, r.norma, r.articulo, r.inciso) for r in refs]
    assert vistos == [
        ("sustituye", "Ley 24240", "5", None),
        ("deroga", "Decreto 1023/2001", "14 bis", "b"),
        ("modifica", "Ley 27430", "7", None),
        ("modifica", "Ley 27430", "8", None),
    ]
    assert refs[0].cita_detectada == "Sustitúyese el artículo 5° de la Ley N° 24.240"


def test_ignora_la_presente_ley_y_textos_sin_modificaciones():
    assert ta.detectar_referencias("ARTÍCULO 1°.- Sustitúyese el artículo 2 de la presente ley.") == []
    assert ta.detectar_referencias("Apruébase el modelo de contrato que como anexo forma parte.") == []
    assert not ta.menciona_modificaciones("Apruébase el modelo de contrato.")


def test_codigos_por_nombre_y_mayusculas():
    refs = ta.detectar_referencias("SUSTITÚYESE EL ARTÍCULO 1716 DEL CÓDIGO CIVIL Y COMERCIAL DE LA NACIÓN")
    assert [(r.norma, r.articulo) for r in refs] == [("Ley 26994", "1716")]


def test_texto_corto_toma_citas_sin_verbo_y_largo_no():
    corto = "Que el artículo 3° de la Ley N° 27.430 establece el régimen vigente."
    assert ta.detectar_referencias(corto) == []
    refs = ta.detectar_referencias(corto, incluir_menciones=True)
    assert [(r.accion, r.norma, r.articulo) for r in refs] == [("menciona", "Ley 27430", "3")]
    assert ta.debe_buscar(corto, max_caracteres_corto=3000)
    assert not ta.debe_buscar("x" * 5000, max_caracteres_corto=3000)
    assert ta.debe_buscar("x" * 5000 + " Derógase el artículo 1 de la Ley 1.", 3000)


def test_tope_de_referencias():
    assert len(ta.detectar_referencias(NORMA_MODIFICATORIA, maximo=2)) == 2


# ------------------------------------------------------------------ recorte

def test_extrae_el_articulo_justo_sin_confundir_bis():
    art = ta.extraer_articulo(TEXTO_ACTUALIZADO_24240, "5")
    assert art.startswith("ARTICULO 5º — Protección al Consumidor")
    assert "salud" in art and "bis" not in art and "6º" not in art
    assert ta.extraer_articulo(TEXTO_ACTUALIZADO_24240, "5 bis") == \
        "ARTICULO 5º bis — Artículo inventado para la prueba."
    assert ta.extraer_articulo(TEXTO_ACTUALIZADO_24240, "50") is None
    assert ta.extraer_articulo("", "5") is None


def test_recorta_articulos_largos():
    largo = "ARTICULO 1º — " + "palabra " * 2000 + "\nARTICULO 2º — fin"
    art = ta.extraer_articulo(largo, "1", maximo=100)
    assert len(art) <= 104 and art.endswith("[…]")


def test_url_texto_infoleg():
    assert ta.url_texto_infoleg(638) == \
        "https://servicios.infoleg.gob.ar/infolegInternet/anexos/0-4999/638/texact.htm"
    assert "/305000-309999/305262/" in ta.url_texto_infoleg("305262")


def test_indice_local_desde_items_de_infoleg():
    items = [{"norma": "Ley 24240", "id_externo": "638", "url_texto": None},
             {"norma": "Decreto 1023/2001", "id_externo": "68396", "url_texto": "https://x/texact.htm"},
             {"norma": None, "id_externo": "1"}]
    idx = ta.indice_local(items)
    assert idx[("ley", "24240")].endswith("/638/texact.htm")
    assert idx[("decreto", "1023")] == "https://x/texact.htm"


# --------------------------------------------------------- paso completo

def test_inyecta_texto_vigente_y_marca_lo_que_no_encuentra():
    buscador = BuscadorFalso({
        "24240": (TEXTO_ACTUALIZADO_24240, "https://infoleg/24240/texact.htm"),
        "1023": None,                                     # norma no encontrada
        "27430": ("ARTICULO 1º — otro artículo", "https://infoleg/27430"),  # artículo ausente
    })
    salida = ta.buscar_textos(NORMA_MODIFICATORIA, buscador=buscador, ajustes_=AJUSTES)
    por_art = {(e.norma, e.articulo): e for e in salida}
    ok = por_art[("Ley 24240", "5")]
    assert "Protección al Consumidor" in ok.texto_vigente and ok.motivo is None
    assert ok.fuente_url == "https://infoleg/24240/texact.htm"
    assert por_art[("Decreto 1023/2001", "14 bis")].motivo == "norma no encontrada"
    assert por_art[("Ley 27430", "7")].motivo == "artículo no encontrado en el texto actualizado"
    assert por_art[("Ley 27430", "7")].texto_vigente is None


@pytest.mark.parametrize("error, motivo", [
    (requests.Timeout("lento"), "timeout"),
    (requests.ConnectionError("caído"), "sin conexión con la fuente"),
    (http.SoloDesdeArgentina("geobloqueo"), "el sitio solo acepta conexiones desde Argentina"),
    (ValueError("html raro"), "error: ValueError"),
])
def test_errores_de_busqueda_no_frenan_nada(error, motivo):
    buscador = BuscadorFalso({"24240": error, "1023": error, "27430": error})
    salida = ta.buscar_textos(NORMA_MODIFICATORIA, buscador=buscador, ajustes_=AJUSTES)
    assert len(salida) == 4
    assert all(e.texto_vigente is None and e.motivo == motivo for e in salida)


def test_tiempo_agotado_corta_las_busquedas_siguientes():
    buscador = BuscadorFalso({"24240": ta.SinTiempo("fin")})
    salida = ta.buscar_textos(NORMA_MODIFICATORIA, buscador=buscador, ajustes_=AJUSTES)
    assert buscador.pedidos == ["Ley 24240"]             # no siguió pidiendo
    assert {e.motivo for e in salida} == {"tiempo total agotado"}


def test_inactivo_o_sin_referencias_no_busca():
    buscador = BuscadorFalso({})
    assert ta.buscar_textos(NORMA_MODIFICATORIA, buscador=buscador,
                            ajustes_={**AJUSTES, "activo": False}) == []
    assert ta.buscar_textos("Apruébase el modelo.", buscador=buscador, ajustes_=AJUSTES) == []
    assert buscador.pedidos == []


def test_preparar_nunca_lanza_aunque_falle_la_deteccion():
    with mock.patch.object(ta, "detectar_referencias", side_effect=RuntimeError("bug")):
        assert ta.preparar({"id": "x"}, NORMA_MODIFICATORIA, buscador=BuscadorFalso({})) == []
    with mock.patch.object(ta, "buscar_textos", side_effect=RuntimeError("bug")):
        assert ta.preparar({"id": "x"}, NORMA_MODIFICATORIA) == []


def test_preparar_devuelve_dicts_y_contexto_para_el_extractor():
    buscador = BuscadorFalso({"24240": (TEXTO_ACTUALIZADO_24240, "https://infoleg/24240")})
    entradas = ta.preparar({"id": "bo--1"}, NORMA_MODIFICATORIA, buscador=buscador)
    assert entradas[0]["norma"] == "Ley 24240" and entradas[0]["texto_vigente"]
    contexto = ta.como_contexto(entradas)
    assert contexto.startswith("TEXTO ANTERIOR")
    assert "Artículo 5 de la Ley 24240 (sustituye)" in contexto
    assert "Decreto 1023" not in contexto                 # sin texto vigente, no va
    assert ta.como_contexto([]) is None
    assert ta.como_contexto([{"norma": "Ley 1", "articulo": "1", "texto_vigente": None}]) is None


# ------------------------------------------------------ BuscadorInfoleg

def _respuesta(url, texto="", status=200):
    r = requests.Response()
    r.status_code, r.url, r._content = status, url, texto.encode("utf-8")
    r.encoding = "utf-8"
    return r


def _ref(numero="24240", tipo="Ley"):
    return ta.Referencia(accion="sustituye", articulo="5", tipo_norma=tipo, numero_norma=numero)


def test_buscador_usa_el_indice_local():
    html = "<html><body><p>" + TEXTO_ACTUALIZADO_24240.replace("\n", "</p><p>") + "</p></body></html>"
    with mock.patch.object(http, "get", return_value=_respuesta("https://infoleg/638", html)) as g:
        b = ta.BuscadorInfoleg(sesion=mock.Mock(), indice={("ley", "24240"): "https://infoleg/638"})
        texto, url = b.texto_norma(_ref())
        b.texto_norma(_ref())                              # segunda vez sale de la caché
    assert url == "https://infoleg/638" and "ARTICULO 5º" in texto
    assert g.call_count == 1
    assert g.call_args.kwargs["timeout"] <= 10


def test_buscador_cae_al_sitio_oficial_si_no_hay_indice():
    ficha = "https://www.argentina.gob.ar/normativa/nacional/ley-24240-638"

    def falso_get(sesion, url, **kw):
        if url.endswith("/ley-24240"):
            return _respuesta(ficha, "<html>ficha</html>")  # tras la redirección
        assert url == ficha + "/texto"
        return _respuesta(url, f"<html><body><pre>{TEXTO_ACTUALIZADO_24240}</pre></body></html>")

    with mock.patch.object(http, "get", side_effect=falso_get):
        texto, url = ta.BuscadorInfoleg(sesion=mock.Mock(), indice={}).texto_norma(_ref())
    assert url == ficha + "/texto" and "Protección al Consumidor" in texto


def test_buscador_propaga_el_ultimo_error_para_informar_el_motivo():
    with mock.patch.object(http, "get", side_effect=requests.Timeout("lento")):
        b = ta.BuscadorInfoleg(sesion=mock.Mock(), indice={("ley", "24240"): "https://infoleg/638"})
        with pytest.raises(requests.Timeout):
            b.texto_norma(_ref())


def test_buscador_respeta_el_tiempo_total():
    reloj = iter([0.0, 31.0, 31.0])                       # creación, y luego ya pasaron 31 s
    with mock.patch.object(http, "get") as g:
        b = ta.BuscadorInfoleg(sesion=mock.Mock(), indice={}, tiempo_total=30,
                               reloj=lambda: next(reloj))
        with pytest.raises(ta.SinTiempo):
            b.texto_norma(_ref())
    g.assert_not_called()


def test_sesion_sin_reintentos():
    s = ta.BuscadorInfoleg._sesion_sin_reintentos()
    assert s.get_adapter("https://servicios.infoleg.gob.ar").max_retries.total == 0


# -------------------------------------------- integración con las fichas

def test_solicitud_ficha_suma_el_texto_anterior_como_texto_no_citable():
    r = {"id": "bo--1", "titulo": "Decreto 1/2026", "norma": "Decreto 1/2026", "url": "https://bo/1"}
    entradas = [{"norma": "Ley 24240", "articulo": "5", "accion": "sustituye",
                 "texto_vigente": "ARTICULO 5º — viejo", "fuente_url": "https://infoleg/638"}]
    contenido = fichas.solicitud_ficha(r, "Sustitúyese el artículo 5°...", entradas)["messages"][0]["content"]
    assert [c["type"] for c in contenido] == ["document", "text", "text"]
    assert "ARTICULO 5º — viejo" in contenido[1]["text"]
    sin = fichas.solicitud_ficha(r, "texto", None)["messages"][0]["content"]
    assert [c["type"] for c in sin] == ["document", "text"]


def test_enviar_sigue_aunque_infoleg_falle(monkeypatch):
    registro = {"id": "boletin_oficial--1", "titulo": "Decreto 1/2026", "norma": "Decreto 1/2026",
                "tipo": "norma_vigente", "jurisdiccion_clave": "nacional", "url": "https://bo/1",
                "texto": NORMA_MODIFICATORIA, "clasificacion": {"importancia": 5}}
    monkeypatch.setattr(fichas, "seleccionar", lambda: [registro])
    monkeypatch.setattr(fichas.almacen, "actualizar", lambda r, **k: r.update(k))
    enviadas = {}
    monkeypatch.setattr(fichas.lotes, "enviar", lambda paso, sol: enviadas.setdefault(paso, sol) and "lote")
    # InfoLEG caído: todos los pedidos HTTP dan timeout.
    monkeypatch.setattr(http, "get", mock.Mock(side_effect=requests.Timeout("lento")))
    monkeypatch.setattr(ta, "indice_local", lambda items=None: {})
    fichas.enviar()
    assert len(enviadas["redactar"]) == 2                 # ficha y preguntas, igual que siempre
    assert registro["estado"] == "redactando"
    ficha = fichas.leer_ficha(registro["id"])
    assert ficha["texto_anterior"][0]["motivo"] == "timeout"
    contenido = enviadas["redactar"][0][1]["messages"][0]["content"]
    assert [c["type"] for c in contenido] == ["document", "text"]  # sin texto anterior
