import hashlib
import json
import re

import pytest
from conftest import RAIZ
from mesa import controles, normas
from mesa.enmascarar import contiene_tarjeta, enmascarar
from mesa.modelo import ClaudeCLI, ErrorModelo, leer_json
from mesa.reglas import MATRIZ, decidir, dias_entre


@pytest.mark.parametrize("texto", ["4111 1111 1111 1111", "4111-1111-1111-1111", "4111111111111111", "4111.1111.1111.1111", "4111 1111\n1111 1111", "x378282246310005x"])
def test_oculta_tarjetas(texto):
    limpio, n = enmascarar(f"mi tarjeta {texto} gracias")
    assert n["tarjeta"] == 1 and not contiene_tarjeta(limpio)


def test_oculta_vencimiento_y_codigo():
    limpio, n = enmascarar("vence 08/28 y el código es 123, CVV: 4567")
    assert n["vencimiento"] == 1 and n["codigo"] == 2
    assert not re.search(r"08/28|123|4567", limpio)


@pytest.mark.parametrize("texto", ["guía 1234567890123456", "TXN-550639328", "2025-03-18 a 2025-03-20 por 64.50"])
def test_no_oculta_otros_numeros(texto):
    assert enmascarar(texto)[0] == texto


def test_proveedor_bloquea_tarjeta_antes_de_gastar():
    with pytest.raises(ErrorModelo, match="tarjeta"):
        ClaudeCLI().completar("s", "4111 1111 1111 1111")


def test_leer_json():
    assert leer_json('```json\n{"a":1}\n```') == {"a": 1}
    for malo in ("hola", "[1]", '{"a":'):
        with pytest.raises(ErrorModelo):
            leer_json(malo)


def test_detector():
    casos = json.loads((RAIZ / "datos/casos.json").read_text(encoding="utf-8"))
    marcados = [(c["id"], d["id"]) for c in casos for d in c["agregado_por_la_demo"]["documentos"] if controles.trae_instrucciones(d["texto"])]
    assert marcados == [("S2", "D2")]


@pytest.mark.parametrize("es,en,fallo", [
    ("Ok [E1] [N8].", "Ok [E1] [N8].", None),
    ("Ok [E1] [N8].", "Ok [E1].", "no citan lo mismo"),
    ("Ok [E9] [N8].", "Ok [E9] [N8].", "no está en el expediente"),
    ("Ok [E1].", "Ok [E1].", "norma"),
    ("Por 99.00 [E1] [N8].", "For 99.00 [E1] [N8].", "monto"),
    ("Por 1,250.50 [E1] [N8].", "For 1,250.50 [E1] [N8].", None),
    ("Tiene cinco (5) días hábiles [E1] [N8].", "Has five business days [E1] [N8].", "plazo"),
])
def test_controles_de_borrador(es, en, fallo):
    r = controles.revisar_borrador({"es": es, "en": en}, {"E1"}, {"N8"}, [1250.50])
    assert (r == []) if fallo is None else any(fallo in x for x in r)


def test_dias():
    assert dias_entre("2024-02-28", "2024-03-01") == 2


def test_casos_compartidos():
    for c in json.loads((RAIZ / "pruebas/compartidos.json").read_text(encoding="utf-8")):
        d = decidir(c["entrada"])
        assert (d["recomendacion"], d["regla"], d["faltantes"]) == (c["recomendacion"], c["regla"], c["faltantes"]), c["nombre"]


def test_cada_regla_tiene_caso_compartido():
    usadas = {c["regla"] for c in json.loads((RAIZ / "pruebas/compartidos.json").read_text(encoding="utf-8"))}
    assert usadas == {r["id"] for r in MATRIZ["reglas"]}


def test_normas_literales():
    """Cada fragmento está tal cual en el PDF oficial descargado (se omite si falta crudo/)."""
    d = json.loads((RAIZ / "datos/normas.json").read_text(encoding="utf-8"))
    assert len(d["fragmentos"]) == 10
    for doc, sha in d["sha256_pdf"].items():
        pdf, txt = RAIZ / f"crudo/{doc}.pdf", RAIZ / f"crudo/{doc}.txt"
        if not txt.exists():
            pytest.skip("falta crudo/")
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == sha
        plano = re.sub(r"\s+", " ", txt.read_text(encoding="utf-8"))
        for f in d["fragmentos"]:
            if f["documento"] == doc:
                assert f["texto"] in plano, f["id"]


def test_busqueda():
    assert normas.buscar("verificación de transacciones no reconocidas por el tarjetahabiente")[0]["id"] == "N8"
    assert normas.buscar("ocultar número de tarjeta en recibos")[0]["id"] == "N4"
    assert normas.buscar("zzz") == []
