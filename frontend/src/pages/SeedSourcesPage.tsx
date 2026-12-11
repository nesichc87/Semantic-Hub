import { useEffect, useState, type ReactNode } from 'react'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'

/** The fields of a seed source (SeedInfo in the API) the page shows. */
interface SeedSource {
  id: string
  description: string
  license: string
  in_catalog: boolean
}

type ListResult = { kind: 'error' } | { kind: 'loaded'; seeds: SeedSource[] }

type ListState = { kind: 'loading' } | ListResult

/** A result together with the login status it was loaded for. */
interface Loaded {
  user: AuthState
  result: ListResult
}

function SeedSourcesPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)

  useEffect(() => {
    // Only admins may read the seed list; the API answers 401/403 otherwise.
    if (!isAdmin) {
      return
    }
    let active = true
    const done = (result: ListResult) => {
      if (active) {
        setLoaded({ user, result })
      }
    }
    apiFetch('/api/seed-sources')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return (await response.json()) as SeedSource[]
      })
      .then(
        (seeds) => done({ kind: 'loaded', seeds }),
        () => done({ kind: 'error' }),
      )
    return () => {
      active = false
    }
  }, [isAdmin, user])

  // A result loaded for another login status is outdated: show "loading".
  const state: ListState =
    loaded !== null && loaded.user === user ? loaded.result : { kind: 'loading' }

  let content: ReactNode = null
  if (user !== undefined && !isAdmin) {
    content = <p>Only admins can activate seed sources.</p>
  } else if (isAdmin && state.kind === 'loading') {
    content = <p>Loading…</p>
  } else if (isAdmin && state.kind === 'error') {
    content = <p role="alert">The seed list could not be loaded.</p>
  } else if (isAdmin && state.kind === 'loaded' && state.seeds.length === 0) {
    content = <p>No seed sources are shipped with this installation.</p>
  } else if (isAdmin && state.kind === 'loaded') {
    content = (
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Description</th>
            <th>License</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {state.seeds.map((seed) => (
            <tr key={seed.id}>
              <td>{seed.id}</td>
              <td>{seed.description}</td>
              <td>{seed.license}</td>
              <td>{seed.in_catalog ? 'In catalog' : ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    )
  }

  return (
    <section>
      <h2>Seed sources</h2>
      {content}
    </section>
  )
}

export default SeedSourcesPage