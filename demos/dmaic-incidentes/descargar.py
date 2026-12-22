"""Descarga UCI 498 (CC BY 4.0) en crudo/ y comprueba que sea el archivo analizado.

Uso: .venv/bin/python -I descargar.py
"""
import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/498/incident+management+process+enriched+event+log.zip"
CSV = "incident_event_log.csv"
SHA256_CSV = "fd184bbfd62329cfe093e99da2ea7071905f2ead91900b448eb2635870821bef"
CRUDO = Path(__file__).resolve().parent / "crudo"


def main() -> None:
    CRUDO.mkdir(exist_ok=True)
    with urllib.request.urlopen(URL, timeout=120) as r:
        contenido = r.read(20_000_000)
    # Se lee solo el miembro esperado: no se extrae el ZIP a ciegas.
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        if z.getinfo(CSV).file_size > 100_000_000:
            sys.exit("El CSV es mucho mayor de lo esperado; no se extrae.")
        datos = z.read(CSV)
    huella = hashlib.sha256(datos).hexdigest()
    if huella != SHA256_CSV:
        sys.exit(f"El CSV cambió (sha256 {huella}). Las cifras publicadas no aplican a esta versión.")
    (CRUDO / CSV).write_bytes(datos)
    print(f"{CRUDO / CSV}: {len(datos):,} bytes, sha256 correcto")


if __name__ == "__main__":
    main()
