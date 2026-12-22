"""Calcula todas las cifras de la demo y exporta resultados/dmaic.json (agregado, sin filas por caso).

Uso: .venv/bin/python -I analizar.py [--copiar RUTA/dmaic.json]

Decisiones (detalle en README.md):
- Tiempo de resolución = resolved_at - opened_at, en horas calendario. Incluye noches y fines de semana.
- Los tiempos usan solo casos con resolved_at; made_sla usa todos los casos.
- Prioridad y reasignaciones: las del último evento de cada caso.
- Horas por estado: cada evento retiene el caso hasta el siguiente, recortado a [apertura, resolución].
- Cuantiles con interpolación lineal (tipo 7, el predeterminado de numpy).
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent
CSV = RAIZ / "crudo" / "incident_event_log.csv"
SALIDA = RAIZ / "resultados" / "dmaic.json"

PRIORIDADES = ["1 - Critical", "2 - High", "3 - Moderate", "4 - Low"]
ESTADOS = [
    "New", "Active", "Awaiting User Info", "Awaiting Vendor",
    "Awaiting Problem", "Awaiting Evidence", "Resolved", "Otros",
]
ESPERA = "Awaiting User Info"
# Semanas (lunes a domingo) con volumen. Después del 5 de junio quedan 245 casos sueltos en 8 meses.
SEMANAS = pd.date_range("2016-02-29", periods=14, freq="7D")
CORTES_H = [0, 0.25, 1, 4, 12, 24, 72, 168, 336, 720, 1440, np.inf]
SEMILLA = 498
REMUESTREOS = 4000


def horas(delta: pd.Series) -> pd.Series:
    return delta.dt.total_seconds() / 3600


def leer(ruta: Path = CSV) -> pd.DataFrame:
    e = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    for c in ["opened_at", "sys_created_at", "sys_updated_at", "resolved_at", "closed_at"]:
        # Formato estricto día/mes/año: una fecha ilegible detiene el script.
        e[c] = pd.to_datetime(e[c].where(e[c] != "?"), format="%d/%m/%Y %H:%M")
    for c in ["reassignment_count", "reopen_count", "sys_mod_count"]:
        e[c] = e[c].astype(int)
    e["orden"] = range(len(e))
    return e.sort_values(["number", "sys_updated_at", "sys_mod_count", "orden"], kind="stable")


def construir_casos(e: pd.DataFrame) -> pd.DataFrame:
    g = e.groupby("number")
    c, primero = g.last(), g.first()
    c["h"] = horas(c.resolved_at - c.opened_at)
    c["h_cierre"] = horas(c.closed_at - c.opened_at)
    c["fuera"] = c.made_sla == "false"
    c["p"] = c.priority.map({p: i for i, p in enumerate(PRIORIDADES)}).astype(int)
    c["p_inicial"] = primero.priority.map({p: i for i, p in enumerate(PRIORIDADES)}).astype(int)
    c["r"] = c.reassignment_count.clip(upper=3)
    c["cambio_prioridad"] = g.priority.nunique() > 1
    c["reabierto"] = c.reopen_count > 0
    c["fuera_horario"] = ~c.opened_at.dt.hour.between(8, 17) | (c.opened_at.dt.day_of_week >= 5)
    c["primer_evento"] = primero.sys_updated_at
    c["creado"] = primero.sys_created_at
    c["primer_estado"] = primero.incident_state
    for nombre, estado in [("espera", ESPERA), ("proveedor", "Awaiting Vendor"), ("problema", "Awaiting Problem")]:
        c[nombre] = e.incident_state.eq(estado).groupby(e.number).any()
    c["h_primera_espera"] = horas(
        e[e.incident_state == ESPERA].groupby("number").sys_updated_at.first() - c.opened_at
    )
    c["h_primera_reasignacion"] = horas(
        e[e.reassignment_count > 0].groupby("number").sys_updated_at.first() - c.opened_at
    )
    c["semana"] = c.opened_at.dt.normalize() - pd.to_timedelta(c.opened_at.dt.day_of_week, unit="D")
    c["semana_cierre"] = c.closed_at.dt.normalize() - pd.to_timedelta(c.closed_at.dt.day_of_week, unit="D")
    return c


def horas_por_estado(e: pd.DataFrame, res: pd.DataFrame) -> pd.DataFrame:
    x = e[e.number.isin(res.index)][["number", "incident_state", "sys_updated_at"]].copy()
    ini, fin = x.number.map(res.opened_at), x.number.map(res.resolved_at)
    sig = x.groupby("number").sys_updated_at.shift(-1).fillna(fin)
    x["h"] = horas(sig.clip(lower=ini, upper=fin) - x.sys_updated_at.clip(lower=ini, upper=fin))
    x["estado"] = x.incident_state.where(x.incident_state.isin(ESTADOS), "Otros")
    t = x.pivot_table(index="number", columns="estado", values="h", aggfunc="sum", fill_value=0.0)
    t = t.reindex(index=res.index, columns=ESTADOS, fill_value=0.0)
    t["Otros"] += res.h - t.sum(axis=1)  # tramo entre la apertura y el primer evento
    return t


def resumen(h: pd.Series) -> dict:
    if len(h) == 0:
        return {"n": 0, "med": None, "p75": None, "p90": None, "h": 0}
    q = np.quantile(h, [0.5, 0.75, 0.9], method="linear")
    return {"n": len(h), "med": round(q[0], 3), "p75": round(q[1], 3), "p90": round(q[2], 3), "h": round(h.sum(), 1)}


def comparar(res: pd.DataFrame, col: str) -> dict:
    con = res[col].astype(bool)
    return {
        "con": resumen(res.h[con]),
        "sin": resumen(res.h[~con]),
        "pct_casos": round(con.mean(), 5),
        "pct_horas": round(res.h[con].sum() / res.h.sum(), 5),
        "prioridad": [
            {"con": resumen(q.h[q[col].astype(bool)]), "sin": resumen(q.h[~q[col].astype(bool)])}
            for _, q in res.groupby("p")
        ],
    }


def ic_mediana(a: np.ndarray, b: np.ndarray) -> list[float]:
    """IC95 % por remuestreo (percentil) de mediana(a) - mediana(b)."""
    rng = np.random.default_rng(SEMILLA)
    ma = [np.median(rng.choice(a, len(a))) for _ in range(REMUESTREOS)]
    mb = [np.median(rng.choice(b, len(b))) for _ in range(REMUESTREOS)]
    return [round(v, 1) for v in np.percentile(np.subtract(ma, mb), [2.5, 97.5])]


def contraste_reasignacion(res: pd.DataFrame, col: str) -> list[dict]:
    sal = []
    for _, q in res.groupby(col):
        a, b = q.h[q.r == 3].to_numpy(), q.h[q.r == 0].to_numpy()
        sal.append({"cero": resumen(pd.Series(b)), "tres": resumen(pd.Series(a)), "ic": ic_mediana(a, b)})
    return sal


def corte_temporal(res: pd.DataFrame, col: str) -> list[dict]:
    """Entre los casos aún abiertos a las L horas, tiempo restante según lo ocurrido ANTES de L.

    Quita la ventaja de los casos largos, que tienen más ocasiones de esperar o de ser reasignados.
    """
    sal = []
    for lim in (24, 72, 168):
        a = res[res.h > lim]
        antes = a[col] <= lim
        sal.append({"L": lim, "con": resumen(a.h[antes] - lim), "sin": resumen(a.h[~antes] - lim)})
    return sal


def grafico_p(n: np.ndarray, x: np.ndarray) -> dict:
    """Límites p de cada subgrupo y ajuste de Laney (p') por sobredispersión."""
    p = x.sum() / n.sum()
    se = np.sqrt(p * (1 - p) / n)
    z = (x / n - p) / se
    sz = np.abs(np.diff(z)).mean() / 1.128
    fuera = lambda k: int((np.abs(x / n - p) > 3 * se * k).sum())
    return {
        "centro": round(p, 5), "sigma_z": round(sz, 3),
        "chi2_gl": round((z**2).sum() / (len(z) - 1), 1),
        "fuera_clasico": fuera(1), "fuera_laney": fuera(sz),
    }


def muestra_piloto(p1: float, reduccion: float) -> int:
    """Casos por brazo, dos proporciones, alfa 5 % bilateral y potencia 80 %, asignación por caso."""
    p2 = p1 * (1 - reduccion)
    return math.ceil((1.959964 + 0.841621) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2)


def analizar() -> dict:
    e = leer()
    c = construir_casos(e)
    res = c[c.h.notna()].copy()
    est = horas_por_estado(e, res)
    total_h = res.h.sum()

    # Aditivo: una celda por prioridad x reasignaciones; el navegador suma según el filtro.
    categorias = res.groupby("category").h.sum().sort_values(ascending=False).index.tolist()
    toca = pd.DataFrame({s: e.incident_state.eq(s).groupby(e.number).any() for s in ESTADOS[:-1]})
    celdas = []
    for p in range(4):
        for r in range(4):
            t, q = c[(c.p == p) & (c.r == r)], res[(res.p == p) & (res.r == r)]
            cat = q.groupby("category").h.agg(["size", "sum"]).reindex(categorias, fill_value=0)
            sem = t.groupby("semana").fuera.agg(["size", "sum"]).reindex(SEMANAS, fill_value=0)
            celdas.append({
                "p": p, "r": r, "total": len(t), "fuera": int(t.fuera.sum()), "n": len(q), "h": round(q.h.sum(), 1),
                "espera_n": int(q.espera.sum()), "espera_h": round(q.h[q.espera].sum(), 1),
                "estado_h": est.loc[q.index].sum().round(1).tolist(),
                "estado_n": [*(int(v) for v in toca.loc[q.index].sum()), None],
                "cat_n": cat["size"].tolist(), "cat_h": cat["sum"].round(1).tolist(),
                "sem_n": sem["size"].tolist(), "sem_x": [int(v) for v in sem["sum"]],
                "hist": np.histogram(q.h, bins=CORTES_H)[0].tolist(),
            })

    # No aditivo: medianas y percentiles exactos para las 25 combinaciones de filtros.
    combos = {}
    for p in [None, 0, 1, 2, 3]:
        for r in [None, 0, 1, 2, 3]:
            q = res[((res.p == p) if p is not None else True) & ((res.r == r) if r is not None else True)] \
                if (p is not None or r is not None) else res
            clave = f"{'*' if p is None else p}{'*' if r is None else r}"
            combos[clave] = {**resumen(q.h), "con": resumen(q.h[q.espera]), "sin": resumen(q.h[~q.espera])}

    sinres = c[c.h.isna()]
    flips = e[(e.made_sla == "false") & (e.groupby("number").made_sla.shift() == "true")]
    regresos = e[(e.made_sla == "true") & (e.groupby("number").made_sla.shift() == "false")]
    rapidos = res[res.h <= 1]
    tramos = pd.cut(c.h_cierre, [-1, 120, 160, 200, 300, np.inf])
    mod = c.p == 2
    sem = c.groupby("semana").fuera.agg(["size", "sum"]).reindex(SEMANAS)
    ch = e[e.incident_state == "Closed"].groupby("number").sys_updated_at.first()
    cierres = c.groupby("semana_cierre").size().reindex(SEMANAS, fill_value=0)

    return {
        "meta": {
            "fuente": "UCI 498, Incident management process enriched event log",
            "url": "https://archive.ics.uci.edu/dataset/498/incident+management+process+enriched+event+log",
            "doi": "10.24432/C57S4H", "licencia": "CC BY 4.0",
            "autores": "Claudio Amaral, Marcelo Fantinato, Sarajane Peres",
            "eventos": len(e), "casos": len(c), "resueltos": len(res), "semilla": SEMILLA, "remuestreos": REMUESTREOS,
        },
        "ejes": {
            "estados": ESTADOS, "categorias": categorias,
            "semanas": [s.strftime("%Y-%m-%d") for s in SEMANAS],
            "cortes_h": [x if np.isfinite(x) else None for x in CORTES_H],
        },
        "celdas": celdas,
        "combos": combos,
        "calidad": {
            "sin_resolucion": len(sinres),
            "sin_resolucion_ya_resueltos": int((sinres.primer_estado == "Resolved").sum()),
            # Los que ya nacen en estado Resolved entran con 0 h; los otros 13 no permiten estimar nada.
            "sensibilidad": resumen(pd.concat([res.h, sinres.h[sinres.primer_estado == "Resolved"].fillna(0)])),
            "duracion_negativa": int((res.h < 0).sum()), "duracion_cero": int((res.h == 0).sum()),
            "registro_antes_de_apertura": int((c.creado < c.opened_at).sum()),
            "evento_antes_de_apertura": int((c.primer_evento < c.opened_at).sum()),
            "cierre_antes_de_resolucion": int((c.closed_at < c.resolved_at).sum()),
            "estado_invalido_eventos": int((e.incident_state == "-100").sum()),
            "fuera_de_semanas": int((~c.semana.isin(SEMANAS)).sum()),
        },
        "sla": {
            "fuera": int(c.fuera.sum()), "pct": round(c.fuera.mean(), 5), "pct_resueltos": round(res.fuera.mean(), 5),
            "med_true": round(res.h[~res.fuera].median(), 3), "med_false": round(res.h[res.fuera].median(), 3),
            "cambios": len(flips), "cambios_al_cerrar": int((flips.incident_state == "Closed").sum()),
            "regresos": len(regresos), "inicia_true": int((e.groupby("number").made_sla.first() == "true").sum()),
            "prioridad": [round(v, 5) for v in c.groupby("p").fuera.mean()],
            "rapidos": [{"n": len(q), "fuera": int(q.fuera.sum())} for _, q in rapidos.groupby("p")],
            "moderada_por_cierre": [
                {"n": int(((tramos == t) & mod).sum()), "fuera": int(c.fuera[(tramos == t) & mod].sum())}
                for t in tramos.cat.categories
            ],
            "resolucion_a_cierre_med": round(horas(res.closed_at - res.resolved_at).median(), 2),
            "cierres_10_23_mar": int(ch.between("2016-03-10", "2016-03-24", inclusive="left").sum()),
            "cierres_24_mar": int((ch.dt.normalize() == "2016-03-24").sum()),
            "cierres_semana": cierres.tolist(),
        },
        "grafico_p": grafico_p(sem["size"].to_numpy(), sem["sum"].to_numpy(dtype=float)),
        "espera": {
            **comparar(res, "espera"),
            "pct_horas_en_estado": round(est[ESPERA].sum() / total_h, 5),
            "inicio_med": round(res.h_primera_espera[res.espera].median(), 2),
            "en_estado_med": round(est[ESPERA][res.espera].median(), 2),
            "corte": corte_temporal(res, "h_primera_espera"),
            "corte_24_prioridad": [corte_temporal(q, "h_primera_espera")[0] for _, q in res.groupby("p")],
            "cola_pct_en_estado": round(est[ESPERA][res.h > res.h.quantile(0.9)].sum() / res.h[res.h > res.h.quantile(0.9)].sum(), 5),
        },
        "reasignacion": {
            "pct_casos": round((res.r > 0).mean(), 5), "pct_horas": round(res.h[res.r > 0].sum() / total_h, 5),
            "por_prioridad": contraste_reasignacion(res, "p"),
            "por_prioridad_inicial": contraste_reasignacion(res, "p_inicial"),
            "criticos": int((res.p == 0).sum()),
            "criticos_cambio": int(((res.p == 0) & res.cambio_prioridad).sum()),
            "corte": corte_temporal(res, "h_primera_reasignacion"),
        },
        "causas": {
            "proveedor": {
                **comparar(res, "proveedor"),
                "pct_horas_en_estado": round(est["Awaiting Vendor"].sum() / total_h, 5),
            },
            "reapertura": comparar(res, "reabierto"),
            "conocimiento": comparar(res.assign(k=res.knowledge == "true"), "k"),
            "horario": comparar(res, "fuera_horario"),
            "telefono": round((res.contact_type == "Phone").mean(), 5),
        },
        "piloto": {
            "base": round(res.espera.mean(), 5),
            "muestra": [{"reduccion": d, "n": muestra_piloto(res.espera.mean(), d)} for d in (0.1, 0.2, 0.3)],
        },
    }


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--copiar", type=Path, help="copia adicional del JSON, por ejemplo en public/ del sitio")
    arg = a.parse_args()
    texto = json.dumps(analizar(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    for ruta in filter(None, [SALIDA, arg.copiar]):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto + "\n", encoding="utf-8")
        print(f"{ruta}: {len(texto) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
