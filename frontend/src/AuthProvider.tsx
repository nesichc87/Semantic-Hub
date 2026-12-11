import { useEffect, useState, type ReactNode } from 'react'
import { apiFetch } from './api'
import { AuthContext, type AuthState, type CurrentUser } from './auth-context'

/** Asks the backend once who is logged in and shares the answer. */
function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthState>(undefined)

  useEffect(() => {
    let active = true
    apiFetch('/api/auth/me')
      .then(async (response) => (response.ok ? ((await response.json()) as CurrentUser) : null))
      .catch(() => null)
      .then((result) => {
        if (active) {
            // A login or logout may have answered first; that answer is newer.
          setUser((current) => (current === undefined ? result : current))
        }
      })
    return () => {
      active = false
    }
  }, [])

    return <AuthContext value={{ user, setUser }}>{children}</AuthContext>
}

export default AuthProvider