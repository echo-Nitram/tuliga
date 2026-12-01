import type { Stage } from './types'

export type FormatPreset = 'league' | 'league_playoffs' | 'groups_playoffs' | 'knockout'

export interface FormatParams { legs: number; groups: number; advance: number }

type StageInput = Pick<Stage, 'name' | 'type' | 'config'>

export const PRESETS: { value: FormatPreset; label: string; help: string }[] = [
  { value: 'league', label: 'Liga (todos contra todos)', help: 'Una tabla única; ida o ida y vuelta.' },
  { value: 'league_playoffs', label: 'Liga + playoffs', help: 'Fase regular y luego eliminación directa.' },
  { value: 'groups_playoffs', label: 'Grupos + playoffs', help: 'Grupos con clasificados a eliminación directa.' },
  { value: 'knockout', label: 'Eliminación directa', help: 'Copa: el que pierde queda afuera.' },
]

/** Convierte un formato elegido en las etapas que espera la API. */
export function buildStages(preset: FormatPreset, p: FormatParams): StageInput[] {
  const legs = p.legs === 2 ? 2 : 1
  switch (preset) {
    case 'league':
      return [{ name: 'Fase regular', type: 'league', config: { legs } }]
    case 'league_playoffs':
      return [
        { name: 'Fase regular', type: 'league', config: { legs, advance: Math.max(2, p.advance) } },
        { name: 'Playoffs', type: 'knockout', config: {} },
      ]
    case 'groups_playoffs':
      return [
        { name: 'Fase de grupos', type: 'groups', config: { groups: Math.max(2, p.groups), legs, advance: Math.max(1, p.advance) } },
        { name: 'Playoffs', type: 'knockout', config: {} },
      ]
    case 'knockout':
      return [{ name: 'Eliminación directa', type: 'knockout', config: {} }]
  }
}

export const STATUS_LABEL: Record<string, string> = {
  draft: 'Borrador', open: 'Inscripciones abiertas', running: 'En juego', finished: 'Finalizado',
}
export const REG_LABEL: Record<string, string> = { pending: 'Pendiente de pago', paid: 'Pago', rejected: 'Rechazada' }

export function money(amount: number, currency: string): string {
  return new Intl.NumberFormat('es-UY', { style: 'currency', currency, maximumFractionDigits: 0 }).format(amount)
}
