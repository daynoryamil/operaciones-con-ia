/**
 * Reglas de la mesa en el navegador. Es la misma función que mesa/reglas.py;
 * demos/contracargos/pruebas/paridad.mjs las compara en todas las combinaciones.
 * La fuente está en demos/contracargos/navegador/motor.ts: exportar.py la copia.
 */
export type Estado = 'si' | 'no' | 'contra'
export type Recomendacion = 'responder' | 'aceptar' | 'pedir' | 'derivar'

export interface Bilingue {
  es: string
  en: string
}

export interface Matriz {
  version: string
  nota: Bilingue
  supuestos: { plazo_interno_dias: number; dias_para_pedir: number }
  sistemas: Record<string, Bilingue & { ruta: string }>
  evidencias: Record<string, Bilingue & { sistema: string; contra: Bilingue | null }>
  codigos: Record<string, Bilingue & { obligatorios: string[]; evidencias: string[]; rutas: string[][] }>
  senales: Record<string, Bilingue>
  recomendaciones: Record<Recomendacion, Bilingue>
  reglas: (Bilingue & { id: string; resultado: Recomendacion })[]
}

export interface Entrada {
  codigo: string
  evidencia: Record<string, Estado>
  senales: Record<string, boolean>
  dias_transcurridos: number
}

export interface Decision {
  recomendacion: Recomendacion
  regla: string
  presentes: string[]
  faltantes: string[]
  adversas: string[]
  dias_restantes: number
}

export function decidir(entrada: Entrada, matriz: Matriz): Decision {
  const sup = matriz.supuestos
  const restantes = sup.plazo_interno_dias - entrada.dias_transcurridos
  const codigo = matriz.codigos[entrada.codigo]
  const s = entrada.senales
  const claves = codigo ? codigo.evidencias : []
  const estado = (k: string): Estado => entrada.evidencia[k] ?? 'no'
  const presentes = claves.filter((k) => estado(k) === 'si')
  const adversas = claves.filter((k) => estado(k) === 'contra')
  // Lo que falta se mide contra la combinación más cercana; en empate, la primera.
  let faltantes: string[] = []
  if (codigo) {
    const pendientes = codigo.rutas.map((ruta) => ruta.filter((k) => estado(k) !== 'si'))
    faltantes = pendientes.reduce((a, b) => (b.length < a.length ? b : a))
  }

  let regla: string
  if (!codigo) regla = 'R1'
  else if (restantes < 0) regla = 'R2'
  else if (s.instruccion_en_documento) regla = 'R3'
  else if (s.sistema_sin_respuesta) regla = 'R4'
  else if (s.contradiccion) regla = 'R5'
  else if (s.borrador_invalido) regla = 'R6'
  else if (adversas.length) regla = 'R7'
  else if (!faltantes.length) regla = 'R8'
  else if (!presentes.length) regla = 'R9'
  else if (restantes < sup.dias_para_pedir) regla = 'R10'
  else regla = 'R11'
  const def = matriz.reglas.find((r) => r.id === regla)
  if (!def) throw new Error(`Regla desconocida: ${regla}`)
  return { recomendacion: def.resultado, regla, presentes, faltantes, adversas, dias_restantes: restantes }
}
