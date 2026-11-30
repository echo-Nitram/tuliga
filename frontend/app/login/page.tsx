'use client'

import { FormEvent, useState } from 'react'
import { useRouter } from 'next/navigation'
import { supabase } from '@/lib/supabase'
import { ErrorNote } from '@/components/Shell'

export default function LoginPage() {
  const router = useRouter()
  const [mode, setMode] = useState<'in' | 'up'>('in')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setInfo(null)
    const auth = supabase().auth
    const { data, error: err } =
      mode === 'in'
        ? await auth.signInWithPassword({ email, password })
        : await auth.signUp({ email, password, options: { emailRedirectTo: `${location.origin}/ligas` } })
    setBusy(false)
    if (err) return setError(err.message)
    if (data.session) router.replace('/ligas')
    else setInfo('Te enviamos un email para confirmar tu cuenta. Después ingresá con tu contraseña.')
  }

  return (
    <div className="mx-auto mt-16 max-w-sm px-4">
      <h1 className="text-center text-2xl font-extrabold text-emerald-700">⚽ TuLiga</h1>
      <form onSubmit={submit} className="card mt-6 space-y-4">
        <div className="flex gap-2 text-sm">
          {(['in', 'up'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={`flex-1 rounded-lg py-1.5 font-medium ${mode === m ? 'bg-emerald-600 text-white' : 'bg-slate-100'}`}
            >
              {m === 'in' ? 'Ingresar' : 'Crear cuenta'}
            </button>
          ))}
        </div>
        <div>
          <label className="label" htmlFor="email">Email</label>
          <input id="email" type="email" required className="input" value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="password">Contraseña</label>
          <input id="password" type="password" required minLength={8} className="input" value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <ErrorNote message={error} />
        {info && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{info}</p>}
        <button className="btn w-full" disabled={busy}>{busy ? 'Un momento…' : mode === 'in' ? 'Ingresar' : 'Crear cuenta'}</button>
      </form>
    </div>
  )
}
