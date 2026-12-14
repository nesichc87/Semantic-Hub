import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'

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
    </>
  )
}

function SourceDetailPage() {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const [loaded, setLoaded] = useState<Loaded | null>(null)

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
  }, [user, id])

  // A result loaded for another login status or source is outdated: show "loading".
  const state: DetailState =
    loaded !== null && loaded.user === user && loaded.id === id ? loaded.result : { kind: 'loading' }

  return (
    <section>
      <h2>Source {id}</h2>
      {state.kind === 'loading' && <p>Loading…</p>}
      {state.kind === 'missing' && <p>Source not found.</p>}
      {state.kind === 'error' && <p role="alert">The source could not be loaded.</p>}
      {state.kind === 'loaded' && <SourceFields source={state.source} />}
    </section>
  )
}

export default SourceDetailPage