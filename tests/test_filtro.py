"""Filtro de publicaciones administrativas o de forma (ingesta/filtro.py)."""
import csv
import json
from types import SimpleNamespace

from ingesta import almacen, clasificar, filtro
from ingesta.modelo import Item

PLANTILLA = """Ciudad de Buenos Aires, 04/12/2026
VISTO el Expediente EX-2026-1-APN, la Ley N° 27.541 que establece el régimen de tarifas, y
CONSIDERANDO:
Que la Ley citada fija impuestos y precios.
Que corresponde dictar el presente acto.
Por ello,
EL MINISTRO DE ECONOMÍA
RESUELVE:
ARTÍCULO 1°.- {cuerpo}
ARTÍCULO 2°.- Comuníquese, publíquese, dese a la DIRECCIÓN NACIONAL DEL REGISTRO OFICIAL y archívese.
"""


def _norma(id_ext, cuerpo=None, rubro="RESOLUCIONES", fuente="boletin_oficial", texto=None,
           sumario=None, tipo="norma_vigente", **extra):
    if texto is None and cuerpo is not None:
        texto = PLANTILLA.format(cuerpo=cuerpo)
    return Item(fuente=fuente, id_externo=id_ext, tipo=tipo, titulo=f"Resolución {id_ext}/2026 - MINISTERIO",
                fecha="2026-12-04", url=f"https://ejemplo.gob.ar/{id_ext}", norma=f"Resolución {id_ext}/2026",
                organismo="MINISTERIO DE ECONOMÍA", texto=texto, sumario_oficial=sumario,
                extra={"rubro": rubro, **extra})


def _eval(item):
    return filtro.evaluar(item.to_dict())


# ------------------------------------------------------------ lectura

def test_parte_dispositiva_salta_visto_y_considerandos():
    t = PLANTILLA.format(cuerpo="Desígnase a Juan Pérez como Director.")
    assert filtro.parte_dispositiva(t).startswith("Desígnase a Juan Pérez")


def test_parte_dispositiva_de_resolucion_sintetizada():
    t = ("RESOL-2026-1095-APN-ENACOM#JGM FECHA 04/12/2026\nEl Interventor del ENTE NACIONAL DE "
         "COMUNICACIONES ha resuelto: 1 - INSCRIBIR a la firma X S.A. en el Registro de Servicios TIC.")
    assert filtro.parte_dispositiva(t).startswith("INSCRIBIR a la firma")


def test_encabezados_de_articulo_con_variantes():
    for t in ["ARTÍCULO 1°.- Fíjase", "Art. 1º: Fíjase", "1º. Fíjase", "ARTÍTULO 1°: Fíjase",
              "I. Fíjase", "1.- Fíjase", "1 - Fíjase"]:
        assert filtro.RE_ENCABEZADO_ART.sub("", t, count=1) == "Fíjase", t


def test_resumen_en_una_linea_no_corta_en_abreviaturas():
    item = _norma("7", "Autorízase al Sr. Ministro a viajar a Madrid. Los gastos se imputan a la partida.")
    linea = filtro.resumen(item.to_dict())
    assert "\n" not in linea
    assert linea.endswith("viajar a Madrid.")
    assert linea.startswith("Resolución 7/2026 (MINISTERIO DE ECONOMÍA): Autorízase al Sr.")


# ------------------------------------------------------------ reglas fijas

def test_designacion_se_descarta():
    d = _eval(_norma("1", "Desígnase, con carácter transitorio, a partir del 1° de septiembre de 2026, "
                          "a la señora Ana Gómez como Directora."))
    assert d.decision == "descartar" and d.motivo == "Nombramiento"


def test_variantes_de_forma_se_descartan():
    casos = {
        "Dase por designado al contador Santiago Torres.": "Nombramiento",
        "Acéptase la renuncia presentada por el señor Luis Díaz.": "Renuncia",
        "Rectifícase el artículo 2° de la Resolución N° 45/2026.": "Corrección de un error",
        "Prorrógase, a partir del 9 de octubre de 2026 y por el término de CIENTO OCHENTA (180) "
        "días hábiles, la designación transitoria de Juan Pérez.": "Prórroga de una designación",
        "Danse por prorrogadas las designaciones transitorias del Anexo.": "Prórroga de una designación",
        "Recházase el recurso jerárquico interpuesto por la firma X S.A.": "Recurso de un particular",
    }
    for i, (cuerpo, motivo) in enumerate(casos.items()):
        d = _eval(_norma(f"v{i}", cuerpo))
        assert (d.decision, d.motivo) == ("descartar", motivo), cuerpo


