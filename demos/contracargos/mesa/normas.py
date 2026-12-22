"""Búsqueda léxica BM25 sobre los fragmentos de normas. Sin embeddings ni servicios."""
import json
import math
import re
import unicodedata

from . import DATOS

FRAGMENTOS = json.loads((DATOS / "normas.json").read_text(encoding="utf-8"))["fragmentos"]
_VACIAS = set("a al con de del el en es la las lo los no o para por que se su sus un una y sobre deben debe".split())


def palabras(texto: str) -> list[str]:
    plano = unicodedata.normalize("NFD", texto.lower())
    plano = "".join(c for c in plano if unicodedata.category(c) != "Mn")
    # Raíz tosca de seis letras: une «reclamo», «reclamos» y «reclamadas».
    return [p[:6] for p in re.findall(r"[a-z]{2,}", plano) if p not in _VACIAS]


_DOCS = [palabras(f"{f['titulo']} {f['texto']}") for f in FRAGMENTOS]
_LARGO = sum(map(len, _DOCS)) / len(_DOCS)


def buscar(consulta: str, k: int = 3, ambito: str | None = "administradora", k1: float = 1.4, b: float = 0.6) -> list[dict]:
    """Por defecto deja fuera las normas de reclamos del consumidor: no sustentan un contracargo."""
    terminos = sorted(set(palabras(consulta)))
    puntajes = []
    for f, doc in zip(FRAGMENTOS, _DOCS):
        if ambito and f["ambito"] != ambito:
            continue
        p = 0.0
        for t in terminos:
            n = sum(t in d for d in _DOCS)
            tf = doc.count(t)
            if tf:
                idf = math.log(1 + (len(_DOCS) - n + 0.5) / (n + 0.5))
                p += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(doc) / _LARGO))
        puntajes.append((p, f))
    puntajes.sort(key=lambda x: -x[0])
    return [{"id": f["id"], "puntaje": round(p, 3)} for p, f in puntajes[:k] if p > 0]


def por_id(i: str) -> dict | None:
    return next((f for f in FRAGMENTOS if f["id"] == i), None)
