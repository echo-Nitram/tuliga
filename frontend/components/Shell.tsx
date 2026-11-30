'use client'

import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ReactNode, useEffect, useState } from 'react'
import { supabase } from '@/lib/supabase'

export function useSession(required = true) {
  const router = useRouter()
  const [email, setEmail] = useState<string | null>(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const { data: sub } = supabase().auth.onAuthStateChange((_e, session) => {
      setEmail(session?.user.email ?? null)
      setReady(true)
      if (required && !session) router.replace('/login')
    })
    return () => sub.subscription.unsubscribe()
  }, [required, router])

  return { email, ready }
}

export function Shell({ children }: { children: ReactNode }) {
  const { email, ready } = useSession()
  const router = useRouter()
  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
          <Link href="/ligas" className="text-lg font-extrabold text-emerald-700">⚽ TuLiga</Link>
          <nav className="flex items-center gap-3 text-sm">
            <Link href="/ligas" className="text-slate-600 hover:text-slate-900">Mis ligas</Link>
            {email && <span className="hidden text-slate-400 sm:inline">{email}</span>}
            <button
              className="btn-ghost"
              onClick={async () => { await supabase().auth.signOut(); router.replace('/login') }}
            >
              Salir
            </button>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-6">
        {ready ? children : <p className="text-slate-500">Cargando…</p>}
      </main>
    </div>
  )
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null
  return <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{message}</p>
}
