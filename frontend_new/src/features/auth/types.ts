import type { SessionUser } from '../../shared/api/mode'
export interface LoginPayload {
  login: string
  password: string
}

export interface LoginResponse {
  token: string
  user?: SessionUser
}