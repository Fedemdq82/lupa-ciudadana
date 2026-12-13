"""Validación determinística de fichas (guardian/validacion.py): sin IA ni red."""
import pytest

from guardian import validacion as v

GUIA_TABLA = """# Guía de estilo

## 1. Reglas mecánicas
Oraciones de menos de 18 palabras. Nada de "inciso" acá: esto no es la lista.

## 2. Lista negra de jerga jurídica

| Término prohibido | Reemplazo en lenguaje común |
|---|---|
| **sustitúyase** / sustitúyese | se cambia |
| derógase | se elimina |
| `erogación` | gasto |
| alícuota | porcentaje |
| inciso (de un artículo) | punto |
| a los efectos de | para |

### Notas de la lista
- devengar → generar

## 3. Ejemplos dorados
| erróneo | no debe entrar |
|---|---|
| plexo normativo | conjunto de normas |
"""

GUIA_VINETAS = """## Lista negra
- **erogación** → gasto
- alícuota: porcentaje
1) a los efectos de — para
* ut supra
## Otra cosa
- inciso → punto
"""

FICHA_CLARA = (
    "# Qué cambia\n"
    "La ciudad sube la tasa de la basura. Desde marzo, cada casa paga un poco más por mes. "
    "El dinero va a comprar camiones nuevos.\n"
    "# A quién afecta\n"
    "A todos los dueños de casas y locales. Los jubilados con una sola casa no pagan el aumento.\n"
    "# Un ejemplo concreto\n"
    "Si hoy pagás mil pesos, en marzo vas a pagar mil doscientos. La boleta llega igual que siempre."
)

FICHA_COMPLEJA = (
    "La presente normativa establece que las erogaciones correspondientes a la contraprestación "
    "por la prestación de servicios de recolección domiciliaria de residuos sólidos urbanos serán "
    "determinadas conforme a la alícuota diferencial establecida por la autoridad de aplicación "
    "competente, considerando las características socioeconómicas, catastrales y urbanísticas "
    "particulares de cada contribuyente, de acuerdo con la reglamentación complementaria vigente "
    "que oportunamente dicte el departamento ejecutivo municipal."
)


# ---------------------------------------------------------------- parser

def test_parsea_tabla_con_variantes_y_limpia_marcas():
    ln = v.parsear_lista_negra(GUIA_TABLA)
    assert ln["sustitúyase"] == "se cambia"
    assert ln["sustitúyese"] == "se cambia"
    assert ln["erogación"] == "gasto"
    assert ln["inciso"] == "punto"           # saca la aclaración entre paréntesis
    assert ln["a los efectos de"] == "para"
    assert ln["devengar"] == "generar"       # subtítulo dentro de la sección
    assert "plexo normativo" not in ln       # otra sección de nivel 2: ya no es lista negra
    assert "Término prohibido" not in ln     # encabezado de la tabla


def test_parsea_vinetas_con_distintas_flechas():
    ln = v.parsear_lista_negra(GUIA_VINETAS)
    assert ln == {"erogación": "gasto", "alícuota": "porcentaje",
                  "a los efectos de": "para", "ut supra": None}


def test_parsea_formato_de_la_guia_de_estilo():
    # Formato acordado para prompts/guia_estilo.md: variantes, flecha y nota tras " — ".
    guia = ("## 2. Lista negra de jerga jurídica\n\n"
            "- sustitúyese / sustitúyase → se reemplaza por — aparece en 8 normas\n"
            "- erogación → gasto\n"
            "- a los efectos de → para — aparece en 3 normas\n\n"
            "## 3. Ejemplos dorados\n- antes → después\n")
    assert v.parsear_lista_negra(guia) == {
        "sustitúyese": "se reemplaza por", "sustitúyase": "se reemplaza por",
        "erogación": "gasto", "a los efectos de": "para"}


def test_sin_seccion_devuelve_vacio():
    assert v.parsear_lista_negra("# Guía\nNada de listas.") == {}


def test_cargar_lista_negra_archivo_inexistente(tmp_path):
    assert v.cargar_lista_negra(tmp_path / "no_existe.md") == {}


def test_cargar_lista_negra_desde_archivo(tmp_path):
    p = tmp_path / "guia_estilo.md"
    p.write_text(GUIA_TABLA, encoding="utf-8")
    assert v.cargar_lista_negra(p)["derógase"] == "se elimina"


