import { useEffect, useState, type ReactNode } from 'react'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { OverlapResult, type OverlapReport } from '../components/OverlapResult'

type ReportResult = { kind: 'error' } | { kind: 'loaded'; report: OverlapReport }

type ReportState = { kind: 'loading' } | ReportResult

/** A result together with the login status it was loaded for. */
interface Loaded {
  user: AuthState
  result: ReportResult
}

/** The overlap report of all registered sources (GET /api/overlaps, admins only). */
function OverlapsPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)

  useEffect(() => {
    // Only admins may read the report; the API answers 401/403 otherwise.
    if (!isAdmin) {
      return
    }
    let active = true
    const done = (result: ReportResult) => {
      if (active) {
        setLoaded({ user, result })
      }
    }
    apiFetch('/api/overlaps')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return (await response.json()) as OverlapReport
      })
      .then(
        (report) => done({ kind: 'loaded', report }),
        () => done({ kind: 'error' }),
      )
    return () => {
      active = false
    }
  }, [isAdmin, user])

  // A result loaded for another login status is outdated: show "loading".
  const state: ReportState =
    loaded !== null && loaded.user === user ? loaded.result : { kind: 'loading' }

  let content: ReactNode = null
  if (user !== undefined && !isAdmin) {
    content = <p>Only admins can see the overlap report.</p>
  } else if (isAdmin && state.kind === 'loading') {
    content = <p>Checking overlaps…</p>
  } else if (isAdmin && state.kind === 'error') {
    content = <p role="alert">The overlap report could not be loaded.</p>
  } else if (isAdmin && state.kind === 'loaded') {
    content = <OverlapResult report={state.report} />
  }

  return (
    <section>
      <h2>Overlaps</h2>
      {content}
    </section>
  )
}

export default OverlapsPage
