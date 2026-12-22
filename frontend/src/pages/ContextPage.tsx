import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { apiFetch } from '../api'
import { useAuth } from '../auth-context'
import { failureText, unreachableText } from '../failures'
import { useText } from '../language-context'

/** A known location of a namespace's file (ContextResponse.namespaces[].hits in the API). */
interface Hit {
  origin: 'catalog' | 'seed' | 'table'
  source_id: string | null
  status: string | null
  locations: string[]
  format: string | null
  license: string | null
}

/** One namespace of the context. */
interface ContextNamespace {
  namespace: string
  prefix: string | null
  references: number
  hits: Hit[]
  try_preview: boolean
}

/** Answer of POST /api/sources/context. */
interface Analysis {
  namespaces: ContextNamespace[]
  imports: string[]
  warnings: string[]
}

/** Address of the preview for a location, with the format if it is known. */
function previewPath(location: string, format: string | null) {
  const query = `location=${encodeURIComponent(location)}`
  return `/sources/new?${query}${format ? `&format=${encodeURIComponent(format)}` : ''}`
}

/**
 * Where the preview of a namespace starts: the file from the download table,
 * else the namespace itself if it can be tried; none if a source covers it.
 */
function previewTarget(entry: ContextNamespace): string | null {
  const table = entry.hits.find((hit) => hit.origin === 'table' && hit.locations.length > 0)
  if (table) {
    return previewPath(table.locations[0], table.format)
  }
  return entry.try_preview ? previewPath(entry.namespace, null) : null
}

function NamespaceRow({ entry }: { entry: ContextNamespace }) {
  const { t } = useText()
  const known = entry.hits.map((hit) => {
    if (hit.origin === 'table') {
      return t('context.table')
    }
    if (hit.origin === 'seed') {
      return t('context.seed', { source: hit.source_id ?? '' })
    }
    return t('context.catalog', { source: hit.source_id ?? '', status: hit.status ?? '' })
  })
  const target = previewTarget(entry)
  return (
    <tr>
      <td className="code">{entry.namespace}</td>
      <td className="code">{entry.prefix}</td>
      <td>{entry.references}</td>
      <td>{known.join(', ')}</td>
      <td>{target && <Link to={target}>{t('context.preview')}</Link>}</td>
    </tr>
  )
}

/** Sources from a JSON-LD context: lists its namespaces and links each to the preview. */
function ContextPage() {
  const { user } = useAuth()
  const { t } = useText()
  // The analysed context stays in the address, so that "back" and links show it again.
  const [params, setParams] = useSearchParams()
  const [location, setLocation] = useState(() => params.get('location') ?? '')
  const [busy, setBusy] = useState(false)
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function analyse() {
    setBusy(true)
    setAnalysis(null)
    setError(null)
    try {
      const response = await apiFetch('/api/sources/context', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ location: location.trim() }),
      })
      if (response.ok) {
        setAnalysis((await response.json()) as Analysis)
      } else {
        setError(await failureText(response, t('context.action'), [422], t('add.disabled'), t))
      }
    } catch {
      setError(unreachableText(t('context.action'), t))
    } finally {
      setBusy(false)
    }
  }

  // With a location in the address, the form is submitted once when it opens.
  const form = useRef<HTMLFormElement>(null)
  const autoStart = useRef(params.get('location') !== null)
  useEffect(() => {
    if (autoStart.current) {
      autoStart.current = false
      form.current?.requestSubmit()
    }
  }, [])

  if (user === null) {
    return (
      <section>
        <h2>{t('context.title')}</h2>
        <p>
          <Link to="/login">{t('add.loginLink')}</Link>
          {t('context.loginHint')}
        </p>
      </section>
    )
  }

  return (
    <section>
      <h2>{t('context.title')}</h2>
      <p>{t('context.intro')}</p>
      <form
        ref={form}
        className="wide"
        onSubmit={(event) => {
          event.preventDefault()
          setParams({ location: location.trim() }, { replace: true })
          void analyse()
        }}
      >
        <label>
          {t('context.location')}
          <input
            type="url"
            name="location"
            required
            value={location}
            onChange={(event) => setLocation(event.target.value)}
          />
        </label>
        <button type="submit" disabled={busy}>
          {t('context.analyse')}
        </button>
      </form>
      {busy && <p>{t('context.analysing')}</p>}
      {error && <p role="alert">{error}</p>}
      {analysis && analysis.warnings.length > 0 && (
        <>
          <h3>{t('context.warnings')}</h3>
          <ul>
            {analysis.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </>
      )}
      {analysis && analysis.namespaces.length === 0 && <p>{t('context.none')}</p>}
      {analysis && analysis.namespaces.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>{t('context.namespace')}</th>
              <th>{t('context.prefix')}</th>
              <th>{t('context.references')}</th>
              <th>{t('context.known')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {analysis.namespaces.map((entry) => (
              <NamespaceRow key={entry.namespace} entry={entry} />
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

export default ContextPage
