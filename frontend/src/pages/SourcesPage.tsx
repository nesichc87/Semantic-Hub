import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { useText } from '../language-context'

/** The fields of a catalog source (SourceDetails in the API) the list shows. */
interface Source {
  id: string
  type: string
  prefixes: string[]
  status: string
  license: string | null
}

type ListState = { kind: 'loading' } | ListResult

type ListResult = { kind: 'error' } | { kind: 'loaded'; sources: Source[] }

/** A result together with the login status it was loaded for. */
interface Loaded {
  user: AuthState
  result: ListResult
}

function SourcesPage() {
  const { user } = useAuth()
  const { t } = useText()
  const [loaded, setLoaded] = useState<Loaded | null>(null)

  useEffect(() => {
    // What the list contains depends on who is logged in, so wait until that
    // is known and load again whenever it changes.
    if (user === undefined) {
      return
    }
    let active = true
    const done = (result: ListResult) => {
      if (active) {
        setLoaded({ user, result })
      }
    }
    apiFetch('/api/sources')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return (await response.json()) as Source[]
      })
      .then(
        (sources) => done({ kind: 'loaded', sources }),
        () => done({ kind: 'error' }),
      )
    return () => {
      active = false
    }
  }, [user])

  // A result loaded for another login status is outdated: show "loading".
  const state: ListState = loaded !== null && loaded.user === user ? loaded.result : { kind: 'loading' }

  return (
    <section>
      <h2>{t('sources.title')}</h2>
      {state.kind === 'loading' && <p>{t('common.loading')}</p>}
      {state.kind === 'error' && <p role="alert">{t('sources.error')}</p>}
      {state.kind === 'loaded' && state.sources.length === 0 && (
        <>
          <p>{t('sources.empty')}</p>
          {user?.role === 'admin' && (
            <p>
              {t('sources.seedHint')}{' '}
              <Link to="/seed-sources">{t('nav.seedSources')}</Link>.
            </p>
          )}
        </>
      )}
      {state.kind === 'loaded' && state.sources.length > 0 && (
        <table className="sources">
          <thead>
            <tr>
              <th>{t('sources.headerId')}</th>
              <th>{t('sources.headerType')}</th>
              <th>{t('sources.headerPrefixes')}</th>
              <th>{t('sources.headerStatus')}</th>
              <th>{t('sources.headerLicense')}</th>
            </tr>
          </thead>
          <tbody>
            {state.sources.map((source) => (
              <tr key={source.id}>
                <td className="code"><Link to={`/sources/${encodeURIComponent(source.id)}`}>{source.id}</Link></td>
                <td className="code">{source.type}</td>
                <td className="code">{source.prefixes.join(', ')}</td>
                <td>{source.status}</td>
                <td>{source.license ?? '–'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

export default SourcesPage
