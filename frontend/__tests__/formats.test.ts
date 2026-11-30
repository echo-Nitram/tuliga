import { buildStages, money } from '@/lib/formats'

describe('buildStages', () => {
  it('arma una liga simple de ida y vuelta', () => {
    expect(buildStages('league', { legs: 2, groups: 2, advance: 2 })).toEqual([
      { name: 'Fase regular', type: 'league', config: { legs: 2 } },
    ])
  })

  it('arma grupos + playoffs con mínimos válidos', () => {
    const stages = buildStages('groups_playoffs', { legs: 1, groups: 1, advance: 0 })
    expect(stages.map((s) => s.type)).toEqual(['groups', 'knockout'])
    expect(stages[0].config).toEqual({ groups: 2, legs: 1, advance: 1 })
  })

  it('liga + playoffs fija cuántos clasifican', () => {
    const stages = buildStages('league_playoffs', { legs: 1, groups: 2, advance: 4 })
    expect(stages[0].config).toEqual({ legs: 1, advance: 4 })
    expect(stages[1].type).toBe('knockout')
  })

  it('eliminación directa no lleva configuración', () => {
    expect(buildStages('knockout', { legs: 2, groups: 2, advance: 2 })).toEqual([
      { name: 'Eliminación directa', type: 'knockout', config: {} },
    ])
  })

  it('formatea montos en pesos uruguayos', () => {
    expect(money(2000, 'UYU')).toMatch(/2\.?000/)
  })
})
