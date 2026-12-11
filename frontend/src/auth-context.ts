import { createContext, useContext } from 'react'

export interface CurrentUser {
  username: string
  role: string
}

/** undefined: still loading; null: nobody is logged in. */
export type AuthState = CurrentUser | null | undefined

export const AuthContext = createContext<AuthState>(undefined)

export function useAuth(): AuthState {
  return useContext(AuthContext)
}