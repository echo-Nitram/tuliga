import { ApiError, api, post } from '@/lib/api'

jest.mock('@/lib/supabase', () => ({
  supabase: () => ({ auth: { getSession: async () => ({ data: { session: { access_token: 'jwt-123' } } }) } }),
}))

const fetchMock = jest.fn()
beforeEach(() => {
  fetchMock.mockReset()
  global.fetch = fetchMock as unknown as typeof fetch
  process.env.NEXT_PUBLIC_API_URL = 'http://api.test'
})

describe('api', () => {
  it('envía el token y devuelve el JSON', async () => {
    fetchMock.mockResolvedValue({ ok: true, json: async () => [{ id: 1 }] })
    await expect(api('/leagues')).resolves.toEqual([{ id: 1 }])
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('http://api.test/leagues')
    expect(init.headers.Authorization).toBe('Bearer jwt-123')
  })

  it('serializa el cuerpo en POST', async () => {
    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ id: 2 }) })
    await post('/leagues', { name: 'Liga' })
    expect(fetchMock.mock.calls[0][1].body).toBe('{"name":"Liga"}')
  })

  it('convierte errores de la API en ApiError con el detalle', async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 403, statusText: 'Forbidden', json: async () => ({ detail: 'Sin permisos en esta liga' }) })
    await expect(api('/leagues/1')).rejects.toMatchObject({ status: 403, message: 'Sin permisos en esta liga' })
    await expect(api('/leagues/1')).rejects.toBeInstanceOf(ApiError)
  })

  it('usa el statusText si el cuerpo no es JSON', async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 500, statusText: 'Internal Server Error', json: async () => { throw new Error('x') } })
    await expect(api('/x')).rejects.toMatchObject({ message: 'Internal Server Error' })
  })
})
