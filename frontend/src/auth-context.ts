import { createContext, useContext } from 'react'

export interface CurrentUser {
  username: string
  role: string
}

/** undefined: still loading; null: nobody is logged in. */
export type AuthState = CurrentUser | null | undefined

export interface AuthValue {
  user: AuthState
  setUser: (user: CurrentUser | null) => void
}

export const AuthContext = createContext<AuthValue>({
  user: undefined,
  setUser: () => {},
})

export function useAuth(): AuthValue {
  return useContext(AuthContext)
}