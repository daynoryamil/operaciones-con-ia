"""Proveedor del modelo. Para cambiarlo, implementa `Proveedor.completar`."""
import json
import re
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from . import RAIZ
from .enmascarar import contiene_tarjeta

REGISTRO = RAIZ / "llamadas.jsonl"
TOPE = 128


class ErrorModelo(RuntimeError):
    pass


@dataclass
class Respuesta:
    texto: str
    modelo: str
    ms: int
    tokens_entrada: int
    tokens_salida: int


class Proveedor(Protocol):
    nombre: str

    def completar(self, sistema: str, mensaje: str) -> Respuesta: ...


def _usadas() -> int:
    if not REGISTRO.exists():
        return 0
    return sum(1 for linea in REGISTRO.read_text(encoding="utf-8").splitlines() if linea.strip())


class ClaudeCLI:
    """Llama al CLI `claude` ya autenticado, sin herramientas ni configuración local."""

    nombre = "claude-cli"

    def __init__(self, modelo: str = "haiku", espera: int = 120):
        self.modelo, self.espera = modelo, espera

    def completar(self, sistema: str, mensaje: str) -> Respuesta:
        if contiene_tarjeta(sistema + "\n" + mensaje):
            raise ErrorModelo("Bloqueado: el mensaje contiene un número de tarjeta.")
        if _usadas() >= TOPE:
            raise ErrorModelo(f"Tope de {TOPE} llamadas alcanzado.")
        with REGISTRO.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "modelo": self.modelo}) + "\n")
        orden = [
            "claude", "-p", "--model", self.modelo, "--tools", "", "--setting-sources", "", "--strict-mcp-config",
            "--no-session-persistence", "--output-format", "json", "--system-prompt", sistema, mensaje,
        ]
        try:
            # Carpeta vacía: el modelo no recibe contexto de este repositorio.
            with tempfile.TemporaryDirectory() as vacia:
                r = subprocess.run(orden, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=self.espera, cwd=vacia)
        except subprocess.TimeoutExpired as e:
            raise ErrorModelo("El modelo no respondió a tiempo.") from e
        try:
            d = json.loads(r.stdout)
        except json.JSONDecodeError as e:
            raise ErrorModelo(f"El CLI no devolvió JSON (código {r.returncode}).") from e
        if d.get("is_error") or not isinstance(d.get("result"), str):
            raise ErrorModelo(f"El CLI informó un error: {d.get('subtype')}")
        uso = d.get("usage", {})
        entrada = sum(uso.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        return Respuesta(d["result"], next(iter(d.get("modelUsage") or {self.modelo: 0})), d.get("duration_ms", 0), entrada, uso.get("output_tokens", 0))


def leer_json(texto: str) -> dict:
    """Acepta JSON con o sin cerca ```; cualquier otra cosa es un error."""
    limpio = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", texto)
    try:
        d = json.loads(limpio)
    except json.JSONDecodeError as e:
        raise ErrorModelo(f"Respuesta que no es JSON: {e.msg}") from e
    if not isinstance(d, dict):
        raise ErrorModelo("Se esperaba un objeto JSON.")
    return d
