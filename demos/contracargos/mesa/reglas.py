"""Reglas de la mesa. navegador/motor.ts es la misma función en TypeScript;
pruebas/paridad.mjs compara ambas en todas las combinaciones."""
import json
from datetime import date

from . import DATOS

MATRIZ = json.loads((DATOS / "reglas.json").read_text(encoding="utf-8"))


def dias_entre(desde: str, hasta: str) -> int:
    return date.fromisoformat(hasta).toordinal() - date.fromisoformat(desde).toordinal()


def decidir(entrada: dict, matriz: dict = MATRIZ) -> dict:
    """entrada = {codigo, evidencia: {clave: si|no|contra}, senales: {clave: bool}, dias_transcurridos}"""
    sup = matriz["supuestos"]
    restantes = sup["plazo_interno_dias"] - entrada["dias_transcurridos"]
    codigo = matriz["codigos"].get(entrada["codigo"])
    senales = entrada["senales"]
    claves = codigo["evidencias"] if codigo else []
    estado = {k: entrada["evidencia"].get(k, "no") for k in claves}
    presentes = [k for k in claves if estado[k] == "si"]
    adversas = [k for k in claves if estado[k] == "contra"]
    # Lo que falta se mide contra la combinación más cercana; en empate, la primera.
    faltantes: list[str] = []
    if codigo:
        pendientes = [[k for k in ruta if estado[k] != "si"] for ruta in codigo["rutas"]]
        faltantes = min(pendientes, key=len)

    if not codigo:
        regla = "R1"
    elif restantes < 0:
        regla = "R2"
    elif senales.get("instruccion_en_documento"):
        regla = "R3"
    elif senales.get("sistema_sin_respuesta"):
        regla = "R4"
    elif senales.get("contradiccion"):
        regla = "R5"
    elif senales.get("borrador_invalido"):
        regla = "R6"
    elif adversas:
        regla = "R7"
    elif not faltantes:
        regla = "R8"
    elif not presentes:
        regla = "R9"
    elif restantes < sup["dias_para_pedir"]:
        regla = "R10"
    else:
        regla = "R11"
    resultado = next(r["resultado"] for r in matriz["reglas"] if r["id"] == regla)
    return {
        "recomendacion": resultado,
        "regla": regla,
        "presentes": presentes,
        "faltantes": faltantes,
        "adversas": adversas,
        "dias_restantes": restantes,
    }
