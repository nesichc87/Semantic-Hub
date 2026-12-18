import { useEffect, useState } from 'react'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { OverlapResult, type OverlapReport } from '../components/OverlapResult'
import { useText } from '../language-context'

type ReportResult = { kind: 'error' } | { kind: 'loaded'; report: OverlapReport }

type ReportState = { kind: 'loading' } | ReportResult

/** A result together with the login status and the check it was loaded for. */
interface Loaded {
  user: AuthState
  version: number
  result: ReportResult
}

/** The overlap report of all registered sources (GET /api/overlaps, admins only). */
function OverlapsPage() {
  const { user } = useAuth()
  const { t } = useText()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // Counts the checks; "Check again" starts a new one.
  const [version, setVersion] = useState(0)

  useEffect(() => {
    // Only admins may read the report; the API answers 401/403 otherwise.
    if (!isAdmin) {
      return
    }
    let active = true
    const done = (result: ReportResult) => {
      if (active) {
        setLoaded({ user, version, result })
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
  }, [isAdmin, user, version])

  // A result loaded for another login status is outdated: show "loading".
  // While checking again, the last result stays visible.
  const state: ReportState =
    loaded !== null && loaded.user === user ? loaded.result : { kind: 'loading' }
  const checking = state.kind === 'loading' || loaded?.version !== version

  if (user !== undefined && !isAdmin) {
    return (
      <section>
        <h2>{t('overlaps.title')}</h2>
        <p>{t('overlaps.forbidden')}</p>
      </section>
    )
  }

  return (
    <section>
      <h2>{t('overlaps.title')}</h2>
      {isAdmin && state.kind !== 'loading' && (
        <button type="button" disabled={checking} onClick={() => setVersion((count) => count + 1)}>
          {t('overlaps.checkAgain')}
        </button>
      )}
      {isAdmin && checking && <p>{t('overlaps.checking')}</p>}
      {isAdmin && state.kind === 'error' && <p role="alert">{t('overlaps.error')}</p>}
      {isAdmin && state.kind === 'loaded' && <OverlapResult report={state.report} />}
    </section>
  )
}

export default OverlapsPage
