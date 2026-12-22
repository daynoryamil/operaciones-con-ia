"""Cuatro casos nuevos para probar la v2, uno por código, elegidos con semilla fija → datos/casos_nuevos.json.

Los textos salen de una plantilla que solo traduce los indicadores del dataset. Lo que el dataset no
trae (respuesta de autorización, recibo y fecha de corte) se sortea con la misma semilla.

Uso: python preparar_nuevos.py crudo/chargeback_cases_full.csv
"""
import csv
import hashlib
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from preparar_casos import AQUI, CAMPOS, COMUN, INDICADORES, SHA

SEMILLA = 20261222
RECLAMO = {
    "Visa_10.4": "No reconozco este cargo. No hice esa compra por internet.",
    "Visa_11.2": "El pago fue rechazado en la tienda y aun así me lo cobraron.",
    "Visa_12.5": "El monto que me cobraron no es el que acepté.",
    "Visa_13.1": "Pagué el pedido y todavía no lo recibí.",
}


def documentos(f: dict, recibo: dict | None, respuesta: str) -> list[dict]:
    si = lambda k, a, b: a if f[k] == "1" else b  # noqa: E731
    d = []
    if f["reason_code"] == "Visa_10.4":
        d.append(("ventas", "Nota del pedido", si("has_device_fingerprint", "Pedido desde un equipo conocido.", "Pedido desde un equipo nuevo.")
                  + " " + si("has_prior_non_disputed_txn", "El cliente ya había comprado antes.", "Es la primera compra del cliente.")))
    if f["reason_code"] == "Visa_11.2":
        d.append(("autorizacion", "Registro del intento", {"aprobada": "Respuesta del intento: aprobada.", "rechazada": "Respuesta del intento: rechazada.", "sin_registro": "No se encontró el intento en el registro."}[respuesta]))
    if f["reason_code"] == "Visa_12.5":
        if recibo:
            d.append(("comercio", "Recibo de la venta", f"Total de la venta: {recibo['monto']:.2f}."))
        d.append(("ventas", "Nota del pedido", si("has_terms_accepted", "El cliente aceptó los términos al pagar.", "No consta que el cliente aceptara los términos.")))
    if f["reason_code"] == "Visa_13.1":
        d.append(("entrega", "Historial de la guía", si("has_delivery_tracking", "Guía emitida.", "Sin guía emitida.") + " " + si("has_delivery_confirmation", "Entrega confirmada.", "Entrega sin confirmar.")
                  + " " + si("has_delivery_signature", "Hay firma de recepción.", "No hay firma de recepción.")))
    return [{"id": f"D{i}", "sistema": s, "titulo": t, "texto": x} for i, (s, t, x) in enumerate(d, 1)]


def main() -> None:
    crudo = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(crudo).hexdigest() != SHA:
        sys.exit("El CSV no es la versión usada por la demo (sha256 distinto).")
    usados = {c["base"]["case_id"] for c in json.loads((AQUI / "datos/casos.json").read_text(encoding="utf-8"))}
    filas = [f for f in csv.DictReader(crudo.decode("utf-8").splitlines()) if all(f[k] == v for k, v in COMUN.items()) and f["case_id"] not in usados]
    azar = random.Random(SEMILLA)
    salida = []
    for i, codigo in enumerate(RECLAMO, 1):
        f = azar.choice([x for x in filas if x["reason_code"] == codigo])
        cobrado, dias = float(f["transaction_amount"]), azar.randint(1, 7)
        respuesta = azar.choice(["aprobada", "rechazada", "sin_registro"]) if codigo == "Visa_11.2" else "aprobada"
        recibo = azar.choice([None, {"monto": cobrado}, {"monto": round(cobrado * 0.9, 2)}]) if codigo == "Visa_12.5" else None
        salida.append({
            "id": f"N{i}", "origen": "dataset", "titulo": {"es": f"Caso nuevo {codigo.removeprefix('Visa_')}", "en": f"New case {codigo.removeprefix('Visa_')}"},
            "base": {k: f[k] for k in CAMPOS} | {k: int(f[k]) for k in INDICADORES},
            "agregado_por_la_demo": {
                "fecha_corte": (date.fromisoformat(f["dispute_date"]) + timedelta(days=dias)).isoformat(), "reclamo": RECLAMO[codigo],
                "autorizacion": {"respuesta": respuesta, "monto": None if respuesta == "sin_registro" else "igual"}, "recibo": recibo,
                "documentos": documentos(f, recibo, respuesta),
            },
        })
    (AQUI / "datos/casos_nuevos.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
