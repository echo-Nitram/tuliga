'use client'

import Link from 'next/link'
import { useParams } from 'next/navigation'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, patch, post } from '@/lib/api'
import { REG_LABEL, STATUS_LABEL, money } from '@/lib/formats'
import type { Fixture, LeagueDetail, Stage, Standings, Team, TournamentDetail } from '@/lib/types'
import { ErrorNote, Shell } from '@/components/Shell'
import { FixtureList } from '@/components/FixtureList'
import { StandingsView } from '@/components/Standings'

interface StageData { fixtures: Fixture[]; standings: Standings | null }

export default function TournamentPage() {
  const id = Number(useParams<{ id: string }>().id)
  const [t, setT] = useState<TournamentDetail | null>(null)
  const [league, setLeague] = useState<LeagueDetail | null>(null)
  const [teams, setTeams] = useState<Team[]>([])
  const [me, setMe] = useState<string | null>(null)
  const [data, setData] = useState<Record<number, StageData>>({})
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      const detail = await api<TournamentDetail>(`/tournaments/${id}`)
      const [l, tm, who] = await Promise.all([
        api<LeagueDetail>(`/leagues/${detail.league_id}`),
        api<Team[]>(`/leagues/${detail.league_id}/teams`),
        api<{ id: string }>('/me'),
      ])
      const entries = await Promise.all(detail.stages.map(async (s) => {
        const fixtures = await api<Fixture[]>(`/stages/${s.id}/fixtures`)
        const standings = s.type === 'knockout' || fixtures.length === 0 ? null : await api<Standings>(`/stages/${s.id}/standings`)
        return [s.id, { fixtures, standings }] as const
      }))
      setT(detail); setLeague(l); setTeams(tm); setMe(who.id); setData(Object.fromEntries(entries))
    } catch (e) {
      setError((e as Error).message)
    }
  }, [id])
  useEffect(() => { load() }, [load])

  const names = useMemo(() => Object.fromEntries(teams.map((x) => [x.id, x.name])), [teams])
  const isOrganizer = league?.roles.includes('organizer') ?? false

  async function act(fn: () => Promise<unknown>) {
    setError(null)
    try { await fn(); await load() } catch (e) { setError((e as Error).message) }
  }

  async function pay(registrationId: number) {
    setError(null)
    try {
      const r = await post<{ init_point: string }>(`/registrations/${registrationId}/checkout`)
      window.location.href = r.init_point
    } catch (e) {
      setError((e as Error).message)
    }
  }

  if (!t || !league) return <Shell><ErrorNote message={error} /></Shell>

  const registeredIds = new Set(t.registrations.map((r) => r.team_id))
  const myUnregistered = teams.filter((x) => x.delegate_id === me && !registeredIds.has(x.id))

  return (
    <Shell>
      <Link href={`/ligas/${t.league_id}`} className="text-sm text-emerald-700 hover:underline">← {league.name}</Link>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">{t.name}</h1>
          <p className="text-sm text-slate-500">
            {STATUS_LABEL[t.status] ?? t.status} · Inscripción {t.registration_fee > 0 ? money(t.registration_fee, t.currency) : 'gratis'}
          </p>
        </div>
        {isOrganizer && (
          <select aria-label="Estado del torneo" className="input !w-auto" value={t.status}
                  onChange={(e) => act(() => patch(`/tournaments/${id}/status`, { status: e.target.value }))}>
            {Object.entries(STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        )}
      </div>
      <ErrorNote message={error} />

      <section className="card space-y-3">
        <h2 className="font-semibold">Inscripciones ({t.registrations.length})</h2>
        {t.registrations.length === 0 && <p className="text-sm text-slate-500">Todavía no hay equipos inscriptos.</p>}
        <ul className="divide-y divide-slate-100">
          {t.registrations.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span className="font-medium">{r.team_name}</span>
              <span className="flex items-center gap-2">
                <span className={r.status === 'paid' ? 'text-emerald-700' : 'text-amber-600'}>{REG_LABEL[r.status] ?? r.status}</span>
                {r.status !== 'paid' && r.delegate_id === me && t.registration_fee > 0 && (
                  <button className="btn !py-1" onClick={() => pay(r.id)}>Pagar con MercadoPago</button>
                )}
                {r.status !== 'paid' && isOrganizer && (
                  <button className="btn-ghost" onClick={() => act(() => patch(`/registrations/${r.id}/mark-paid`))}>Marcar pago</button>
                )}
              </span>
            </li>
          ))}
        </ul>
        {t.status === 'open' && myUnregistered.map((team) => (
          <button key={team.id} className="btn" onClick={() => act(() => post(`/tournaments/${id}/registrations/${team.id}`))}>
            Inscribir a {team.name}
          </button>
        ))}
      </section>

      {t.stages.map((s: Stage) => {
        const d = data[s.id]
        const generated = (d?.fixtures.length ?? 0) > 0
        return (
          <section key={s.id} className="card space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{s.position}. {s.name}</h2>
              {isOrganizer && !generated && (
                <button className="btn" onClick={() => act(() => post(`/stages/${s.id}/generate`))}>Generar partidos</button>
              )}
            </div>
            {d?.standings && <StandingsView standings={d.standings} names={names} />}
            {generated && (
              <FixtureList stage={s} fixtures={d.fixtures} names={names} canEdit={isOrganizer}
                           onChange={load} onError={setError} />
            )}
            {!generated && !isOrganizer && <p className="text-sm text-slate-500">Los partidos todavía no se generaron.</p>}
          </section>
        )
      })}
    </Shell>
  )
}
