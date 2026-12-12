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

/** Feedback after an activation; alerts are read out by screen readers. */
interface Message {
  alert: boolean
  text: string
}

function SeedRow({
  seed,
  onActivate,
}: {
  seed: SeedSource
  onActivate: (id: string) => Promise<void>
}) {
  const [accepted, setAccepted] = useState(false)
  const [busy, setBusy] = useState(false)

  async function activate() {
    setBusy(true)
    await onActivate(seed.id)
    setBusy(false)
  }

  return (
    <tr>
      <td className="code">{seed.id}</td>
      <td>{seed.description}</td>
      <td>{seed.license}</td>
      <td>
        {seed.in_catalog ? (
          'In catalog'
        ) : (
          <>
            <label>
              <input
                type="checkbox"
                checked={accepted}
                onChange={(event) => setAccepted(event.target.checked)}
              />
              I accept the license
            </label>
            <button type="button" disabled={!accepted || busy} onClick={activate}>
              Activate
            </button>
          </>
        )}
      </td>
    </tr>
  )
}

function SeedSourcesPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)
    const [message, setMessage] = useState<Message | null>(null)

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

    function markInCatalog(id: string) {
    setLoaded((current) =>
      current !== null && current.result.kind === 'loaded'
        ? {
            ...current,
            result: {
              kind: 'loaded',
              seeds: current.result.seeds.map((seed) =>
                seed.id === id ? { ...seed, in_catalog: true } : seed,
              ),
            },
          }
        : current,
    )
  }

  async function activate(id: string) {
    setMessage(null)
    try {
      const response = await apiFetch(`/api/seed-sources/${encodeURIComponent(id)}/activate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ license_confirmed: true }),
      })
      if (response.ok) {
        markInCatalog(id)
        setMessage({ alert: false, text: `${id} was activated and is being loaded.` })
      } else if (response.status === 409) {
        markInCatalog(id)
        setMessage({ alert: true, text: `${id} is already in the catalog.` })
      } else {
        setMessage({ alert: true, text: `Activating ${id} failed (status ${response.status}).` })
      }
    } catch {
      setMessage({ alert: true, text: `Activating ${id} failed: the server could not be reached.` })
    }
  }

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
            <SeedRow key={seed.id} seed={seed} onActivate={activate} />
          ))}
        </tbody>
      </table>
    )
  }

  return (
    <section>
      <h2>Seed sources</h2>
      {message && <p role={message.alert ? 'alert' : 'status'}>{message.text}</p>}
      {content}
    </section>
  )
}

export default SeedSourcesPage