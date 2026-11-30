import './globals.css'
import type { Metadata } from 'next'
import { ReactNode } from 'react'

export const metadata: Metadata = {
  title: 'TuLiga — Gestión de ligas de fútbol amateur',
  description: 'Organizá tu liga: equipos, fixture, resultados, tabla e inscripciones con MercadoPago.',
}

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  )
}
