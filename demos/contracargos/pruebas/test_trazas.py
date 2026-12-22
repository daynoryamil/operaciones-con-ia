"""Las trazas publicadas vienen del modelo real y del código actual."""
import json

import pytest
from conftest import RAIZ
from mesa.__main__ import huella
from mesa.enmascarar import contiene_tarjeta

TRAZAS = sorted((RAIZ / "trazas").glob("*.json"))


def test_estan_los_ocho_casos():
    assert [t.stem for t in TRAZAS] == ["C1", "C2", "C3", "C4", "C5", "C6", "S1", "S2"]


@pytest.mark.parametrize("ruta", TRAZAS, ids=lambda r: r.stem)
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
