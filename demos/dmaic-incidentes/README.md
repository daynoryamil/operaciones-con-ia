# Dónde espera el trabajo: DMAIC sobre incidentes reales

Análisis reproducible de un registro público de incidentes de TI. Aplica herramientas DMAIC para ver dónde se va el tiempo antes de decidir qué automatizar.

**Son incidentes de una mesa de ayuda de TI, no datos de pagos.** Proceso genérico; no representa a ninguna empresa. Es un proyecto de portafolio, sin implementación ni ahorros medidos.

## Reproducir

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -I descargar.py     # 2,4 MB; verifica el sha256 del CSV
.venv/bin/python -I analizar.py      # escribe resultados/dmaic.json
.venv/bin/python -I -m pytest -q pruebas
```

`analizar.py --copiar RUTA/dmaic.json` deja otra copia, por ejemplo en `public/dmaic/` del sitio. `crudo/` no se versiona. Las pruebas que releen el CSV se omiten si falta `crudo/`; tres de ellas recalculan las cifras principales con la biblioteca estándar, sin pandas ni `analizar.py`.

## Cifras principales

| Medida | Valor |
|---|---|
| Casos / con fecha de resolución | 24.918 / 23.362 |
| Mediana y P90 de resolución | 22,1 h y 381,5 h |
| Pasaron por «esperando información del usuario» | 5.470 (23,4 % de los resueltos) |
| Horas totales de esos casos | 46,9 % |
| Horas transcurridas en ese estado | 29,6 % |
| Marcados fuera de SLA | 36,6 % de 24.918 (38,2 % de los resueltos) |

El 46,9 % no es tiempo de espera: es toda la duración de los casos que esperaron. La espera directa es el 29,6 %.

## Decisiones

- **Tiempo:** `resolved_at - opened_at`, en horas calendario. Prioridad y reasignaciones son las del último evento.
- **Cuantiles:** interpolación lineal. Con el método `higher` los P90 por segmento suben hasta 1,4 h; la mediana global no cambia.
- **Sin fecha de resolución (1.556):** fuera de los tiempos. De ellos, 1.543 aparecen resueltos desde el primer evento; si entraran con 0 h, la mediana sería 16,0 h y el P90 360,8 h.
- **Fechas incoherentes:** no hay duraciones negativas. En 6 casos el registro es anterior a la apertura y en 5 lo es el primer evento; se conservan y sus tramos se recortan.
- **`made_sla`:** la ficha de UCI lo describe como «si excedió el SLA», al revés de su nombre. Se lee `true` = cumplió: empieza en `true`, nunca vuelve de `false` a `true`, y las medianas son 1,1 h (`true`) y 201,4 h (`false`). El cambio ocurre al cerrar el caso (9.113 de 9.114), no al resolverlo, y marca fuera de SLA a casi todos los críticos y altos.
- **Gráfico p:** 14 semanas densas, límites propios de cada semana y ajuste p′ de Laney (σz = 10,5) por sobredispersión. El pico de marzo coincide con dos semanas casi sin cierres registrados. No hay línea base estable que congelar.
- **Horas por estado:** cada evento retiene el caso hasta el siguiente, recortado entre apertura y resolución. «Active» puede incluir cola: el registro no mide trabajo efectivo.
- **Causas:** «respaldada» si el estado retiene al menos 5 % de las horas; «descartada» si toca menos de 5 % o la diferencia va al revés. El 5 % es un criterio propio, fijado después de explorar los datos.

## Límites

- Todo es asociación. Entre los casos aún abiertos a las 24, 72 y 168 h, los que ya habían esperado no tardan más en conjunto. El registro ubica el tiempo; no prueba que la espera sea la causa.
- En prioridad crítica la mediana baja con 3 o más reasignaciones (95,2 h con n = 112; 49,1 h con n = 27), pero el IC 95 % de la diferencia incluye el cero y el signo cambia si se usa la prioridad inicial.
- Es una sola organización, en 2016. No se conoce el criterio de extracción del registro.

## Fuente y licencia de los datos

Amaral, C., Fantinato, M. y Peres, S. (2018). *Incident management process enriched event log*. UCI Machine Learning Repository. https://doi.org/10.24432/C57S4H. Licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `resultados/dmaic.json` contiene agregados derivados de ese registro; los autores no avalan este análisis.
