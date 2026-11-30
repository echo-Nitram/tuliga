'use client'

import Link from 'next/link'
import { useParams, useSearchParams } from 'next/navigation'
import { FormEvent, Suspense, useCallback, useEffect, useState } from 'react'
import { api, post } from '@/lib/api'
import { FormatPreset, PRESETS, STATUS_LABEL, buildStages, money } from '@/lib/formats'
import type { LeagueDetail, Team, TournamentSummary } from '@/lib/types'
import { ErrorNote, Shell } from '@/components/Shell'

const ROLE_LABEL: Record<string, string> = {
  organizer: 'Organizador', delegate: 'Delegado', referee: 'Árbitro', player: 'Jugador',
}

function LeagueView() {
  const id = Number(useParams<{ id: string }>().id)
  const mpOk = useSearchParams().get('mp') === 'ok'
  const [league, setLeague] = useState<LeagueDetail | null>(null)
  const [teams, setTeams] = useState<Team[]>([])
  const [tournaments, setTournaments] = useState<TournamentSummary[]>([])
  const [error, setError] = useState<string | null>(null)

  const [teamName, setTeamName] = useState('')
  const [delegateEmail, setDelegateEmail] = useState('')

  const [tName, setTName] = useState('')
  const [fee, setFee] = useState(0)
  const [preset, setPreset] = useState<FormatPreset>('league')
  const [legs, setLegs] = useState(1)
  const [groups, setGroups] = useState(2)
  const [advance, setAdvance] = useState(2)

  const load = useCallback(async () => {
    try {
      const [l, t, tr] = await Promise.all([
        api<LeagueDetail>(`/leagues/${id}`),
        api<Team[]>(`/leagues/${id}/teams`),
        api<TournamentSummary[]>(`/leagues/${id}/tournaments`),
      ])
      setLeague(l); setTeams(t); setTournaments(tr)
    } catch (e) {
      setError((e as Error).message)
    }
  }, [id])
  useEffect(() => { load() }, [load])

  const isOrganizer = league?.roles.includes('organizer') ?? false

  async function act(fn: () => Promise<unknown>) {
    setError(null)
    try { await fn(); await load() } catch (e) { setError((e as Error).message) }
  }

  async function connectMp() {
    try {
      const { url } = await api<{ url: string }>(`/leagues/${id}/mercadopago/connect`)
      window.location.href = url
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const addTeam = (e: FormEvent) => {
    e.preventDefault()
    act(async () => {
      await post(`/leagues/${id}/teams`, { name: teamName, delegate_email: delegateEmail || undefined })
      setTeamName(''); setDelegateEmail('')
    })
  }

  const addTournament = (e: FormEvent) => {
    e.preventDefault()
    act(async () => {
      await post(`/leagues/${id}/tournaments`, {
        name: tName, registration_fee: fee, stages: buildStages(preset, { legs, groups, advance }),
      })
      setTName('')
    })
  }

  if (!league) return <Shell><ErrorNote message={error} /></Shell>

  return (
    <Shell>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold">{league.name}</h1>
        {league.roles.map((r) => (
          <span key={r} className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
            {ROLE_LABEL[r] ?? r}
          </span>
        ))}
      </div>
      <ErrorNote message={error} />
      {mpOk && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">MercadoPago conectado correctamente.</p>}

      {isOrganizer && (
        <section className="card flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold">Cobros con MercadoPago</h2>
            <p className="text-sm text-slate-600">
              {league.mp_connected
                ? 'Tu cuenta está conectada: las inscripciones se cobran directo a tu cuenta.'
                : 'Conectá tu cuenta de MercadoPago para cobrar inscripciones online.'}
              {' '}Comisión de TuLiga: {league.fee_percent}% por pago.
            </p>
          </div>
          <button className="btn-ghost" onClick={connectMp}>{league.mp_connected ? 'Reconectar' : 'Conectar MercadoPago'}</button>
        </section>
      )}

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Torneos</h2>
        {tournaments.length === 0 && <p className="text-sm text-slate-500">Todavía no hay torneos.</p>}
        <ul className="grid gap-3 sm:grid-cols-2">
          {tournaments.map((t) => (
            <li key={t.id}>
              <Link href={`/torneos/${t.id}`} className="card block hover:border-emerald-400">
                <span className="font-semibold">{t.name}</span>
                <span className="block text-xs text-slate-500">
                  {STATUS_LABEL[t.status] ?? t.status} · Inscripción {t.registration_fee > 0 ? money(t.registration_fee, t.currency) : 'gratis'}
                </span>
              </Link>
            </li>
          ))}
        </ul>
        {isOrganizer && (
          <form onSubmit={addTournament} className="card grid gap-3 sm:grid-cols-2">
            <h3 className="font-semibold sm:col-span-2">Nuevo torneo</h3>
            <div>
              <label className="label" htmlFor="t-name">Nombre</label>
              <input id="t-name" className="input" required minLength={2} value={tName} onChange={(e) => setTName(e.target.value)} placeholder="Apertura 2027" />
            </div>
            <div>
              <label className="label" htmlFor="t-fee">Inscripción por equipo (UYU)</label>
              <input id="t-fee" type="number" min={0} className="input" value={fee} onChange={(e) => setFee(Number(e.target.value))} />
            </div>
            <div className="sm:col-span-2">
              <label className="label" htmlFor="t-format">Formato</label>
              <select id="t-format" className="input" value={preset} onChange={(e) => setPreset(e.target.value as FormatPreset)}>
                {PRESETS.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
              </select>
              <p className="mt-1 text-xs text-slate-500">{PRESETS.find((p) => p.value === preset)?.help}</p>
            </div>
            {preset !== 'knockout' && (
              <div>
                <label className="label" htmlFor="t-legs">Partidos entre equipos</label>
                <select id="t-legs" className="input" value={legs} onChange={(e) => setLegs(Number(e.target.value))}>
                  <option value={1}>Solo ida</option>
                  <option value={2}>Ida y vuelta</option>
                </select>
              </div>
            )}
            {preset === 'groups_playoffs' && (
              <div>
                <label className="label" htmlFor="t-groups">Cantidad de grupos</label>
                <input id="t-groups" type="number" min={2} max={8} className="input" value={groups} onChange={(e) => setGroups(Number(e.target.value))} />
              </div>
            )}
            {(preset === 'groups_playoffs' || preset === 'league_playoffs') && (
              <div>
                <label className="label" htmlFor="t-adv">{preset === 'groups_playoffs' ? 'Clasifican por grupo' : 'Clasifican a playoffs'}</label>
                <input id="t-adv" type="number" min={1} max={16} className="input" value={advance} onChange={(e) => setAdvance(Number(e.target.value))} />
              </div>
            )}
            <div className="sm:col-span-2"><button className="btn">Crear torneo</button></div>
          </form>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Equipos ({teams.length})</h2>
        <ul className="flex flex-wrap gap-2">
          {teams.map((t) => <li key={t.id} className="rounded-full border border-slate-200 bg-white px-3 py-1 text-sm">{t.name}</li>)}
        </ul>
        {isOrganizer && (
          <form onSubmit={addTeam} className="card grid gap-3 sm:grid-cols-3 sm:items-end">
            <div>
              <label className="label" htmlFor="team-name">Equipo</label>
              <input id="team-name" className="input" required minLength={2} value={teamName} onChange={(e) => setTeamName(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="team-del">Email del delegado (opcional)</label>
              <input id="team-del" type="email" className="input" value={delegateEmail} onChange={(e) => setDelegateEmail(e.target.value)} placeholder="Debe tener cuenta en TuLiga" />
            </div>
            <button className="btn">Agregar equipo</button>
          </form>
        )}
      </section>
    </Shell>
  )
}

export default function LeaguePage() {
  return <Suspense fallback={null}><LeagueView /></Suspense>
}