def test_frases_de_fondo_pasan_siempre():
    for i, cuerpo in enumerate([
        "Establécese que los usuarios podrán darse de baja por internet.",
        "Modifícase la Ley N° 20.628 de Impuesto a las Ganancias.",
        "Fíjase en PESOS CIEN MIL ($100.000) el monto mínimo.",
        "Créase el Registro Nacional de Cuidadores.",
        "Derógase la Resolución N° 12/2020.",
        "Sustitúyese el artículo 9° del Decreto N° 50/2019.",
    ]):
        d = _eval(_norma(f"p{i}", cuerpo))
        assert d.decision == "pasa", cuerpo


def test_regla_especifica_de_descarte_gana_a_la_general_de_pasa():
    d = _eval(_norma("o1", "Modifícase el organigrama de la Dirección de Compras."))
    assert d.decision == "descartar" and "Estructura interna" in d.motivo


def test_considerandos_no_cuentan_para_la_regla():
    # El VISTO habla de tarifas e impuestos, pero lo que manda es un nombramiento.
    d = _eval(_norma("c1", "Desígnase a Juan Pérez."))
    assert d.decision == "descartar"
    assert "precios" not in d.senales and "impuestos" not in d.senales


def test_sumario_del_boletin_nacional_decide_si_no_hay_texto_claro():
    item = _norma("s1", texto="Texto sin fórmula dispositiva reconocible. " * 20, rubro="DECRETOS",
                  sumario="DECTO-2026-1445-APN-PTE - Designación.")
    assert _eval(item).motivo == "Nombramiento"


def test_leyes_pasan_siempre_y_es_dnu_solo_vale_en_decretos():
    ley = _eval(_norma("l1", "Desígnase la avenida con el nombre de un prócer.", rubro="LEY"))
    assert ley.decision == "pasa"
    dnu = _eval(_norma("d1", "Desígnase al Jefe de Gabinete.", rubro="DECRETOS", es_dnu=True))
    assert dnu.decision == "pasa"
    # Una resolución que cita un DNU en el VISTO no se salva por eso.
    res = _eval(_norma("d2", "Desígnase a Juan Pérez.", rubro="RESOLUCIONES", es_dnu=True))
    assert res.decision == "descartar"


def test_rubro_de_edictos_se_descarta():
    d = _eval(_norma("e1", texto="POR 1 DÍA - FIDEICOMISO X. Se hace saber que por Expediente N° 1 " * 10,
                     rubro="SOCIEDADES", fuente="boletin_tucuman"))
    assert d.decision == "descartar" and d.regla == "rubro: sociedades"


def test_fideicomiso_de_una_comuna_no_se_archiva_aunque_sea_edicto():
    item = Item(fuente="boletin_tucuman", id_externo="f1", tipo="norma_vigente",
                titulo="FIDEICOMISO FONDO FIDUCIARIO COMUNA DE RACO", fecha="2026-12-10",
                url="https://ejemplo.gob.ar/f1", texto="POR 1 DÍA - FIDEICOMISO. Se hace saber que... " * 10,
                extra={"rubro": "SOCIEDADES"})
    d = _eval(item)
    assert d.decision == "pasa" and d.motivo == "Fideicomiso con fondos públicos"


def test_rescate_aviso_con_audiencia_publica_no_se_descarta():
    texto = ("El ENTE NACIONAL REGULADOR DEL GAS convoca a audiencia pública para tratar el "
             "cuadro tarifario de transición de las distribuidoras. " * 5)
    d = _eval(_norma("a1", texto=texto, rubro="AVISOS OFICIALES"))
    assert d.decision == "duda" and "audiencia publica" in d.motivo


# ------------------------------------------------------------ puntaje de impacto

def test_puntaje_de_impacto_cuenta_grupos_no_repeticiones():
    p, s = filtro.puntaje_impacto("Fíjase la tarifa del boleto de transporte en $500 y la tarifa social.")
    assert set(s) == {"plata", "precios", "servicios"} and p == 3


def test_duda_sin_senales_se_archiva_y_con_senales_va_a_la_ia():
    sin = _eval(_norma("i1", "Autorízase la implementación del concurso de cortometrajes de animación."))
    assert sin.decision == "descartar" and sin.regla == "puntaje de impacto"
    con = _eval(_norma("i2", "Autorízase el incremento del 5,77% de los valores que abona la obra social "
                             "a los prestadores de salud."))
    assert con.decision == "duda" and con.puntaje >= 2