# ------------------------------------------------------- lista negra

def test_detecta_sin_importar_tildes_mayusculas_ni_plural():
    ln = v.parsear_lista_negra(GUIA_TABLA)
    hallados = v.buscar_prohibidas("DEROGASE la tasa. Los Incisos 2 y 3 cambian. A los  efectos de pagar.", ln)
    por_termino = {h["termino"]: h for h in hallados}
    assert set(por_termino) == {"derógase", "inciso", "a los efectos de"}
    assert por_termino["inciso"]["reemplazo"] == "punto"


def test_no_confunde_palabras_que_contienen_el_termino():
    ln = {"ley": None, "inciso": "punto"}
    assert v.buscar_prohibidas("La leyenda dice que es incisivo.", ln) == []


# ------------------------------------------------------- legibilidad

@pytest.mark.parametrize("palabra,silabas", [
    ("ley", 1), ("hoy", 1), ("y", 1), ("que", 1), ("país", 2), ("caos", 2), ("leer", 2),
    ("aire", 2), ("canción", 2), ("río", 2), ("cigüeña", 3), ("reúne", 3),
    ("alícuota", 4), ("poesía", 4), ("averiguáis", 4), ("municipalidad", 6),
])
def test_silabas(palabra, silabas):
    assert v.contar_silabas(palabra) == silabas


def test_oraciones_respetan_abreviaturas_numeros_y_vinetas():
    texto = "El art. 5 cambia. Ahora cuesta $ 1.500 por mes! ¿Quién paga?\n- Los vecinos\n# Qué cambia"
    assert v.dividir_oraciones(texto) == [
        "El art. 5 cambia.", "Ahora cuesta $ 1.500 por mes!", "¿Quién paga?", "Los vecinos", "Qué cambia"]


def test_limpia_notas_al_pie_y_enlaces():
    oraciones = v.dividir_oraciones("Sube la tasa.[^1] Ver [el boletín](https://boletin.gob.ar/x).")
    assert oraciones == ["Sube la tasa.", "Ver el boletín."]


def test_formula_flesch_szigriszt():
    # 2 oraciones, 6 palabras, 9 sílabas: 206,835 − 62,3·9/6 − 6/2
    lg = v.legibilidad("La casa es linda. Hoy sale.")
    assert (lg["oraciones"], lg["palabras"], lg["silabas"]) == (2, 6, 9)
    assert lg["flesch_szigriszt"] == round(206.835 - 62.3 * 9 / 6 - 3, 1)


@pytest.mark.parametrize("indice,escala", [
    (30, "muy difícil"), (50, "algo difícil"), (60, "normal"), (70, "bastante fácil"), (90, "muy fácil")])
def test_escala_inflesz(indice, escala):
    assert v.escala_inflesz(indice) == escala


def test_texto_sin_palabras():
    assert v.legibilidad("123 456")["flesch_szigriszt"] is None


# ------------------------------------------------------------ ficha

def test_ficha_clara_aprueba():
    r = v.validar_ficha(FICHA_CLARA, v.parsear_lista_negra(GUIA_TABLA))
    assert r.aprobado, r.errores
    assert r.feedback() == ""
    assert r.legibilidad["flesch_szigriszt"] >= 55


def test_ficha_compleja_rechaza_y_explica():
    r = v.validar_ficha(FICHA_COMPLEJA, v.parsear_lista_negra(GUIA_TABLA))
    assert not r.aprobado
    assert any(e.startswith("Lista negra") for e in r.errores)
    assert any(e.startswith("Oraciones largas") for e in r.errores)
    assert any(e.startswith("Legibilidad baja") for e in r.errores)
    fb = r.feedback()
    assert "«erogación»" in fb and "«gasto»" in fb
    assert "«alícuota»" in fb and "«porcentaje»" in fb
    assert "Partí esta oración" in fb


def test_solo_jerga_rechaza_aunque_sea_legible():
    texto = FICHA_CLARA + " Derógase la tasa vieja."
    r = v.validar_ficha(texto, v.parsear_lista_negra(GUIA_TABLA))
    assert not r.aprobado
    assert r.errores == ["Lista negra: «derógase»"]


def test_umbrales_configurables():
    estricto = v.Umbrales(max_palabras_por_oracion=5, min_flesch_szigriszt=95)
    r = v.validar_ficha(FICHA_CLARA, {}, estricto)
    assert not r.aprobado


