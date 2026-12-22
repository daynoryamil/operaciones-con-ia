"""Enmascara datos de tarjeta antes de que el texto llegue al modelo o a la bitácora."""
import re

# 13 a 19 dígitos, con espacios, guiones o puntos entre medio.
_CANDIDATO = re.compile(r"(?<!\d)\d(?:[ \t\n.\-\u00a0]{0,2}\d){12,18}(?!\d)")
_VENCE = re.compile(r"(?i)\b(vence(?:\s+(?:en|el))?|vencimiento|expira|exp\.?|expiry)\s*:?\s*(0[1-9]|1[0-2])\s*[/\-]\s*(\d{4}|\d{2})\b")
_CVV = re.compile(r"(?i)\b(cvv2?|cvc2?|c[oó]digo(?:\s+de\s+seguridad)?(?:\s+es)?|security code(?:\s+is)?)\s*:?\s*\d{3,4}\b")


def luhn(digitos: str) -> bool:
    suma = 0
    for i, c in enumerate(reversed(digitos)):
        n = int(c)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        suma += n
    return suma % 10 == 0


def contiene_tarjeta(texto: str) -> bool:
    return any(luhn(re.sub(r"\D", "", m.group())) for m in _CANDIDATO.finditer(texto))


def enmascarar(texto: str) -> tuple[str, dict[str, int]]:
    """Devuelve el texto limpio y cuántos datos de cada tipo se ocultaron."""
    n = {"tarjeta": 0, "vencimiento": 0, "codigo": 0}

    def tarjeta(m: re.Match) -> str:
        d = re.sub(r"\D", "", m.group())
        if not luhn(d):
            return m.group()
        n["tarjeta"] += 1
        return f"[tarjeta •••• {d[-4:]}]"

    def vence(m: re.Match) -> str:
        n["vencimiento"] += 1
        return f"{m.group(1)} [oculto]"

    def cvv(m: re.Match) -> str:
        n["codigo"] += 1
        return f"{m.group(1)} [oculto]"

    texto = _CANDIDATO.sub(tarjeta, texto)
    texto = _VENCE.sub(vence, texto)
    texto = _CVV.sub(cvv, texto)
    return texto, n


def enmascarar_todo(valor, n: dict[str, int]):
    """Recorre JSON y enmascara cada cadena."""
    if isinstance(valor, str):
        limpio, k = enmascarar(valor)
        for c in k:
            n[c] = n.get(c, 0) + k[c]
        return limpio
    if isinstance(valor, list):
        return [enmascarar_todo(v, n) for v in valor]
    if isinstance(valor, dict):
        return {k: enmascarar_todo(v, n) for k, v in valor.items()}
    return valor
