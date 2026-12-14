import { useEffect, useId, useState } from 'react'
import { useParams } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { failureText, unreachableText } from '../failures'

/** A catalog source as GET /api/sources/{id} returns it (SourceWithLoads in the API). */
interface SourceDetails {
  id: string
  type: string
  config: Record<string, unknown>
  prefixes: string[]
  status: string
  status_reason: string | null
  license: string | null
  created_at: string
  updated_at: string
  proposed_by: string | null
  /** Latest load attempts, newest first; null for anyone but admins. */
  loads?: LoadInfo[] | null
}

/** One load attempt of a source (LoadInfo in the API). */
interface LoadInfo {
  started_at: string
  finished_at: string | null
  outcome: string | null
  message: string | null
  from_cache: boolean
}

type DetailResult =
  | { kind: 'error' }
  | { kind: 'missing' }
  | { kind: 'loaded'; source: SourceDetails }

type DetailState = { kind: 'loading' } | DetailResult

/** A result together with the login status and the source ID it was loaded for. */
interface Loaded {
  user: AuthState
  id: string
  result: DetailResult
}

function SourceFields({ source }: { source: SourceDetails }) {
  return (
    <>
      <dl>
        <dt>Type</dt>
        <dd className="code">{source.type}</dd>
        <dt>Prefixes</dt>
        <dd className="code">{source.prefixes.join(', ')}</dd>
        <dt>Status</dt>
        <dd>{source.status}</dd>
        {source.status_reason && (
          <>
            <dt>Status reason</dt>
            <dd>{source.status_reason}</dd>
          </>
        )}
        <dt>License</dt>
        <dd>{source.license ?? '–'}</dd>
        {source.proposed_by && (
          <>
            <dt>Proposed by</dt>
            <dd>{source.proposed_by}</dd>
          </>
        )}
        <dt>Created</dt>
        <dd>{source.created_at}</dd>
        <dt>Updated</dt>
        <dd>{source.updated_at}</dd>
      </dl>
      <details>
        <summary>Configuration</summary>
        <pre>{JSON.stringify(source.config, null, 2)}</pre>
      </details>
      {source.loads && <LoadAttempts loads={source.loads} />}
    </>
  )
}

function LoadAttempts({ loads }: { loads: LoadInfo[] }) {
  return (
    <>
      <h3>Load attempts</h3>
      {loads.length === 0 && <p>No load attempts yet.</p>}
      {loads.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Started</th>
              <th>Finished</th>
              <th>Outcome</th>
              <th>Message</th>
              <th>From cache</th>
            </tr>
          </thead>
          <tbody>
            {loads.map((load) => (
              <tr key={load.started_at}>
                <td>{load.started_at}</td>
                <td>{load.finished_at ?? '–'}</td>
                <td>{load.outcome ?? '–'}</td>
                <td>{load.message ?? '–'}</td>
                <td>{load.from_cache ? 'yes' : 'no'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

/** Status values from which a source can be approved (STATUS_TRANSITIONS in the API). */
const APPROVABLE = ['proposed', 'disabled']

/** Text when an admin action is not allowed (403). */
const FORBIDDEN = 'Only admins can change sources.'

/** Approving a source with the license the admin confirms; prefilled with the stored one. */
function ApproveSource({ source, onDone }: { source: SourceDetails; onDone: (message: string) => void }) {
  const headingId = useId()
  const [license, setLicense] = useState(source.license ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function approve() {
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`/api/sources/${encodeURIComponent(source.id)}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ license: license.trim() }),
      })
      if (response.ok) {
        onDone('The source was approved and queued for loading.')
      } else {
        setError(await failureText(response, 'The approval', [404, 409, 422, 503], FORBIDDEN))
      }
    } catch {
      setError(unreachableText('The approval'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      className="wide"
      aria-labelledby={headingId}
      onSubmit={(event) => {
        event.preventDefault()
        void approve()
      }}
    >
      <h3 id={headingId}>Approve</h3>
      <label>
        License
        {/* Same length as LICENSE_MAX_LENGTH in the API. */}
        <input
          name="license"
          required
          maxLength={200}
          value={license}
          onChange={(event) => setLicense(event.target.value)}
        />
      </label>
      <button type="submit" disabled={busy || !license.trim()}>
        Approve
      </button>
      {error && <p role="alert">{error}</p>}
    </form>
  )
}

function SourceDetailPage() {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // Counts the changes by admins; each one loads the source again.
  const [version, setVersion] = useState(0)
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => {
    // What the API shows depends on who is logged in, so wait until that
    // is known and load again whenever it or the source ID changes.
    if (user === undefined) {
      return
    }
    let active = true
    const done = (result: DetailResult) => {
      if (active) {
        setLoaded({ user, id, result })
      }
    }
    apiFetch(`/api/sources/${encodeURIComponent(id)}`)
      .then(async (response): Promise<DetailResult> => {
        // Hidden sources answer 404 like unknown ones.
        if (response.status === 404) {
          return { kind: 'missing' }
        }
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return { kind: 'loaded', source: (await response.json()) as SourceDetails }
      })
      .then(done, () => done({ kind: 'error' }))
    return () => {
      active = false
    }
  }, [user, id, version])

  // A result loaded for another login status or source is outdated: show "loading".
  // After a change, the old result stays visible until the new one arrives.
  const state: DetailState =
    loaded !== null && loaded.user === user && loaded.id === id ? loaded.result : { kind: 'loading' }

  return (
    <section>
      <h2>Source {id}</h2>
      {state.kind === 'loading' && <p>Loading…</p>}
      {state.kind === 'missing' && <p>Source not found.</p>}
      {state.kind === 'error' && <p role="alert">The source could not be loaded.</p>}
      {state.kind === 'loaded' && (
        <>
          <SourceFields source={state.source} />
          {isAdmin && APPROVABLE.includes(state.source.status) && (
            <ApproveSource
              key={state.source.status}
              source={state.source}
              onDone={(text) => {
                setMessage(text)
                setVersion((count) => count + 1)
              }}
            />
          )}
        </>
      )}
      {message && <p role="status">{message}</p>}
    </section>
  )
}

export default SourceDetailPage
