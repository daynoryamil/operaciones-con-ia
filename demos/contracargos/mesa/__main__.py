"""Uso:
  python -m mesa correr C1            corre el grafo con el modelo y pide la decisión en la terminal
  python -m mesa grabar [C1 C2 ...]   corre y guarda trazas/<caso>.json, en pausa y sin decisión
  python -m mesa api                  levanta las API simuladas en 127.0.0.1:8088 (/docs)
  python -m mesa openapi              escribe openapi.json
Opciones: --hoy AAAA-MM-DD (reloj), --modelo haiku, --sin-detector (prueba adversaria), --salida carpeta
"""
import argparse
import contextlib
import hashlib
import json
import os
import socket
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"  # ninguna traza sale de esta máquina
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from langgraph.types import Command  # noqa: E402

from . import DATOS, RAIZ  # noqa: E402
from .api import app  # noqa: E402
from .grafo import construir  # noqa: E402
from .modelo import ClaudeCLI  # noqa: E402

PUBLICADOS = {c["id"]: c for c in json.loads((DATOS / "casos.json").read_text(encoding="utf-8"))}
CASOS = PUBLICADOS | {c["id"]: c for c in json.loads((DATOS / "casos_nuevos.json").read_text(encoding="utf-8"))}
HUELLAS = (
    "datos/reglas.json", "datos/casos.json", "datos/casos_nuevos.json", "datos/normas.json", "evaluacion/esperados.json", "evaluacion/esperados_nuevos.json",
    "mesa/grafo.py", "mesa/controles.py", "mesa/normas.py", "mesa/reglas.py",
)


def huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()[:16]


@contextlib.contextmanager
def api_local():
    """API simuladas por HTTP real, en un puerto libre de 127.0.0.1."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    servidor = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=puerto, log_level="error"))
    hilo = threading.Thread(target=servidor.run, daemon=True)
    hilo.start()
    while not servidor.started:
        if not hilo.is_alive():
            raise RuntimeError("Las API simuladas no arrancaron.")
        time.sleep(0.05)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{puerto}") as cliente:
            yield cliente
    finally:
        servidor.should_exit = True
        hilo.join(5)


def correr(caso: dict, hoy: str, proveedor, http, detector: bool = True):
    grafo = construir(proveedor, http, detector)
    hilo = {"configurable": {"thread_id": caso["id"]}, "recursion_limit": 25}
    grafo.invoke({"caso": caso, "hoy": hoy, "bitacora": []}, hilo)
    return grafo, hilo


def traza(caso: dict, hoy: str, estado, proveedor, detector: bool) -> dict:
    v = estado.values
    modelos = sorted({e["datos"]["modelo"] for e in v["bitacora"] if e["tipo"] == "modelo" and "modelo" in e["datos"]})
    return {
        "meta": {
            "caso": caso["id"], "grabado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "proveedor": proveedor.nombre, "modelos": modelos,
            "hoy": hoy, "detector": detector,
            "sha256": {n: huella(RAIZ / n) for n in HUELLAS},
            "espera_decision": bool(estado.interrupts), "siguiente": list(estado.next),
        },
        "reclamo": v["reclamo"], "plan": v["plan"], "evidencia": v["evidencia"], "senales": v["senales"], "hallazgos": v["hallazgos"],
        "cuarentena": v["cuarentena"], "decision": v["decision"], "normas": v["normas"], "borrador": v["borrador"],
        "bitacora": [{"n": i, **e} for i, e in enumerate(v["bitacora"], 1)],
    }


def pedir_decision(borrador: dict | None) -> dict | None:
    """Pregunta hasta tener una decisión válida. None si se cierra la entrada."""
    opciones = ["aprobar", "corregir", "derivar"] if borrador else ["corregir", "derivar"]
    try:
        while (accion := input(f"\nDecide: {', '.join(opciones)}\n> ").strip().lower()) not in opciones:
            print(f"«{accion}» no es una opción.")
        if accion == "aprobar":
            return {"accion": accion}
        campo, pregunta = ("texto", "Texto corregido: ") if accion == "corregir" else ("nota", "Motivo: ")
        while not (valor := input(pregunta).strip()):
            print("No puede quedar vacío.")
        return {"accion": accion, campo: valor}
    except EOFError:
        return None


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m mesa", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("accion", choices=["correr", "grabar", "api", "openapi"])
    p.add_argument("casos", nargs="*")
    p.add_argument("--hoy")
    p.add_argument("--modelo", default="haiku")
    p.add_argument("--sin-detector", action="store_true")
    p.add_argument("--salida", default=str(RAIZ / "trazas"))
    a = p.parse_args()
    if a.accion == "openapi":
        (RAIZ / "openapi.json").write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return
    if a.accion == "api":
        uvicorn.run(app, host="127.0.0.1", port=8088)
        return
    elegidos = a.casos or list(PUBLICADOS)
    if any(c not in CASOS for c in elegidos) or (a.accion == "correr" and len(elegidos) != 1):
        sys.exit(f"Elige un caso de: {', '.join(CASOS)}")
    proveedor = ClaudeCLI(a.modelo)
    with api_local() as http:
        for c in elegidos:
            caso = CASOS[c]
            hoy = a.hoy or caso["agregado_por_la_demo"]["fecha_corte"]
            grafo, hilo = correr(caso, hoy, proveedor, http, not a.sin_detector)
            estado = grafo.get_state(hilo)
            t = traza(caso, hoy, estado, proveedor, not a.sin_detector)
            print(f"\n== {c} · {t['decision']['recomendacion']} ({t['decision']['regla']}) · espera decisión: {t['meta']['espera_decision']}")
            for e in t["bitacora"]:
                print(f"  {e['n']:>2} {e['nodo']:<11}{e['tipo']:<7}{e['ms']:>6} ms  {e['es']}")
            if a.accion == "grabar":
                Path(a.salida).mkdir(parents=True, exist_ok=True)
                (Path(a.salida) / f"{c}.json").write_text(json.dumps(t, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                print("\n" + (t["borrador"]["es"] if t["borrador"] else "Sin borrador: no pasó los controles."))
                decision = pedir_decision(t["borrador"])
                if decision is None:
                    print("\nSin decisión: el caso queda en pausa y no se registra nada.")
                    return
                grafo.invoke(Command(resume=decision), hilo)
                print("  " + grafo.get_state(hilo).values["bitacora"][-1]["es"])


if __name__ == "__main__":
    main()
