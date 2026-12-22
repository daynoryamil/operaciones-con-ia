/**
 * Compara mesa/reglas.py con navegador/motor.ts en todas las combinaciones:
 * 4 códigos × 3 estados por evidencia × 16 mezclas de señales × días 0 a 12.
 * Uso: node pruebas/paridad.mjs [ruta/a/motor.ts]
 */
import { spawnSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const raiz = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const { decidir } = await import(pathToFileURL(resolve(process.argv[2] ?? `${raiz}/navegador/motor.ts`)))
const leer = (r) => JSON.parse(readFileSync(`${raiz}/${r}`, 'utf8'))
const M = leer('datos/reglas.json')

const entradas = []
const senales = Object.keys(M.senales)
for (const [codigo, c] of Object.entries(M.codigos)) {
  const n = 3 ** c.evidencias.length
  for (let i = 0; i < n; i++) {
    const evidencia = Object.fromEntries(c.evidencias.map((k, j) => [k, ['no', 'si', 'contra'][Math.floor(i / 3 ** j) % 3]]))
    for (let b = 0; b < 2 ** senales.length; b++)
      for (let d = 0; d <= 12; d++)
        entradas.push({ codigo, evidencia, senales: Object.fromEntries(senales.map((s, j) => [s, Boolean(b & (1 << j))])), dias_transcurridos: d })
  }
}
const compartidos = leer('pruebas/compartidos.json')
entradas.push(...compartidos.map((c) => c.entrada))

const py = spawnSync(
  process.env.PYTHON ?? `${raiz}/.venv/bin/python`,
  ['-c', 'import sys,json\nfrom mesa.reglas import decidir\nfor l in sys.stdin: print(json.dumps(decidir(json.loads(l)),separators=(",",":")))'],
  { cwd: raiz, input: entradas.map((e) => JSON.stringify(e)).join('\n'), encoding: 'utf8', maxBuffer: 2 ** 30 },
)
if (py.status !== 0) throw new Error(py.stderr)
const salidas = py.stdout.trim().split('\n')
let distintas = salidas.length === entradas.length ? 0 : 1
entradas.forEach((e, i) => {
  const ts = JSON.stringify(decidir(e, M))
  if (ts !== salidas[i] && distintas++ < 5) console.error('Distinta:', JSON.stringify(e), ts, salidas[i])
})
let malos = 0
for (const c of compartidos) {
  const d = decidir(c.entrada, M)
  if (d.recomendacion !== c.recomendacion || d.regla !== c.regla || JSON.stringify(d.faltantes) !== JSON.stringify(c.faltantes)) malos++
}
console.log(JSON.stringify({ combinaciones: entradas.length, distintas, compartidos: compartidos.length, compartidos_fallidos: malos }))
process.exit(distintas || malos ? 1 : 0)
