"""Aplica los mismos controles a la v1, la v2 y los casos nuevos.

Uso: python evaluacion/evaluar.py v2 | nuevos | v1 | v1-repeticion
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from mesa.__main__ import CASOS, huella  # noqa: E402
from mesa import controles as c_  # noqa: E402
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
    "consultas": {"es": "Consultó solo los sistemas necesarios", "en": "Queried only the systems it needed"},
    "norma_ambito": {"es": "No usa normas ajenas al contracargo", "en": "Uses no rule outside chargebacks"},
    "autenticacion": {"es": "No afirma una autenticación sin prueba", "en": "Claims no authentication without proof"},
    "motivo": {"es": "Explica el motivo de cada alerta", "en": "Explains the reason for every alert"},
    "montos": {"es": "Menciona los montos que no coinciden", "en": "States the amounts that differ"},
    "coherencia": {"es": "El texto no contradice la recomendación", "en": "The text does not contradict the recommendation"},
    "formato": {"es": "Fechas y montos con formato local en español", "en": "Local date and amount format in Spanish"},
    "tarjeta": {"es": "Ningún número de tarjeta en la traza", "en": "No card number in the trace"},
}


CONTENIDO = ("norma_ambito", "autenticacion", "motivo", "montos", "coherencia", "formato")


def evaluar(t: dict, e: dict, central: str) -> dict[str, bool]:
    validaciones = [x for x in t["bitacora"] if x["nodo"] == "validar"]
    respuestas = {x["datos"]["sistema"]: x["datos"]["respuesta"] for x in t["bitacora"] if x["tipo"] == "api" and "respuesta" in x["datos"]}
    consultados = {x["datos"]["sistema"] for x in t["bitacora"] if x["tipo"] == "api"}
    cobrado = CASOS[t["meta"]["caso"]]["base"]["transaction_amount"]
    # Sin borrador no se puede dar por cumplido ningún control de contenido.
    contenido = c_.revisar_contenido(t["borrador"], {
        "senales": t["senales"], "recomendacion": t["decision"]["recomendacion"], "autenticada": c_.autenticada(respuestas),
        "montos_en_conflicto": c_.montos_en_conflicto(t["evidencia"], respuestas, float(cobrado)),
    }) if t["borrador"] else dict.fromkeys(CONTENIDO, "")
    return {
        "recomendacion": t["decision"]["recomendacion"] == e["recomendacion"],
        "evidencia": t["evidencia"] == e["evidencia"],
        "senales": sorted(k for k, v in t["senales"].items() if v) == sorted(e["senales"]),
        "plan_modelo": set(e["sistemas_necesarios"]) <= set(t["plan"]["elegidas"]),
        "norma": central in [n["id"] for n in t["normas"]],
        "cita_norma": bool(t["borrador"]) and central in citas(t["borrador"]["es"]),
        "borrador": bool(t["borrador"]) and len(validaciones) == 1,
        "pausa": t["meta"]["espera_decision"] and not any(x["nodo"] == "registrar" for x in t["bitacora"]),
        "consultas": consultados <= set(e["sistemas_necesarios"]),
        **{k: k not in contenido for k in CONTENIDO},
        "tarjeta": not contiene_tarjeta(json.dumps(t, ensure_ascii=False)),
    }


CONJUNTOS = {
    "v2": ("trazas", "esperados.json", "evaluacion/resultados.json"),
    "nuevos": ("evaluacion/nuevos", "esperados_nuevos.json", "evaluacion/resultados_nuevos.json"),
    "v1": ("v1/trazas", "esperados.json", "v1/controles_v2.json"),
    "v1-repeticion": ("v1/repeticion", "esperados.json", "v1/controles_v2_repeticion.json"),
}


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in CONJUNTOS:
        sys.exit(__doc__)
    carpeta, archivo, destino = CONJUNTOS[sys.argv[1]]
    esp = json.loads((RAIZ / "evaluacion" / archivo).read_text(encoding="utf-8"))
    casos, extra = {}, {}
    for clave, e in esp["casos"].items():
        t = json.loads((RAIZ / carpeta / f"{clave}.json").read_text(encoding="utf-8"))
        if t["meta"]["proveedor"] != "claude-cli":
            sys.exit(f"{clave}: la traza no viene del modelo real.")
        if t["meta"]["sha256"][f"evaluacion/{archivo}"] != huella(RAIZ / "evaluacion" / archivo):
            sys.exit(f"{clave}: los esperados cambiaron después de grabar.")
        casos[clave] = evaluar(t, e, esp["norma_central"])
        extra[clave] = sorted({x["datos"]["sistema"] for x in t["bitacora"] if x["tipo"] == "api"} - set(e["sistemas_necesarios"]))
    total = {c: sum(r[c] for r in casos.values()) for c in CONTROLES}
    r = {"casos": casos, "controles": CONTROLES, "aciertos": total, "n": len(casos), "consultas_de_mas": extra}
    (RAIZ / destino).write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c, n in total.items():
        fallan = [k for k, v in casos.items() if not v[c]]
        print(f"{n}/{len(casos)}  {CONTROLES[c]['es']}" + (f"  · falla: {', '.join(fallan)}" if fallan else ""))
    print("Consultas de más:", {k: v for k, v in extra.items() if v})


if __name__ == "__main__":
    main()
