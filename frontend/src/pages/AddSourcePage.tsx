import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'

/** Whether a user who is not an admin may propose sources (GET /api/settings). */
type Access = { kind: 'error' } | { kind: 'loaded'; enabled: boolean }

/** An access result together with the login status it was loaded for. */
interface Loaded {
  user: AuthState
  access: Access
}

function AddSourcePage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)

  useEffect(() => {
    // Admins may always propose sources; other users only while proposals are enabled.
    if (!user || isAdmin) {
      return
    }
    let active = true
    const done = (access: Access) => {
      if (active) {
        setLoaded({ user, access })
      }
    }
    apiFetch('/api/settings')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return (await response.json()) as { user_proposals_enabled: boolean }
      })
      .then(
        (settings) => done({ kind: 'loaded', enabled: settings.user_proposals_enabled }),
        () => done({ kind: 'error' }),
      )
    return () => {
      active = false
    }
  }, [isAdmin, user])

  // Settings loaded for another login status are outdated.
  const access: Access | null = loaded !== null && loaded.user === user ? loaded.access : null

  let content: ReactNode = null
  if (user === null) {
    content = (
      <p>
        <Link to="/login">Log in</Link> to propose a source.
      </p>
    )
  } else if (isAdmin || (access?.kind === 'loaded' && access.enabled)) {
    content = (
      <form>
        <label>
          Location
          <input type="url" name="location" />
        </label>
      </form>
    )
  } else if (access?.kind === 'loaded') {
    content = <p>Proposing sources is currently disabled.</p>
  } else if (access?.kind === 'error') {
    content = <p role="alert">The settings could not be loaded.</p>
  } else if (user !== undefined) {
    content = <p>Loading…</p>
  }

  return (
    <section>
      <h2>Add source</h2>
      {content}
    </section>
  )
}

export default AddSourcePage