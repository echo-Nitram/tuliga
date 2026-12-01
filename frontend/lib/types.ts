export interface League { id: number; name: string; slug: string }
export interface LeagueDetail extends League { roles: string[]; mp_connected: boolean; fee_percent: number }
export interface Team { id: number; league_id: number; name: string; delegate_id: string | null }
export interface TournamentSummary {
  id: number; league_id: number; name: string; status: string; registration_fee: number; currency: string
}
export interface Stage { id: number; position: number; name: string; type: 'league' | 'groups' | 'knockout'; config: Record<string, number | boolean> }
export interface RegistrationView { id: number; team_id: number; team_name: string; delegate_id: string | null; status: string }
export interface TournamentDetail extends TournamentSummary { rules: Record<string, unknown>; stages: Stage[]; registrations: RegistrationView[] }
export interface Fixture {
  id: number; stage_id: number; round: number; home_team_id: number | null; away_team_id: number | null
  scheduled_at: string | null; home_goals: number | null; away_goals: number | null
  home_pens: number | null; away_pens: number | null; status: string; group_name: string | null; slot: number | null
}
export interface StandingRow {
  position: number; team_id: number; played: number; wins: number; draws: number; losses: number
  goals_for: number; goals_against: number; goal_difference: number; points: number
}
export type Standings = Record<string, StandingRow[]>
