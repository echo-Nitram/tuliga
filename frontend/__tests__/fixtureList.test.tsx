import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { FixtureList } from '@/components/FixtureList'
import type { Fixture, Stage } from '@/lib/types'

const putMock = jest.fn()
jest.mock('@/lib/api', () => ({ put: (...a: unknown[]) => putMock(...a) }))

const base: Fixture = {
  id: 1, stage_id: 1, round: 1, home_team_id: 1, away_team_id: 2, scheduled_at: null,
  home_goals: null, away_goals: null, home_pens: null, away_pens: null, status: 'scheduled', group_name: null, slot: 0,
}
const names = { 1: 'Los Pumas', 2: 'Defensor Z' }
const league: Stage = { id: 1, position: 1, name: 'Liga', type: 'league', config: {} }
const cup: Stage = { id: 2, position: 1, name: 'Copa', type: 'knockout', config: {} }

beforeEach(() => putMock.mockReset().mockResolvedValue({}))

it('el organizador carga un resultado', async () => {
  const onChange = jest.fn()
  render(<FixtureList stage={league} fixtures={[base]} names={names} canEdit onChange={onChange} onError={jest.fn()} />)
  fireEvent.change(screen.getByLabelText('Goles local'), { target: { value: '3' } })
  fireEvent.change(screen.getByLabelText('Goles visitante'), { target: { value: '1' } })
  fireEvent.click(screen.getByText('Guardar'))
  await waitFor(() => expect(onChange).toHaveBeenCalled())
  expect(putMock).toHaveBeenCalledWith('/fixtures/1/result', { home_goals: 3, away_goals: 1, home_pens: null, away_pens: null })
})

it('en eliminación, un empate pide penales', () => {
  render(<FixtureList stage={cup} fixtures={[base]} names={names} canEdit onChange={jest.fn()} onError={jest.fn()} />)
  expect(screen.queryByLabelText('Penales local')).toBeNull()
  fireEvent.change(screen.getByLabelText('Goles local'), { target: { value: '1' } })
  fireEvent.change(screen.getByLabelText('Goles visitante'), { target: { value: '1' } })
  expect(screen.getByLabelText('Penales local')).toBeInTheDocument()
})

it('sin permisos solo se ve el resultado y el rival por definir', () => {
  const finished = { ...base, status: 'finished', home_goals: 2, away_goals: 0 }
  const tbd = { ...base, id: 2, round: 2, away_team_id: null }
  render(<FixtureList stage={cup} fixtures={[finished, tbd]} names={names} canEdit={false} onChange={jest.fn()} onError={jest.fn()} />)
  expect(screen.getByText('2 - 0')).toBeInTheDocument()
  expect(screen.getByText('Por definir')).toBeInTheDocument()
  expect(screen.queryByText('Guardar')).toBeNull()
})
