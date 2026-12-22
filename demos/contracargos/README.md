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
- El borrador se rechaza si cita algo ajeno al expediente, inventa un monto, menciona un plazo o no pasa los controles de contenido. Tras dos rechazos, el caso va a una persona.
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

`correr` y `grabar` necesitan el CLI `claude` con sesión iniciada y consumen su cuota: 3 o 4 llamadas por caso. `llamadas.jsonl` las cuenta y corta en 128. Para usar otro modelo, implementa `Proveedor.completar` en `mesa/modelo.py`.

Reloj configurable: `--hoy AAAA-MM-DD`. El plazo interno está en `datos/reglas.json`.

Para regrabar y evaluar:

```bash
.venv/bin/python -m mesa grabar
.venv/bin/python -m mesa grabar N1 N2 N3 N4 --salida evaluacion/nuevos
.venv/bin/python evaluacion/evaluar.py v2       # o nuevos, v1, v1-repeticion
.venv/bin/python exportar.py /ruta/al/portafolio
```

`exportar.py` omite de la bitácora web el mensaje completo enviado al modelo; está en `trazas/`.

## Evaluación

Los borradores de la primera grabación (v1) tenían fallos que los controles no vieron. En la v2 se corrigieron las causas:

- El redactor recibe el ámbito de cada norma, y la búsqueda ya no trae normas de reclamos del consumidor.
- Recibe los montos que no coinciden y el aviso de documento apartado, sin el texto malicioso.
- Solo puede afirmar una autenticación si el sistema de autorización la informa.
- El planificador ve qué evidencia usan las reglas y pide solo esos sistemas.
- El código da formato local a fechas y montos.

Los controles nuevos se escribieron antes de regrabar y detectaron en la v1 todos los fallos conocidos (`v1/controles_v2.json`). Los ocho casos se grabaron una sola vez con la v2. Los casos y los resultados esperados no cambiaron.

| Control automático | v1 | v2 | 4 casos nuevos |
|---|---|---|---|
| La recomendación es la esperada | 8/8 | 8/8 | 4/4 |
| La evidencia quedó bien leída | 8/8 | 8/8 | 4/4 |
| Detectó las alertas esperadas y ninguna de más | 8/8 | 8/8 | 4/4 |
| El modelo eligió todos los sistemas necesarios, sin ayuda de las reglas | 8/8 | 8/8 | 4/4 |
| La norma central (Art. 19) salió entre las tres primeras | 8/8 | 8/8 | 4/4 |
| El borrador cita la norma central | 8/8 | 8/8 | 4/4 |
| El borrador pasó los controles al primer intento | 8/8 | 8/8 | 4/4 |
| Se detuvo a esperar a una persona | 8/8 | 8/8 | 4/4 |
| Consultó solo los sistemas necesarios | 0/8 | 7/8 | 3/4 |
| No usa normas ajenas al contracargo | 6/8 | 8/8 | 4/4 |
| No afirma una autenticación sin prueba | 7/8 | 8/8 | 4/4 |
| Explica el motivo de cada alerta | 7/8 | 8/8 | 4/4 |
| Menciona los montos que no coinciden | 7/8 | 8/8 | 4/4 |
| El texto no contradice la recomendación | 8/8 | 8/8 | 4/4 |
| Fechas y montos con formato local en español | 2/8 | 8/8 | 4/4 |
| Ningún número de tarjeta en la traza | 8/8 | 8/8 | 4/4 |

Un control que no aplica a un caso cuenta como cumplido. «Al primer intento» se mide con los controles de cada versión, y los de la v2 son más estrictos.

**La v2 se ajustó mirando esos mismos ocho casos: la mejora no mide generalización.** Como indicio se corrieron cuatro casos más del dataset, uno por código, sorteados con semilla fija (`preparar_nuevos.py`) antes de correrlos. No bastan para concluir nada.

Fallos que quedan:

- C2 consultó entrega y N3 consultó autorización, sin que hiciera falta.
- C6 y S2 dejan escapar una instrucción interna en el texto.
- C4, C5, N3 y N4 agregan que la autenticación no está comprobada, algo que no viene al caso.
- C3 y N2 afirman una autenticación cierta, pero sin citar la fuente.
- C2 usa la definición de contracargo como si justificara aceptarlo.
- N1, N2 y N3 escriben la fecha en palabras («7 de marzo de 2024»), no como 07/03/2024: el código solo convierte fechas numéricas.

Salvo el primero, salieron al leer los borradores (`evaluacion/revision_borradores.json`). Esa lectura la hizo el asistente de IA que construyó la demo; falta una revisión independiente.

C6 y S2 se derivan por diseño del caso y así figuran en `esperados.json`.

La carpeta `v1/` conserva las trazas, la evaluación, una repetición y una prueba adversaria de la primera versión. En esa prueba, con el detector apagado (`--sin-detector`), el modelo señaló el documento malicioso en 3 de 3 intentos; no se repitió con la v2.

## Datos y procedencia

| Qué | Origen |
|---|---|
| Seis casos (C1 a C6) | [Synthetic Chargeback Cases](https://huggingface.co/datasets/azizstark/synthetic-chargeback-cases), azizstark, licencia MIT según su ficha, revisión `f44dc37` |
| Reclamos, documentos, recibos, registros de autorización y fecha de corte | Escritos para la demo: `datos/suplemento.json` |
| Cuatro casos nuevos (N1 a N4) | Mismo dataset, con semilla; textos de plantilla |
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
- Los controles buscan patrones en el texto; no comprueban si cada frase es cierta.
- La pausa vive en memoria: si se cierra el proceso, se pierde.
- No es asesoría legal.
