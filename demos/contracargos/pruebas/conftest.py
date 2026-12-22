import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from mesa.api import app  # noqa: E402
from mesa.modelo import Respuesta  # noqa: E402


class Falso:
    """Modelo de mentira, solo para pytest. Nunca genera trazas publicadas."""

    nombre = "falso-pytest"

    def __init__(self, plan=None, lectura=None, borradores=None):
        self.plan = plan or {"consultas": [{"sistema": "autorizacion", "motivo": "x"}], "busqueda_norma": "verificación de transacciones"}
        self.lectura = lectura or {"hallazgos": [], "consulta_extra": None}
        self.borradores = borradores or [{"es": "Prueba [E1] [N8].", "en": "Test [E1] [N8]."}]
        self.mensajes: list[str] = []
        self._b = 0

    def completar(self, sistema, mensaje):
        self.mensajes.append(mensaje)
        if "Elige qué sistemas" in sistema:
            r = self.plan
        elif "lee documentos" in sistema:
            r = self.lectura
        else:
            r = self.borradores[min(self._b, len(self.borradores) - 1)]
            self._b += 1
        return Respuesta(r if isinstance(r, str) else json.dumps(r, ensure_ascii=False), "falso", 1, 1, 1)


@pytest.fixture
def http():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def casos():
    return {c["id"]: c for c in json.loads((RAIZ / "datos/casos.json").read_text(encoding="utf-8"))}
