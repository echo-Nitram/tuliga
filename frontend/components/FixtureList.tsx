'use client'

import { useState } from 'react'
import { put } from '@/lib/api'
import type { Fixture, Stage } from '@/lib/types'

interface Props {
  stage: Stage
  fixtures: Fixture[]
  names: Record<number, string>
  canEdit: boolean
  onChange: () => void
  onError: (msg: string) => void
}

function ResultForm({ fx, knockout, onChange, onError }: {
  fx: Fixture; knockout: boolean; onChange: () => void; onError: (m: string) => void
}) {
  const [h, setH] = useState(fx.home_goals?.toString() ?? '')
  const [a, setA] = useState(fx.away_goals?.toString() ?? '')
  const [hp, setHp] = useState(fx.home_pens?.toString() ?? '')
  const [ap, setAp] = useState(fx.away_pens?.toString() ?? '')
  const draw = h !== '' && h === a

  async function save() {
    try {
      await put(`/fixtures/${fx.id}/result`, {
        home_goals: Number(h), away_goals: Number(a),
        home_pens: knockout && draw && hp !== '' ? Number(hp) : null,
        away_pens: knockout && draw && ap !== '' ? Number(ap) : null,
      })
      onChange()
    } catch (e) {
      onError((e as Error).message)
    }
  }

  const num = 'w-12 rounded border border-slate-300 px-1 py-0.5 text-center text-sm'
  return (
    <span className="flex items-center gap-1">
      <input aria-label="Goles local" className={num} type="number" min={0} value={h} onChange={(e) => setH(e.target.value)} />
      <span>-</span>
      <input aria-label="Goles visitante" className={num} type="number" min={0} value={a} onChange={(e) => setA(e.target.value)} />
      {knockout && draw && (
        <>
          <span className="text-xs text-slate-500">pen.</span>
          <input aria-label="Penales local" className={num} type="number" min={0} value={hp} onChange={(e) => setHp(e.target.value)} />
          <span>-</span>
          <input aria-label="Penales visitante" className={num} type="number" min={0} value={ap} onChange={(e) => setAp(e.target.value)} />
        </>
      )}
      <button className="btn-ghost !px-2 !py-0.5" disabled={h === '' || a === ''} onClick={save}>Guardar</button>
    </span>
  )
}

export function FixtureList({ stage, fixtures, names, canEdit, onChange, onError }: Props) {
  const rounds = [...new Set(fixtures.map((f) => f.round))].sort((x, y) => x - y)
  const knockout = stage.type === 'knockout'
  const name = (id: number | null) => (id ? names[id] ?? `Equipo ${id}` : 'Por definir')

  return (
    <div className="space-y-4">
      {rounds.map((r) => (
        <div key={r}>
          <h4 className="mb-1 text-sm font-semibold text-slate-600">
            {knockout ? `Ronda ${r}` : `Fecha ${r}`}
          </h4>
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
            {fixtures.filter((f) => f.round === r).map((f) => {
              const bye = f.status === 'bye'
              const ready = f.home_team_id !== null && f.away_team_id !== null && !bye
              return (
                <li key={f.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                  <span>
                    {f.group_name && <span className="mr-2 rounded bg-slate-100 px-1.5 text-xs">Grupo {f.group_name}</span>}
                    <strong>{name(f.home_team_id)}</strong> vs <strong>{name(f.away_team_id)}</strong>
                    {bye && <em className="ml-2 text-xs text-slate-400">pasa directo</em>}
                  </span>
                  {canEdit && ready ? (
                    <ResultForm fx={f} knockout={knockout} onChange={onChange} onError={onError} />
                  ) : f.status === 'finished' ? (
                    <span className="font-semibold">
                      {f.home_goals} - {f.away_goals}
                      {f.home_pens !== null && f.away_pens !== null && ` (pen. ${f.home_pens}-${f.away_pens})`}
                    </span>
                  ) : null}
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </div>
  )
}