def test_sin_texto_no_se_descarta_a_ciegas():
    d = _eval(_norma("t1", texto="DGC", rubro="RESOLUCIONES", fuente="boletin_tucuman"))
    assert d.decision == "duda" and "Sin texto" in d.motivo


def test_proyectos_de_ley_no_pasan_por_el_filtro():
    proyecto = _norma("h1", "Desígnase...", fuente="hcdn", tipo="proyecto_en_tramite").to_dict()
    consulta = _norma("h2", "Desígnase...", tipo="consulta_publica").to_dict()
    assert not filtro.aplica(proyecto) and not filtro.aplica(consulta)


# ------------------------------------------------------------ archivo

def test_filtrar_archiva_con_motivo_y_no_borra():
    r = almacen.guardar_item(_norma("ar1", "Acéptase la renuncia presentada por el señor Luis Díaz."))
    siguen = filtro.filtrar([r])
    assert siguen == []
    guardado = almacen.buscar(r["id"])
    assert guardado["estado"] == "archivado"
    assert guardado["archivo"]["motivo"] == "Renuncia" and guardado["archivo"]["decidio"] == "reglas"
    assert guardado["texto"]  # el item sigue entero
    with filtro.ruta_archivo("2026-12-04").open(encoding="utf-8") as f:
        filas = [row for row in csv.DictReader(f) if row["id"] == r["id"]]
    assert len(filas) == 1 and filas[0]["motivo"] == "Renuncia"
    assert "Acéptase la renuncia" in filas[0]["resumen"]


def test_filtrar_anota_la_decision_en_los_que_siguen():
    r = almacen.guardar_item(_norma("ar2", "Fíjase en $1.000 el valor del boleto mínimo."))
    (sigue,) = filtro.filtrar([r])
    assert sigue["filtro"]["decision"] == "pasa"
    assert almacen.buscar(r["id"])["filtro"]["regla"]


# ------------------------------------------------------------ con la clasificación

def _msg(categoria):
    salida = {"categoria": categoria, "subtema": "x", "importancia": 1,
              "motivo_importancia": "Trámite interno sin efecto general.", "afectados": [],
              "ambito_territorial": "nacional", "candidato_asunto": False}
    return SimpleNamespace(model="claude-haiku-5-5",
                           content=[SimpleNamespace(type="text", text=json.dumps(salida))])


def test_lo_archivado_no_se_manda_a_la_ia(monkeypatch):
    enviados = []
    monkeypatch.setattr(clasificar.lotes, "enviar", lambda etapa, sol: enviados.extend(sol) or "lote")
    desc = almacen.guardar_item(_norma("ia1", "Desígnase a Pedro Gómez como Coordinador."))
    pasa = almacen.guardar_item(_norma("ia2", "Créase el Programa Nacional de Becas."))
    clasificar.enviar()
    ids = {i for i, _, _ in enviados}
    assert pasa["id"] in ids and desc["id"] not in ids
    # La IA recibe lo que vieron las reglas, como pista.
    pedido = next(p for i, p, _ in enviados if i == pasa["id"])
    assert "filtro_sin_ia" in pedido["messages"][0]["content"]


def test_la_ia_archiva_lo_administrativo_salvo_que_las_reglas_digan_pasa():
    dudosa = almacen.guardar_item(_norma("ia3", "Autorízase el pago del subsidio a la cooperativa."))
    filtro.filtrar([dudosa])
    almacen.actualizar(almacen.buscar(dudosa["id"]), estado="clasificando")
    clasificar.manejar(dudosa["id"], {}, _msg("administrativo_rutinario"))
    r = almacen.buscar(dudosa["id"])
    assert r["estado"] == "archivado" and r["archivo"]["decidio"] == "ia"
    assert "Trámite interno" in r["archivo"]["motivo"]

    segura = almacen.guardar_item(_norma("ia4", "Derógase la Resolución N° 12/2020."))
    filtro.filtrar([segura])
    almacen.actualizar(almacen.buscar(segura["id"]), estado="clasificando")
    clasificar.manejar(segura["id"], {}, _msg("administrativo_rutinario"))
    assert almacen.buscar(segura["id"])["estado"] == "clasificado"


def test_configuracion_real_compila():
    rg = filtro.reglas()
    assert rg.descartar and rg.pasa and set(rg.impacto) == {"plata", "impuestos", "precios",
                                                            "derechos", "servicios"}
