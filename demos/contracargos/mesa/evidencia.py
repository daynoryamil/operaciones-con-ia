"""Convierte las respuestas de los sistemas en evidencia: si, no o contra."""
from .reglas import MATRIZ


def _si(v: bool) -> str:
    return "si" if v else "no"


def _montos(a: float | None, b: float | None) -> str:
    if a is None or b is None:
        return "no"
    return "si" if round(a * 100) == round(b * 100) else "contra"


def armar(codigo: str, cobrado: float, r: dict[str, dict]) -> dict[str, str]:
    """r = respuestas por sistema. Un sistema no consultado deja su evidencia en «no»."""
    v, c, e, a = (r.get(k, {}) for k in ("ventas", "comercio", "entrega", "autorizacion"))
    todo = {
        "tres_ds": _si(a.get("autenticacion_3ds", False)),
        "avs": _si(a.get("direccion_verificada", False)),
        "cvv": _si(a.get("codigo_seguridad_correcto", False)),
        "dispositivo": _si(v.get("dispositivo_conocido", False)),
        "compra_previa": _si(v.get("compra_previa_sin_disputa", False)),
        "autorizacion": {"aprobada": "si", "rechazada": "contra"}.get(a.get("respuesta"), "no"),
        "monto_autorizado": _montos(a.get("monto_autorizado"), cobrado),
        "recibo": _si(c.get("recibo_disponible", False)),
        "monto_coincide": _montos(c.get("monto_recibo"), cobrado),
        "terminos": _si(v.get("terminos_aceptados", False)),
        "comunicacion": _si(c.get("comunicacion_con_cliente", False)),
        "rastreo": _si(e.get("con_rastreo", False)),
        "entrega": {"confirmada": "si", "devuelto": "contra"}.get(e.get("entrega"), "no"),
        "firma": _si(e.get("con_firma", False)),
    }
    return {k: todo[k] for k in MATRIZ["codigos"][codigo]["evidencias"]}
