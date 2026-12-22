"""Fija las cifras publicadas. La parte independiente no usa pandas ni analizar.py: relee el CSV crudo."""
import csv
import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "crudo" / "incident_event_log.csv"
JSON = RAIZ / "resultados" / "dmaic.json"


@pytest.fixture(scope="session")
def d():
    return json.loads(JSON.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def crudo():
    if not CSV.exists():
        pytest.skip("falta crudo/: ejecuta descargar.py")
    casos = defaultdict(list)
    with CSV.open(encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            casos[fila["number"]].append(fila)
    fecha = lambda t: datetime.strptime(t, "%d/%m/%Y %H:%M")
    for ev in casos.values():
        ev.sort(key=lambda x: (fecha(x["sys_updated_at"]), int(x["sys_mod_count"])))
    sal = []
    for ev in casos.values():
        u = ev[-1]
        fin = None if u["resolved_at"] == "?" else fecha(u["resolved_at"])
        ini = fecha(u["opened_at"])
        en_espera = 0.0
        if fin:
            for a, b in zip(ev, [*ev[1:], None]):
                if a["incident_state"] == "Awaiting User Info":
                    t0 = min(max(fecha(a["sys_updated_at"]), ini), fin)
                    t1 = fin if b is None else min(max(fecha(b["sys_updated_at"]), ini), fin)
                    en_espera += (t1 - t0).total_seconds() / 3600
        sal.append({
            "h": None if fin is None else (fin - ini).total_seconds() / 3600,
            "espera": any(x["incident_state"] == "Awaiting User Info" for x in ev),
            "en_espera": en_espera, "sla": u["made_sla"],
            "p": u["priority"], "r": int(u["reassignment_count"]),
        })
    return sal


def p90(v):
    v = sorted(v)
    k = 0.9 * (len(v) - 1)
    i = int(k)
    return v[i] + (k - i) * (v[min(i + 1, len(v) - 1)] - v[i])


# --- recálculo independiente desde el crudo ---

def test_linea_base_independiente(crudo, d):
    h = [c["h"] for c in crudo if c["h"] is not None]
    assert len(crudo) == d["meta"]["casos"] == 24918
    assert len(h) == d["combos"]["**"]["n"] == 23362
    assert statistics.median(h) == pytest.approx(22.1, abs=0.001)
    assert p90(h) == pytest.approx(d["combos"]["**"]["p90"], abs=0.001)


def test_espera_independiente(crudo, d):
    r = [c for c in crudo if c["h"] is not None]
    w = [c for c in r if c["espera"]]
    total = sum(c["h"] for c in r)
    assert len(w) == 5470
    assert len(w) / len(r) == pytest.approx(d["espera"]["pct_casos"], abs=1e-5)
    assert sum(c["h"] for c in w) / total == pytest.approx(d["espera"]["pct_horas"], abs=1e-5)
    assert sum(c["en_espera"] for c in r) / total == pytest.approx(d["espera"]["pct_horas_en_estado"], abs=1e-4)


def test_critica_y_sla_independientes(crudo, d):
    crit = [c for c in crudo if c["p"] == "1 - Critical" and c["h"] is not None]
    cero = [c["h"] for c in crit if c["r"] == 0]
    tres = [c["h"] for c in crit if c["r"] >= 3]
    assert (len(cero), len(tres)) == (112, 27)
    assert statistics.median(cero) == pytest.approx(95.242, abs=0.001)
    assert statistics.median(tres) == pytest.approx(49.1, abs=0.001)
    assert sum(c["sla"] == "false" for c in crudo) == d["sla"]["fuera"] == 9115


# --- cifras publicadas ---

def test_titulares(d):
    g = d["combos"]["**"]
    assert (round(g["med"], 1), round(g["p90"], 1)) == (22.1, 381.5)
    e = d["espera"]
    assert [round(100 * e[k]) for k in ("pct_casos", "pct_horas", "pct_horas_en_estado")] == [23, 47, 30]
    assert round(100 * d["sla"]["pct"], 1) == 36.6


def test_inversion_en_critica_no_es_concluyente(d):
    r = d["reasignacion"]
    crit = r["por_prioridad"][0]
    assert crit["tres"]["med"] < crit["cero"]["med"]
    assert crit["ic"][0] < 0 < crit["ic"][1]
    inicial = r["por_prioridad_inicial"][0]
    assert inicial["tres"]["med"] > inicial["cero"]["med"]  # el signo cambia con la prioridad de apertura
    assert r["por_prioridad"][2]["ic"][0] > 0


def test_made_sla_se_marca_al_cerrar(d):
    s = d["sla"]
    assert (s["cambios"], s["cambios_al_cerrar"], s["regresos"]) == (9114, 9113, 0)
    assert s["cierres_semana"][2] == 35 and s["cierres_24_mar"] == 3122


def test_corte_temporal_no_respalda_que_esperar_alargue(d):
    for fila in d["espera"]["corte"]:
        assert fila["con"]["med"] < fila["sin"]["med"]


def test_grafico_p(d):
    """Repite los límites a mano desde las celdas: así los suma el navegador."""
    n = [sum(c["sem_n"][i] for c in d["celdas"]) for i in range(14)]
    x = [sum(c["sem_x"][i] for c in d["celdas"]) for i in range(14)]
    p = sum(x) / sum(n)
    se = [(p * (1 - p) / k) ** 0.5 for k in n]
    z = [(a / b - p) / s for a, b, s in zip(x, n, se)]
    sz = sum(abs(b - a) for a, b in zip(z, z[1:])) / 13 / 1.128
    g = d["grafico_p"]
    assert (p, sz) == (pytest.approx(g["centro"], abs=1e-5), pytest.approx(g["sigma_z"], abs=1e-3))
    assert sum(abs(v) > 3 for v in z) == g["fuera_clasico"] == 12
    assert sum(abs(v) > 3 * sz for v in z) == g["fuera_laney"] == 1


# --- coherencia interna del JSON ---

def test_celdas_suman_a_los_combos(d):
    for clave, combo in d["combos"].items():
        c = [x for x in d["celdas"] if clave[0] in ("*", str(x["p"])) and clave[1] in ("*", str(x["r"]))]
        assert sum(x["n"] for x in c) == combo["n"] == sum(sum(x["hist"]) for x in c)
        assert sum(x["espera_n"] for x in c) == combo["con"]["n"]
        assert sum(x["h"] for x in c) == pytest.approx(combo["h"], abs=2)
        assert sum(sum(x["estado_h"]) for x in c) == pytest.approx(combo["h"], abs=2)
        assert sum(sum(x["cat_h"]) for x in c) == pytest.approx(combo["h"], abs=5)


def test_peso_del_json():
    assert JSON.stat().st_size < 1_000_000
