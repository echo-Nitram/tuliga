'use client'

import Link from 'next/link'
import { FormEvent, useCallback, useEffect, useState } from 'react'
import { api, post } from '@/lib/api'
import type { League } from '@/lib/types'
import { ErrorNote, Shell } from '@/components/Shell'

export default function LeaguesPage() {
  const [leagues, setLeagues] = useState<League[] | null>(null)
  const [name, setName] = useState('')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    api<League[]>('/leagues').then(setLeagues).catch((e) => setError(e.message))
  }, [])
  useEffect(() => { load() }, [load])

  async function create(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      await post('/leagues', { name })
      setName('')
      load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <Shell>
      <h1 className="text-2xl font-bold">Mis ligas</h1>
      <ErrorNote message={error} />
      {leagues && leagues.length === 0 && (
        <p className="card text-slate-600">Todavía no participás en ninguna liga. Creá la tuya acá abajo.</p>
      )}
      <ul className="grid gap-3 sm:grid-cols-2">
        {leagues?.map((l) => (
          <li key={l.id}>
            <Link href={`/ligas/${l.id}`} className="card block hover:border-emerald-400">
              <span className="font-semibold">{l.name}</span>
              <span className="block text-xs text-slate-400">/{l.slug}</span>
            </Link>
          </li>
        ))}
      </ul>
      <form onSubmit={create} className="card flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label className="label" htmlFor="league-name">Nueva liga</label>
          <input id="league-name" className="input" required minLength={2} placeholder="Ej.: Liga Barrial del Norte"
                 value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <button className="btn">Crear liga</button>
      </form>
    </Shell>
  )
}
