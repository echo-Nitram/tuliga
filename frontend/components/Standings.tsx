import type { StandingRow, Standings } from '@/lib/types'

function Table({ rows, names }: { rows: StandingRow[]; names: Record<number, string> }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-sm">
        <thead className="text-left text-xs uppercase text-slate-500">
          <tr>
            <th className="px-2 py-1">#</th><th className="px-2 py-1">Equipo</th>
            {['PJ', 'G', 'E', 'P', 'GF', 'GC', 'DG', 'Pts'].map((h) => <th key={h} className="px-2 py-1 text-right">{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.team_id} className="border-t border-slate-100">
              <td className="px-2 py-1.5">{r.position}</td>
              <td className="px-2 py-1.5 font-medium">{names[r.team_id] ?? `Equipo ${r.team_id}`}</td>
              {[r.played, r.wins, r.draws, r.losses, r.goals_for, r.goals_against, r.goal_difference].map((v, i) => (
                <td key={i} className="px-2 py-1.5 text-right">{v}</td>
              ))}
              <td className="px-2 py-1.5 text-right font-bold">{r.points}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function StandingsView({ standings, names }: { standings: Standings; names: Record<number, string> }) {
  const groups = Object.entries(standings)
  if (groups.length === 0) return <p className="text-sm text-slate-500">La tabla aparece cuando se generen los partidos.</p>
  return (
    <div className="space-y-4">
      {groups.map(([group, rows]) => (
        <div key={group}>
          {group !== '-' && <h4 className="mb-1 text-sm font-semibold text-slate-600">Grupo {group}</h4>}
          <Table rows={rows} names={names} />
        </div>
      ))}
    </div>
  )
}
