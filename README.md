# Operaciones con IA: medir primero, automatizar después

Dos demos conectadas de mejora de procesos e inteligencia artificial. Proceso genérico; no representa a ninguna empresa.

**Pruébalas:** [daynoryamil.vercel.app/pagos](https://daynoryamil.vercel.app/pagos)

| Demo | Qué hace | Datos |
|---|---|---|
| [`demos/dmaic-incidentes`](demos/dmaic-incidentes) | Aplica DMAIC para ubicar dónde se acumulan las horas: línea base, gráfico p′, Pareto, estratificación, Ishikawa, 5 porqués, BPMN y plan de piloto | Incidentes reales de una mesa de TI (no son datos de pagos) |
| [`demos/contracargos`](demos/contracargos) | Un agente en LangGraph arma el expediente de un contracargo, cita la norma y propone una respuesta; las reglas viven en código y una persona decide | Sintéticos, con API simuladas |

Cada carpeta explica cómo reproducirla, sus pruebas y sus límites.

## Lo que no es
- No está integrado con ningún sistema real ni procesa datos de tarjetas reales.
- La página muestra ejecuciones grabadas del agente; solo las reglas se recalculan en vivo.
- El análisis DMAIC muestra asociaciones, no causas, y no promete ahorros.

## Licencias
El código es MIT (ver `LICENSE`). Los datos y textos de terceros conservan sus condiciones:

- **Incident management process enriched event log**, CC BY 4.0. Amaral, C., Fantinato, M., & Peres, S. (2018). UCI Machine Learning Repository. https://doi.org/10.24432/C57S4H. Aquí se publican resultados agregados, no el archivo original.
- **[Synthetic Chargeback Cases](https://huggingface.co/datasets/azizstark/synthetic-chargeback-cases)**, azizstark, MIT según su ficha. Se usan pocos casos, completados con textos escritos para la demo.
- **Normas de ASFI:** fragmentos breves citados con enlace a la fuente oficial. No es asesoría legal.
- **Condiciones de disputa de Visa:** solo número, resumen propio y enlace. Las marcas pertenecen a sus dueños; no hay afiliación.

## In English
Two connected demos: a DMAIC analysis that locates where work waits, using real public IT incident data, and a LangGraph agent that builds a chargeback file on synthetic data while a person makes the decision. Generic process; it does not represent any company.
