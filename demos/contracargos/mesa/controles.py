"""Controles en código sobre lo que entra al modelo y lo que sale de él."""
import re

from .enmascarar import contiene_tarjeta
from .normas import por_id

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


# --- Controles de contenido (v2). Cada uno mira el expediente, no un caso en particular. ---

_FRASE = re.compile(r"(?<=[.;:])\s+")
_AUTENTICADA = re.compile(r"(?i)\b(?:autenticad[oa]s?|authenticated)\b")
# «para demostrar que fue autenticada», «si fue autenticada» o «no fue autenticada» no afirman el hecho.
_NO_AFIRMA = re.compile(
    r"(?i)\b(?:demostrar|demuestre|verificar|verifique|comprobar|compruebe|acreditar|acredite|confirmar|si|no|sin|tampoco|"
    r"demonstrate|show|showing|prove|verify|confirm|establish|whether|if|not|never|without|cannot)\b[^.;:]{0,110}$"
)
_MOTIVO = {
    "instruccion_en_documento": (r"instrucci|[oó]rdenes", r"instruct|orders"),
    "contradiccion": (r"contradi|no coincide|discrepa|desmiente", r"contradict|inconsisten|discrepan|conflict"),
    "sistema_sin_respuesta": (r"no respondi|sin respuesta", r"did not (?:answer|respond)|no response"),
}
_INCOHERENTE = {
    "aceptar": r"(?i)no (?:sostiene|respalda|apoya) (?:esa|la|dicha) (?:objeci|reclam)|(?:operaci[oó]n|transacci[oó]n) (?:es|resulta) v[aá]lida|"
               r"does not support (?:that|the) (?:objection|claim)|(?:transaction|operation) is valid",
    "responder": r"(?i)propone aceptar|aceptar el contracargo|accept(?:ing)? the chargeback",
    "pedir": r"(?i)propone aceptar|accept the chargeback|(?:operaci[oó]n|transacci[oó]n) (?:es|resulta) v[aá]lida|(?:transaction|operation) is valid",
}
_FECHA_ISO = re.compile(r"(?<![\w-])(\d{4})-(\d{2})-(\d{2})(?![\w-])")
_CON_MONEDA = re.compile(r"(\d[\d.,]*\d|\d)\s?(?:USD|EUR|GBP|CAD)\b|\b(?:USD|EUR|GBP|CAD)\s?(\d[\d.,]*\d|\d)")


def _afirma_autenticacion(texto: str) -> bool:
    return any(not _NO_AFIRMA.search(f[:m.start()]) for f in _FRASE.split(texto) for m in _AUTENTICADA.finditer(f))


def _centavos(texto: str) -> set[int]:
    return {int(re.sub(r"\D", "", m)) for m in _MONTO.findall(texto)}


def revisar_contenido(borrador: dict, exp: dict) -> dict[str, str]:
    """Fallos por control; vacío si no hay.

    exp = {senales, recomendacion, autenticada, montos_en_conflicto}
    """
    es, en = borrador["es"], borrador["en"]
    fallos: dict[str, str] = {}
    fuera = sorted(n for n in citas(es + en) if n.startswith("N") and por_id(n) and por_id(n)["ambito"] != "administradora")
    if fuera:
        fallos["norma_ambito"] = f"Usa una norma que no regula contracargos: {', '.join(fuera)}."
    if not exp["autenticada"] and (_afirma_autenticacion(es) or _afirma_autenticacion(en)):
        fallos["autenticacion"] = "Afirma que la operación fue autenticada y el expediente no trae esa prueba. La norma pide demostrarlo; no lo demuestra."
    for s, (p_es, p_en) in _MOTIVO.items():
        if exp["senales"].get(s) and not (re.search(p_es, es, re.I) and re.search(p_en, en, re.I)):
            fallos["motivo"] = "No dice por qué el caso va a una persona: " + s.replace("_", " ") + "."
    for par in exp["montos_en_conflicto"]:
        esperados = {round(m * 100) for m in par}
        if not (esperados <= _centavos(es) and esperados <= _centavos(en)):
            fallos["montos"] = "Los montos no coinciden y el borrador no menciona los dos."
    patron = _INCOHERENTE.get(exp["recomendacion"])
    if patron and (re.search(patron, es) or re.search(patron, en)):
        fallos["coherencia"] = "El texto contradice la recomendación."
    if _FECHA_ISO.search(es) or any(not re.fullmatch(r"\d{1,3}(?:\.\d{3})*,\d{2}", a or b) for a, b in _CON_MONEDA.findall(es)):
        fallos["formato"] = "Hay una fecha o un monto sin formato local en español."
    return fallos


def autenticada(respuestas: dict) -> bool:
    """Hay prueba de autenticación solo si el sistema de autorización la informa."""
    return bool(respuestas.get("autorizacion", {}).get("autenticacion_3ds"))


def montos_en_conflicto(evidencia: dict, respuestas: dict, cobrado: float) -> list[tuple[float, float]]:
    """Pares (monto del documento, monto cobrado) que no coinciden, para citarlos en el borrador."""
    pares = []
    if evidencia.get("monto_coincide") == "contra":
        pares.append((respuestas["comercio"]["monto_recibo"], cobrado))
    if evidencia.get("monto_autorizado") == "contra":
        pares.append((respuestas["autorizacion"]["monto_autorizado"], cobrado))
    return pares


def _numero(texto: str) -> str | None:
    """Lee 3702.12, 3,702.12, 3.702,12 o 541.1 y devuelve los centavos como texto."""
    m = re.fullmatch(r"(\d[\d.,]*?)(?:[.,](\d{1,2}))?", texto)
    if not m:
        return None
    return re.sub(r"\D", "", m[1]) + (m[2] or "").ljust(2, "0")


def _monto(texto: str, miles: str, decimal: str) -> str:
    c = _numero(texto)
    return texto if c is None else f"{int(c[:-2]):,}".replace(",", miles) + decimal + c[-2:]


def localizar(borrador: dict) -> dict:
    """Fechas y montos con formato local, por código: 23/11/2024 y 3.702,12 en español; 3,702.12 en inglés."""
    def montos(s: str, miles: str, decimal: str) -> str:
        s = _CON_MONEDA.sub(lambda m: m.group().replace(m[1] or m[2], _monto(m[1] or m[2], miles, decimal)), s)
        return _MONTO.sub(lambda m: _monto(m.group(), miles, decimal), s)

    if not all(isinstance(borrador.get(k), str) for k in ("es", "en")):
        return borrador
    es = _FECHA_ISO.sub(lambda m: f"{m[3]}/{m[2]}/{m[1]}", borrador["es"])
    return {"es": montos(es, ".", ","), "en": montos(borrador["en"], ",", ".")}
