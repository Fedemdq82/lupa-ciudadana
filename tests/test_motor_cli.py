import sys

import pytest

from conftest import FIXTURES
from ingesta import almacen, clasificar, fichas, lotes, motor_cli
from ingesta.modelo import Item


@pytest.fixture
def motor_cli_activo(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "token-de-prueba")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("CLAUDE_BIN", str(FIXTURES / "claude_falso.py"))
    monkeypatch.setattr(motor_cli, "binario", lambda: sys.executable)
    original = motor_cli.subprocess.run

    def run(cmd, **kw):  # antepone el script falso al intérprete
        return original([cmd[0], str(FIXTURES / "claude_falso.py"), *cmd[1:]], **kw)
    monkeypatch.setattr(motor_cli.subprocess, "run", run)
    lotes.MANEJADORES.update({
        "clasificar": (clasificar.manejar, clasificar.revertir),
        "redactar": (fichas.manejar, fichas.revertir),
    })


def test_clasificacion_con_claude_code(motor_cli_activo):
    item = Item(fuente="cli_test", id_externo="1", tipo="norma_vigente", titulo="Ley 1/2026",
                fecha="2026-12-07", url="https://ejemplo.gob.ar")
    almacen.guardar_item(item)
    assert clasificar.enviar() is None  # sincrónico: no hay lote pendiente
    r = almacen.buscar(item.id)
    assert r["estado"] == "clasificado"
    assert r["clasificacion"]["categoria"] == "trabajo_seguridad_social"


def test_ficha_con_citas_en_linea(motor_cli_activo):
    doc = "ARTÍCULO 1°.- Elévase el mínimo no imponible a PESOS UN MILLÓN."
    bloques, malas = fichas._bloques_desde_marcas(
        "Eleva el mínimo. ⟦Elévase el mínimo no imponible⟧. Inventa algo. ⟦texto que no existe en la norma⟧.", doc)
    assert bloques[0]["citas"] and not bloques[1]["citas"]
    assert malas == ["texto que no existe en la norma"]


def test_limite_de_uso_revierte(motor_cli_activo):
    item = Item(fuente="cli_limite", id_externo="1", tipo="norma_vigente", titulo="LIMITE",
                fecha="2026-12-07", url="https://ejemplo.gob.ar")
    r = almacen.guardar_item(item)
    almacen.actualizar(r, estado="clasificando")
    params = clasificar.solicitud(r)
    params.pop("output_config")  # sin esquema, el falso mira el texto y simula el límite
    lotes._enviar_cli("clasificar", [(r["id"], params, {})])
    assert almacen.buscar(r["id"])["estado"] == "descargado"


def test_registro_de_uso_cuenta_la_cache(motor_cli_activo):
    item = Item(fuente="cli_cache", id_externo="1", tipo="norma_vigente", titulo="Ley 2/2026",
                fecha="2026-12-07", url="https://ejemplo.gob.ar")
    almacen.guardar_item(item)
    clasificar.enviar()
    ruta = sorted((almacen.RAIZ / "costos").glob("*.json"))[-1]
    fila = almacen.leer(ruta)[-1]
    assert fila["lote"].startswith("claude-code-")
    assert fila["tokens_entrada"] == fila["solicitudes"] * (500 + 2000 + 8000)
    assert fila["tokens_cache_lectura"] == fila["solicitudes"] * 8000
    assert fila["usd_estimado"] == 0  # la suscripción no se cobra por token
    assert fila["usd_equivalente_api"] > 0


def test_uso_de_precio_de_cache():
    from types import SimpleNamespace
    u = SimpleNamespace(input_tokens=1_000_000, cache_read_input_tokens=1_000_000,
                        cache_creation_input_tokens=1_000_000, output_tokens=0)
    r = lotes.uso_de("claude-sonnet-5-5", u)
    assert r["entrada"] == 3_000_000
    assert r["usd"] == r["usd_api"] == pytest.approx(2.00 * (1 + 0.1 + 1.25))
    assert lotes.uso_de("claude-sonnet-5-5", u, suscripcion=True)["usd"] == 0
