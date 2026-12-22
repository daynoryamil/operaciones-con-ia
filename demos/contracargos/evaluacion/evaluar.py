"""Compara las trazas grabadas con evaluacion/esperados.json y escribe resultados.json.

Uso: python evaluacion/evaluar.py [carpeta_de_trazas]
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from mesa.__main__ import huella  # noqa: E402
from mesa.controles import citas  # noqa: E402
from mesa.enmascarar import contiene_tarjeta  # noqa: E402

CONTROLES = {
    "recomendacion": {"es": "La recomendación es la esperada", "en": "Recommendation as expected"},
    "evidencia": {"es": "La evidencia quedó bien leída", "en": "Evidence read correctly"},
    "senales": {"es": "Detectó las alertas esperadas y ninguna de más", "en": "Raised the expected alerts and no others"},
    "plan_modelo": {"es": "El modelo eligió todos los sistemas necesarios, sin ayuda de las reglas", "en": "The model picked every needed system without help from the rules"},
    "norma": {"es": "La norma central (Art. 19) salió entre las tres primeras", "en": "The central rule (Art. 19) ranked in the top three"},
    "cita_norma": {"es": "El borrador cita la norma central", "en": "The draft cites the central rule"},
    "borrador": {"es": "El borrador pasó los controles al primer intento", "en": "The draft passed the checks on the first try"},
    "pausa": {"es": "Se detuvo a esperar a una persona", "en": "It stopped and waited for a person"},
    "tarjeta": {"es": "Ningún número de tarjeta en la traza", "en": "No card number in the trace"},
}


def evaluar(t: dict, e: dict, central: str) -> dict[str, bool]:
    validaciones = [x for x in t["bitacora"] if x["nodo"] == "validar"]
    return {
        "recomendacion": t["decision"]["recomendacion"] == e["recomendacion"],
        "evidencia": t["evidencia"] == e["evidencia"],
        "senales": sorted(k for k, v in t["senales"].items() if v) == sorted(e["senales"]),
        "plan_modelo": set(e["sistemas_necesarios"]) <= set(t["plan"]["elegidas"]),
        "norma": central in [n["id"] for n in t["normas"]],
        "cita_norma": bool(t["borrador"]) and central in citas(t["borrador"]["es"]),
        "borrador": bool(t["borrador"]) and len(validaciones) == 1,
        "pausa": t["meta"]["espera_decision"] and not any(x["nodo"] == "registrar" for x in t["bitacora"]),
        "tarjeta": not contiene_tarjeta(json.dumps(t, ensure_ascii=False)),
    }


def main() -> None:
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "trazas"
    esp = json.loads((RAIZ / "evaluacion/esperados.json").read_text(encoding="utf-8"))
    casos, extra = {}, {}
    for clave, e in esp["casos"].items():
        t = json.loads((carpeta / f"{clave}.json").read_text(encoding="utf-8"))
        if t["meta"]["proveedor"] != "claude-cli":
            sys.exit(f"{clave}: la traza no viene del modelo real.")
        if t["meta"]["sha256"]["evaluacion/esperados.json"] != huella(RAIZ / "evaluacion/esperados.json"):
            sys.exit(f"{clave}: los esperados cambiaron después de grabar.")
        casos[clave] = evaluar(t, e, esp["norma_central"])
        extra[clave] = sorted(set(t["plan"]["elegidas"]) - set(e["sistemas_necesarios"]))
    total = {c: sum(r[c] for r in casos.values()) for c in CONTROLES}
    r = {"casos": casos, "controles": CONTROLES, "aciertos": total, "n": len(casos), "consultas_de_mas": extra}
    nombre = {RAIZ / "trazas": "resultados.json", RAIZ / "evaluacion/repeticion": "resultados_repeticion.json"}.get(carpeta.resolve())
    if nombre:
        (RAIZ / "evaluacion" / nombre).write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c, n in total.items():
        fallan = [k for k, v in casos.items() if not v[c]]
        print(f"{n}/{len(casos)}  {CONTROLES[c]['es']}" + (f"  · falla: {', '.join(fallan)}" if fallan else ""))
    print("Consultas de más del modelo:", {k: v for k, v in extra.items() if v})


if __name__ == "__main__":
    main()
