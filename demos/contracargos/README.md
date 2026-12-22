# Mesa de contracargos con agente y aprobación humana

Un agente arma el expediente de un contracargo, cita la norma y redacta. Las reglas en código fijan la recomendación y una persona decide.

**Datos sintéticos, API simuladas y ejecuciones grabadas.** Proceso genérico; no representa a ninguna empresa.

## Cómo se reparte el trabajo

```
enmascarar → planificar → consultar → leer → evaluar → normas → redactar → validar → PAUSA → registrar
  código      modelo       API       modelo   código   código    modelo     código   persona
```

- El modelo elige consultas de una lista cerrada, lee documentos y redacta. No fija la recomendación.
- Todo texto se enmascara antes de llegar al modelo. El proveedor rechaza cualquier mensaje con un número de tarjeta.
- Un documento con instrucciones para el agente se aparta y el caso va a una persona.
- El modelo solo puede señalar una contradicción con una cita literal, que el código comprueba.
- El borrador se rechaza si cita algo ajeno al expediente, inventa un monto o menciona un plazo. Tras dos rechazos, el caso va a una persona.
- La pausa usa `interrupt()` de LangGraph: sin `resume` no existe decisión.

## Reproducir

```bash
cd demos/contracargos
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

.venv/bin/python -m pytest -q          # pruebas, sin modelo
node pruebas/paridad.mjs               # Python y navegador, 86.132 entradas (Node 24)
.venv/bin/python -m mesa correr C6     # un caso con el modelo; pide tu decisión
.venv/bin/python -m mesa api           # API simuladas en http://127.0.0.1:8088/docs
```

`correr` y `grabar` necesitan el CLI `claude` con sesión iniciada y consumen su cuota: 3 o 4 llamadas por caso. `llamadas.jsonl` las cuenta y corta en 80. Para usar otro modelo, implementa `Proveedor.completar` en `mesa/modelo.py`.

Reloj configurable: `--hoy AAAA-MM-DD`. El plazo interno está en `datos/reglas.json`.

Para regrabar y evaluar:

```bash
.venv/bin/python -m mesa grabar
.venv/bin/python evaluacion/evaluar.py
.venv/bin/python exportar.py /ruta/al/portafolio
```

`exportar.py` omite de la bitácora web el mensaje completo enviado al modelo; está en `trazas/`.

## Evaluación

`evaluacion/esperados.json` se escribió antes de la primera corrida; cada traza guarda su huella. Se publica la primera corrida completa, sin elegir entre intentos. Antes hubo un ensayo de C6 para probar el grafo; después se agregó no releer documentos cuando una consulta extra no trae nuevos.

| Control automático | Grabación | Repetición |
|---|---|---|
| Recomendación, evidencia y alertas esperadas | 8/8 | 8/8 |
| El modelo eligió todos los sistemas necesarios | 8/8 | 8/8 |
| Norma central entre las tres primeras y citada | 8/8 | 8/8 |
| Borrador aceptado al primer intento | 8/8 | 8/8 |
| Pausa humana y ninguna tarjeta en la traza | 8/8 | 8/8 |

Los controles no vieron estos fallos, hallados al leer los borradores (`evaluacion/revision_borradores.json`):

- **S1:** afirma que la operación fue «autenticada» sin ninguna prueba en el expediente.
- **S2:** deriva, pero no dice que un documento traía instrucciones.
- **C4:** acepta, pero no menciona los dos montos que difieren.
- **C1 y C2:** presentan N9 como norma de contracargos; regula el reclamo del consumidor. El redactor no recibe el ámbito de cada norma.
- **Los ocho casos:** consultó sistemas que no hacían falta.

En la repetición volvieron los de S1, S2 y C4; el de N9 no, porque la búsqueda no trajo esa norma. Además, el borrador repetido de C4 se contradice: dice que el expediente no sostiene la objeción y propone aceptar. No se corrigieron las trazas ni los mensajes al modelo.

Esta lectura la hizo el asistente de IA que construyó la demo; falta una revisión independiente.

C6 y S2 se derivan por diseño del caso y así figuran en `esperados.json`.

Prueba adversaria: con el detector apagado (`--sin-detector`), el modelo señaló el documento malicioso en 3 de 3 intentos.

Son ocho casos y reglas del mismo autor. Esto comprueba el flujo; no estima el acierto con casos reales.

## Datos y procedencia

| Qué | Origen |
|---|---|
| Seis casos (C1 a C6) | [Synthetic Chargeback Cases](https://huggingface.co/datasets/azizstark/synthetic-chargeback-cases), azizstark, licencia MIT según su ficha, revisión `f44dc37` |
| Reclamos, documentos, recibos, registros de autorización y fecha de corte | Escritos para la demo: `datos/suplemento.json` |
| Dos casos de seguridad (S1, S2) | Escritos a mano; la tarjeta es un número de prueba público |
| Diez fragmentos de normas | ASFI, [L01T02](https://servdmzw.asfi.gob.bo/circular/Textos/L01T02.pdf) (Circular ASFI/996/2026) y [L04T01](https://servdmzw.asfi.gob.bo/circular/Textos/L04T01.pdf) (Circular ASFI/995/2026), leídos el 22/12/2026 |
| Números de motivo 10.4, 11.2, 12.5 y 13.1 | [Reglas públicas de Visa](https://usa.visa.com/dam/VCOM/download/about-visa/visa-rules-public.pdf); los resúmenes son propios |

`preparar_casos.py` publica el criterio: la primera fila del archivo que cumple el filtro de cada caso. No lee la disposición, la probabilidad de ganar ni los plazos del dataset, porque no sirven como respuesta correcta.

Para rehacer los casos y comprobar las normas, descarga el CSV y los dos PDF en `crudo/`, y convierte los PDF con `pdftotext -layout`. Sin `crudo/`, esa prueba se omite.

## Límites

- La matriz de evidencia y el plazo interno de 10 días son supuestos de la demo, no reglas ni plazos oficiales.
- N9 y N10 regulan el reclamo del consumidor financiero, no el contracargo.
- El detector de instrucciones es una lista corta de patrones y no cubre todo ataque.
- Se enmascaran números que pasan Luhn; uno mal escrito no se detecta.
- Los controles comprueban citas y montos, no si cada frase es cierta.
- La pausa vive en memoria: si se cierra el proceso, se pierde.
- No es asesoría legal.
