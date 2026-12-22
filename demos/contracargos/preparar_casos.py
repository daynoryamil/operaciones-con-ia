"""Une seis filas del dataset con los textos de la demo → datos/casos.json.

Criterio de selección, publicado: primera fila del archivo, en su orden, que cumple el
`criterio` del caso y que es venta sin tarjeta presente, no recurrente y no digital.
No se leen `case_disposition`, `win_probability_true` ni los plazos del dataset.

Uso: python -I preparar_casos.py crudo/chargeback_cases_full.csv
"""
import csv
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SHA = "c53b23a579fed3ec954676638388b9bb3c5f79dde85569f211bc3a3ada184f24"
COMUN = {"is_card_present": "0", "is_recurring": "0", "is_digital_goods": "0"}
CAMPOS = ["case_id", "reason_code", "transaction_date", "dispute_date", "transaction_amount", "currency"]
INDICADORES = [
    "has_delivery_tracking", "has_delivery_confirmation", "has_delivery_signature", "has_avs_match",
    "has_cvv_match", "has_3ds_authentication", "has_customer_communication", "has_terms_accepted",
    "has_device_fingerprint", "has_prior_non_disputed_txn",
]


def main() -> None:
    crudo = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(crudo).hexdigest() != SHA:
        sys.exit("El CSV no es la versión usada por la demo (sha256 distinto).")
    filas = list(csv.DictReader(crudo.decode("utf-8").splitlines()))
    sup = json.loads((AQUI / "datos/suplemento.json").read_text(encoding="utf-8"))
    salida = []
    for clave, s in sup["casos"].items():
        if "manual" in s:
            fila, origen = s["manual"], "escrito_a_mano"
        else:
            filtro = {**COMUN, **s["criterio"]}
            fila = next(f for f in filas if all(f[k] == v for k, v in filtro.items()))
            origen = "dataset"
        corte = date.fromisoformat(fila["dispute_date"]) + timedelta(days=s["dias_transcurridos"])
        salida.append({
            "id": clave,
            "origen": origen,
            "titulo": s["titulo"],
            "base": {k: fila[k] for k in CAMPOS} | {k: int(fila.get(k, "0")) for k in INDICADORES},
            "agregado_por_la_demo": {
                "fecha_corte": corte.isoformat(),
                "reclamo": s["reclamo"],
                "autorizacion": s["autorizacion"],
                "recibo": s["recibo"],
                "documentos": s["documentos"],
            },
        })
    destino = AQUI / "datos/casos.json"
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in salida:
        print(c["id"], c["origen"], c["base"]["case_id"], c["base"]["reason_code"], c["base"]["transaction_amount"])


if __name__ == "__main__":
    main()
