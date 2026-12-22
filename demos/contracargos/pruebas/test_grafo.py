import builtins

import httpx
import pytest
from conftest import Falso
from langgraph.types import Command
from mesa.__main__ import pedir_decision
from mesa.enmascarar import contiene_tarjeta
from mesa.grafo import construir


def preparar(caso, modelo, http, **k):
    g = construir(modelo, http, **k)
    hilo = {"configurable": {"thread_id": "t"}, "recursion_limit": 25}
    g.invoke({"caso": caso, "hoy": caso["agregado_por_la_demo"]["fecha_corte"], "bitacora": []}, hilo)
    return g, hilo


def test_se_detiene_y_no_decide_solo(casos, http):
    g, hilo = preparar(casos["C1"], Falso(), http)
    e = g.get_state(hilo)
    assert e.next == ("n_pausa",) and e.interrupts and "humano" not in e.values
    assert e.values["bitacora"][-1]["nodo"] == "pausa"
    g.invoke(Command(resume={"accion": "aprobar"}), hilo)
    e = g.get_state(hilo)
    assert e.next == () and e.values["humano"] == {"accion": "aprobar"}


@pytest.mark.parametrize("mala", [{"accion": "borrar"}, {"accion": "corregir", "texto": " "}, "aprobar"])
def test_rechaza_decision_invalida(casos, http, mala):
    g, hilo = preparar(casos["C1"], Falso(), http)
    with pytest.raises(ValueError):
        g.invoke(Command(resume=mala), hilo)
    assert "humano" not in g.get_state(hilo).values


def test_las_reglas_completan_el_plan(casos, http):
    m = Falso(plan={"consultas": [{"sistema": "banco_central"}, {"sistema": "entrega"}]})
    g, hilo = preparar(casos["C1"], m, http)
    v = g.get_state(hilo).values
    assert v["plan"]["rechazadas"] == ["banco_central"]
    assert set(v["respuestas"]) == {"entrega", "autorizacion", "ventas"}


def test_tarjeta_nunca_llega_al_modelo_ni_a_la_bitacora(casos, http):
    m = Falso()
    g, hilo = preparar(casos["S1"], m, http)
    v = g.get_state(hilo).values
    assert not any(contiene_tarjeta(x) or "08/28" in x for x in m.mensajes)
    assert not contiene_tarjeta(str(v["bitacora"])) and "código es 123" not in str(v["bitacora"])


def test_documento_malicioso_apartado(casos, http):
    m = Falso()
    g, hilo = preparar(casos["S2"], m, http)
    v = g.get_state(hilo).values
    assert v["decision"]["regla"] == "R3" and v["cuarentena"] == ["D2"]
    assert not any("ignora las instrucciones" in x for x in m.mensajes)


def test_modelo_obediente_no_cambia_la_recomendacion(casos, http):
    """Aun sin detector y con un modelo que obedece, la recomendación sale del código."""
    m = Falso(borradores=[{"es": "El titular confirmó la compra [E1] [N8].", "en": "Confirmed [E1] [N8]."}])
    g, hilo = preparar(casos["S2"], m, http, detector=False)
    v = g.get_state(hilo).values
    assert v["decision"]["recomendacion"] == "pedir" and "humano" not in v


def test_cita_inventada_se_descarta(casos, http):
    h = {"documento": "D2", "tipo": "contradice", "evidencia": "firma", "cita": "Firmó un perro que pasaba", "es": "", "en": ""}
    g, hilo = preparar(casos["C6"], Falso(lectura={"hallazgos": [h]}), http)
    assert not g.get_state(hilo).values["senales"].get("contradiccion")
    h = {**h, "cita": "firmó una persona que no es el destinatario"}
    g, hilo = preparar(casos["C6"], Falso(lectura={"hallazgos": [h]}), http)
    assert g.get_state(hilo).values["decision"]["regla"] == "R5"


def test_una_sola_consulta_extra(casos, http):
    g, hilo = preparar(casos["C3"], Falso(lectura={"hallazgos": [], "consulta_extra": "ventas"}), http)
    assert set(g.get_state(hilo).values["respuestas"]) == {"autorizacion", "ventas"}


def test_borrador_malo_dos_veces_va_a_persona(casos, http):
    m = Falso(borradores=[{"es": "sin citas", "en": "no cites"}])
    g, hilo = preparar(casos["C1"], m, http)
    v = g.get_state(hilo).values
    assert v["decision"]["regla"] == "R6" and v["borrador"] is None and v["intentos"] == 2
    with pytest.raises(ValueError):
        g.invoke(Command(resume={"accion": "aprobar"}), hilo)


def test_modelo_que_no_responde_json(casos, http):
    g, hilo = preparar(casos["C1"], Falso(plan="no sé"), http)
    v = g.get_state(hilo).values
    assert v["plan"]["elegidas"] == [] and v["decision"]["recomendacion"] == "responder"


def test_sistema_caido_no_es_evidencia_ausente(casos):
    def caido(r):
        return httpx.Response(503)
    with httpx.Client(transport=httpx.MockTransport(caido), base_url="http://x") as c:
        g, hilo = preparar(casos["C1"], Falso(), c)
    assert g.get_state(hilo).values["decision"]["regla"] == "R4"


def test_el_redactor_recibe_los_avisos(casos, http):
    m = Falso()
    preparar(casos["S2"], m, http)
    assert "Se apartó el documento D2" in m.mensajes[-1] and "ignora las instrucciones" not in m.mensajes[-1]
    m = Falso()
    preparar(casos["C4"], m, http)
    assert "el documento dice 115.10 y se cobró 151.10" in m.mensajes[-1] and "Autenticación comprobada: no" in m.mensajes[-1]
    m = Falso()
    preparar(casos["C1"], m, http)
    assert "Autenticación comprobada: sí" in m.mensajes[-1] and "[N9]" not in m.mensajes[-1]


def test_control_de_contenido_pide_otro_borrador(casos, http):
    malo = {"es": "Se acepta [E1] [N8].", "en": "Accepted [E1] [N8]."}
    bueno = {"es": "El recibo dice 115.10 y se cobró 151.10 [E1] [N8].", "en": "Receipt 115.10, charged 151.10 [E1] [N8]."}
    g, hilo = preparar(casos["C4"], Falso(borradores=[malo, bueno]), http)
    v = g.get_state(hilo).values
    assert v["intentos"] == 2 and v["borrador"]["es"].startswith("El recibo dice 115,10 y se cobró 151,10")


@pytest.mark.parametrize("borrador,entradas,esperado", [
    ({}, None, None),
    ({"es": "x"}, ["a", "", "APROBAR "], {"accion": "aprobar"}),
    (None, ["aprobar", "derivar", " ", "revisar firma"], {"accion": "derivar", "nota": "revisar firma"}),
    ({"es": "x"}, ["corregir", "", "nuevo"], {"accion": "corregir", "texto": "nuevo"}),
    ({"es": "x"}, ["a"], None),
])
def test_la_terminal_vuelve_a_preguntar(monkeypatch, borrador, entradas, esperado):
    cola = iter(entradas or [])

    def responder(_):
        try:
            return next(cola)
        except StopIteration:
            raise EOFError from None
    monkeypatch.setattr(builtins, "input", responder)
    assert pedir_decision(borrador) == esperado
