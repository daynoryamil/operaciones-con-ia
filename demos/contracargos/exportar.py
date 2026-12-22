"""Copia lo que usa la página: python exportar.py /ruta/al/portafolio

Escribe public/disputas/*.json y src/disputas/motor.ts. No edita las trazas: solo omite el
mensaje completo enviado al modelo, que queda en trazas/.
"""
import json
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def leer(ruta: str):
    return json.loads((AQUI / ruta).read_text(encoding="utf-8"))


def main() -> None:
    sitio = Path(sys.argv[1]).expanduser()
    destino = sitio / "public/disputas"
    casos = []
    for c in leer("datos/casos.json"):
        t = leer(f"trazas/{c['id']}.json")
        if t["meta"]["proveedor"] != "claude-cli":
            sys.exit(f"{c['id']}: la traza no viene del modelo real.")
        for e in t["bitacora"]:
            e["datos"].pop("mensaje", None)
        casos.append({
            "id": c["id"], "origen": c["origen"], "titulo": c["titulo"], "codigo": c["base"]["reason_code"].removeprefix("Visa_"),
            "operacion": c["base"]["case_id"], "monto": float(c["base"]["transaction_amount"]), "moneda": c["base"]["currency"],
            "fecha_disputa": c["base"]["dispute_date"], "traza": t,
        })
    v2, v1, nuevos = leer("evaluacion/resultados.json"), leer("v1/controles_v2.json"), leer("evaluacion/resultados_nuevos.json")
    detalle = {c["id"]: c for c in leer("datos/casos_nuevos.json")}
    evaluacion = {
        "controles": v2["controles"], "n": v2["n"], "v1": v1["aciertos"], "v2": v2["aciertos"], "consultas_de_mas": v2["consultas_de_mas"],
        "revision": leer("evaluacion/revision_borradores.json"), "compartidos": leer("pruebas/compartidos.json"),
        "nuevos": {
            "n": nuevos["n"], "aciertos": nuevos["aciertos"],
            "casos": [{
                "id": k, "operacion": detalle[k]["base"]["case_id"], "codigo": detalle[k]["base"]["reason_code"].removeprefix("Visa_"),
                "recomendacion": leer(f"evaluacion/nuevos/{k}.json")["decision"]["recomendacion"], "fallan": [c for c, ok in r.items() if not ok],
                "lectura": leer("evaluacion/revision_borradores.json")["nuevos"].get(k),
            } for k, r in nuevos["casos"].items()],
        },
    }
    salidas = {"casos": casos, "reglas": leer("datos/reglas.json"), "normas": leer("datos/normas.json"), "evaluacion": evaluacion}
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, d in salidas.items():
        ruta = destino / f"{nombre}.json"
        ruta.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(ruta.name, ruta.stat().st_size)
    shutil.copyfile(AQUI / "navegador/motor.ts", sitio / "src/disputas/motor.ts")


if __name__ == "__main__":
    main()
