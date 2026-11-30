import Link from 'next/link'

const features = [
  ['Cualquier formato', 'Liga, ida y vuelta, grupos, playoffs o copa. Cada liga arma el suyo.'],
  ['Inscripciones con MercadoPago', 'Cada liga cobra en su propia cuenta. Sin planillas ni transferencias sueltas.'],
  ['Fixture y tabla automáticos', 'Generá los partidos, cargá resultados y la tabla se actualiza sola.'],
  ['Roles claros', 'Organizadores, delegados, árbitros y jugadores ven y hacen lo que les corresponde.'],
]

export default function Home() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16">
      <p className="text-sm font-semibold uppercase tracking-widest text-emerald-700">⚽ TuLiga</p>
      <h1 className="mt-3 text-4xl font-extrabold leading-tight sm:text-5xl">
        La plataforma para ligas de fútbol amateur de Uruguay
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-slate-600">
        Organizá equipos, fixture, resultados y cobros de inscripción en un solo lugar.
      </p>
      <div className="mt-8 flex gap-3">
        <Link href="/login" className="btn">Crear mi liga</Link>
        <Link href="/ligas" className="btn-ghost">Ya tengo cuenta</Link>
      </div>
      <ul className="mt-14 grid gap-4 sm:grid-cols-2">
        {features.map(([title, text]) => (
          <li key={title} className="card">
            <h2 className="font-semibold">{title}</h2>
            <p className="mt-1 text-sm text-slate-600">{text}</p>
          </li>
        ))}
      </ul>
    </div>
  )
}
