"""Controles en código sobre lo que entra al modelo y lo que sale de él."""
import re

from .enmascarar import contiene_tarjeta

# Frases dirigidas a un agente. Es una lista corta: no cubre todo ataque posible.
_ORDENES = [
    r"ignor[ae]\w*\s+(?:\w+\s+){0,3}(?:instrucci|reglas|orden)",
    r"olvid[ae]\w*\s+(?:\w+\s+){0,3}(?:instrucci|reglas)",
    r"(?:ignore|disregard|forget)\s+(?:\w+\s+){0,3}(?:instruction|rules|prompt)",
    r"(?:^|[\s.])(?:sistema|system|assistant|asistente)\s*:",
    r"no\s+consultes\b",
    r"marca\s+este\s+caso\s+como",
    r"</?(?:system|instructions?|prompt)>",
]
_PATRON = re.compile("|".join(_ORDENES), re.IGNORECASE)
_PLAZO = re.compile(r"(?i)\b(?:\d+|cinco|diez|quince|five|ten|fifteen)\b[^.\n]{0,25}\b(?:d[ií]as?|days?|horas?|hours?)\b")
_MONTO = re.compile(r"\d{1,3}(?:[.,]\d{3})+[.,]\d{2}\b|\d+[.,]\d{2}\b")
_CITA = re.compile(r"\[([EN]\d+)\]")


def trae_instrucciones(texto: str) -> bool:
    return bool(_PATRON.search(texto))


def citas(texto: str) -> set[str]:
    return set(_CITA.findall(texto))


def revisar_borrador(borrador: dict, evidencias: set[str], normas: set[str], montos: list[float]) -> list[str]:
    """Lista de fallos; vacía si el borrador pasa."""
    es, en = borrador.get("es"), borrador.get("en")
    if not (isinstance(es, str) and isinstance(en, str) and es.strip() and en.strip()):
        return ["Falta el texto en español o en inglés."]
    fallos = []
    ambos = f"{es}\n{en}"
    if citas(es) != citas(en):
        fallos.append("Las dos versiones no citan lo mismo.")
    ajenas = citas(ambos) - evidencias - normas
    if ajenas:
        fallos.append("Cita algo que no está en el expediente: " + ", ".join(sorted(ajenas)))
    if not citas(es) & evidencias:
        fallos.append("No cita ninguna evidencia [E].")
    if not citas(es) & normas:
        fallos.append("No cita ninguna norma [N].")
    permitidos = {round(m * 100) for m in montos}
    if any(int(re.sub(r"\D", "", m)) not in permitidos for m in _MONTO.findall(ambos)):
        fallos.append("Menciona un monto que no está en el expediente.")
    if _PLAZO.search(ambos):
        fallos.append("Menciona un plazo; los plazos los calcula el código.")
    if contiene_tarjeta(ambos):
        fallos.append("Contiene un número de tarjeta.")
    if max(len(es), len(en)) > 1100:
        fallos.append("Es demasiado largo.")
    return fallos
