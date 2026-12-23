import { useEffect, useState } from 'react'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { OverlapResult, type OverlapPair, type OverlapReport } from '../components/OverlapResult'
import { useText } from '../language-context'

type ReportResult = { kind: 'error' } | { kind: 'loaded'; report: OverlapReport }

type ReportState = { kind: 'loading' } | ReportResult

/** A result together with the login status and the check it was loaded for. */
interface Loaded {
  user: AuthState
  version: number
  result: ReportResult
}

/** The sources that occur in the pairs of a report, sorted. */
function pairedSources(report: OverlapReport): string[] {
  const pairs = [...report.confirmed, ...report.candidates]
  return [...new Set(pairs.flatMap((pair) => [pair.source_a, pair.source_b]))].sort()
}

/**
 * The part of a report that belongs to one source. External references are
 * counted over all sources and cannot be assigned to one, so they are left out.
 */
function reportOf(report: OverlapReport, sourceId: string): OverlapReport {
  const belongs = (pair: OverlapPair) => pair.source_a === sourceId || pair.source_b === sourceId
  return {
    ...report,
    confirmed: report.confirmed.filter(belongs),
    candidates: report.candidates.filter(belongs),
    external: [],
  }
}

/** A report with a filter for one source; "" stands for all sources. */
function FilteredReport({ report }: { report: OverlapReport }) {
  const { t } = useText()
  const [chosen, setChosen] = useState('')
  const sources = pairedSources(report)
  // After checking again, the chosen source may have no overlaps any more.
  const sourceId = sources.includes(chosen) ? chosen : ''
  return (
    <>
      {sources.length > 0 && (
        <label>
          {t('overlaps.source')}
          <select name="source" value={sourceId} onChange={(event) => setChosen(event.target.value)}>
            <option value="">{t('overlaps.allSources')}</option>
            {sources.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </label>
      )}
      {sourceId === '' ? (
        <OverlapResult report={report} />
      ) : (
        <OverlapResult report={reportOf(report, sourceId)} sourceId={sourceId} />
      )}
    </>
  )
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
      {isAdmin && state.kind === 'loaded' && <FilteredReport report={state.report} />}
    </section>
  )
}

export default OverlapsPage