def test_texto_corto_no_rechaza_por_indice():
    r = v.validar_ficha("Sube la alícuota municipal.", {})
    assert r.aprobado
    assert any("orientativo" in a for a in r.avisos)


def test_ficha_vacia_rechaza():
    r = v.validar_ficha({"titulo": "  "}, {})
    assert not r.aprobado and r.errores == ["La ficha está vacía."]


def test_sin_lista_negra_avisa_y_no_rompe(monkeypatch, tmp_path):
    monkeypatch.setattr(v, "GUIA_ESTILO", tmp_path / "no_existe.md")
    r = v.validar_ficha(FICHA_CLARA)
    assert r.aprobado
    assert any("lista negra" in a for a in r.avisos)


# ------------------------------------------ formas de la ficha que llegan

def test_ficha_en_formato_bloques_actual():
    ficha = {"titulo": "Tasa", "url_oficial": "https://x", "bloques": [
        {"texto": "Derógase la tasa. ", "citas": [{"texto_citado": "erogación"}]}]}
    assert v.texto_de_ficha(ficha) == "Derógase la tasa. "


def test_ficha_dict_ignora_citas_ids_preguntas_y_revision_experta():
    ficha = {
        "titulo": "Sube la tasa",
        "que_cambia": [{"texto": "Cada casa paga más.", "cita_ids": ["c1", "c2"]}],
        "medidas": "Se compran camiones.",
        "url_oficial": "https://boletin",
        "puntos_revision_experta": ["Revisar la alícuota del inciso 3."],
        "preguntas": [{"pregunta": "¿Cuánto sube?", "opciones": ["a", "b"]}],
    }
    texto = v.texto_de_ficha(ficha)
    assert "Cada casa paga más." in texto and "Se compran camiones." in texto
    for fuera in ("c1", "https", "alícuota", "¿Cuánto sube?"):
        assert fuera not in texto


def test_ficha_modelo_pydantic_o_similar():
    class Modelo:
        def model_dump(self):
            return {"titulo": "Tasa", "resumen": [{"texto": "Erogación nueva.", "cita_ids": ["c9"]}]}

    r = v.validar_ficha(Modelo(), {"erogación": "gasto"})
    assert not r.aprobado and r.prohibidas[0]["termino"] == "erogación"


# ------------------------------------------- reintento del Traductor

def test_traducir_validado_reintenta_una_vez_con_feedback():
    recibidos = []

    def traductor(feedback):
        recibidos.append(feedback)
        return FICHA_COMPLEJA if feedback is None else FICHA_CLARA

    ficha, r, usados = v.traducir_validado(traductor, lista_negra=v.parsear_lista_negra(GUIA_TABLA))
    assert ficha == FICHA_CLARA and r.aprobado and usados == 1
    assert recibidos[0] is None and "«erogación»" in recibidos[1]


def test_traducir_validado_respeta_el_tope_y_devuelve_rechazada():
    llamadas = []

    def traductor(feedback):
        llamadas.append(feedback)
        return FICHA_COMPLEJA

    ficha, r, usados = v.traducir_validado(traductor, lista_negra={"erogación": "gasto"})
    assert len(llamadas) == 2 and usados == 1 and not r.aprobado


def test_traducir_validado_sin_reintentos():
    llamadas = []
    v.traducir_validado(lambda fb: llamadas.append(fb) or FICHA_COMPLEJA, reintentos=0, lista_negra={})
    assert llamadas == [None]


def test_aprobada_al_primer_intento_no_reintenta():
    llamadas = []
    _, r, usados = v.traducir_validado(lambda fb: llamadas.append(fb) or FICHA_CLARA, lista_negra={})
    assert r.aprobado and usados == 0 and llamadas == [None]


# ------------------------------------------------------------------ CLI

def test_cli(tmp_path, capsys):
    buena, mala = tmp_path / "buena.md", tmp_path / "mala.json"
    buena.write_text(FICHA_CLARA, encoding="utf-8")
    mala.write_text('{"resumen": "' + FICHA_COMPLEJA + '"}', encoding="utf-8")
    assert v.main([str(buena)]) == 0
    assert v.main([str(buena), str(mala)]) == 1
    salida = capsys.readouterr().out
    assert "buena.md: APROBADA" in salida and "mala.json: RECHAZADA" in salida
