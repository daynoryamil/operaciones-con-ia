"""Las trazas publicadas vienen del modelo real y del código actual."""
import json

import pytest
from conftest import RAIZ
from mesa.__main__ import huella
from mesa.enmascarar import contiene_tarjeta

TRAZAS = sorted((RAIZ / "trazas").glob("*.json"))


NUEVOS = sorted((RAIZ / "evaluacion/nuevos").glob("*.json"))
V1 = sorted((RAIZ / "v1/trazas").glob("*.json"))


def test_estan_los_ocho_casos():
    assert [t.stem for t in TRAZAS] == ["C1", "C2", "C3", "C4", "C5", "C6", "S1", "S2"]
    assert [t.stem for t in NUEVOS] == ["N1", "N2", "N3", "N4"] and len(V1) == 8


@pytest.mark.parametrize("ruta", TRAZAS + NUEVOS, ids=lambda r: r.stem)
def test_traza(ruta):
    crudo = ruta.read_text(encoding="utf-8")
    t = json.loads(crudo)
    assert t["meta"]["proveedor"] == "claude-cli" and t["meta"]["modelos"]
    assert t["meta"]["espera_decision"] and t["bitacora"][-1]["nodo"] == "pausa"
    assert not contiene_tarjeta(crudo) and "08/28" not in crudo
    for archivo, sha in t["meta"]["sha256"].items():
        assert huella(RAIZ / archivo) == sha, f"{archivo} cambió después de grabar"
    # Cada llamada al modelo guarda su respuesta cruda y sus tokens.
    llamadas = [e for e in t["bitacora"] if e["tipo"] == "modelo"]
    assert len(llamadas) >= 3 and all(e["datos"]["tokens_salida"] > 0 and e["datos"]["respuesta_cruda"] for e in llamadas)


@pytest.mark.parametrize("ruta", V1, ids=lambda r: r.stem)
def test_v1_usa_los_mismos_casos(ruta):
    """La comparación es válida solo si los casos, las reglas y lo esperado no cambiaron."""
    sha = json.loads(ruta.read_text(encoding="utf-8"))["meta"]["sha256"]
    for archivo in ("datos/casos.json", "datos/reglas.json", "datos/normas.json", "evaluacion/esperados.json"):
        assert huella(RAIZ / archivo) == sha[archivo], archivo
