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

/** Formats the preview accepts (PreviewRequest.format in the API); empty means detect. */
const FORMATS: [string, string][] = [
  ['', 'Detect automatically'],
  ['turtle', 'Turtle'],
  ['json-ld', 'JSON-LD'],
  ['xml', 'RDF/XML'],
  ['xsd', 'XML Schema (XSD)'],
  ['xlsx', 'Excel (xlsx)'],
  ['csv', 'CSV'],
]

/** Body of POST /api/sources/preview; empty optional fields are left out. */
function previewBody(location: string, format: string, sourceId: string, prefix: string) {
  const body: Record<string, string> = { location: location.trim() }
  if (format) {
    body.format = format
  }
  if (sourceId.trim()) {
    body.source_id = sourceId.trim()
  }
  if (prefix.trim()) {
    body.prefix = prefix.trim()
  }
  return body
}

function PreviewForm() {
  const [location, setLocation] = useState('')
  const [format, setFormat] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [prefix, setPrefix] = useState('')
  const [busy, setBusy] = useState(false)

  async function preview() {
    setBusy(true)
    try {
      await apiFetch('/api/sources/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(previewBody(location, format, sourceId, prefix)),
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        void preview()
      }}
    >
      <label>
        Location
        <input
          type="url"
          name="location"
          required
          value={location}
          onChange={(event) => setLocation(event.target.value)}
        />
      </label>
      <label>
        Format
        <select name="format" value={format} onChange={(event) => setFormat(event.target.value)}>
          {FORMATS.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      </label>
      <label>
        Source ID
        <input
          name="source_id"
          value={sourceId}
          onChange={(event) => setSourceId(event.target.value)}
        />
      </label>
      <label>
        Prefix
        <input name="prefix" value={prefix} onChange={(event) => setPrefix(event.target.value)} />
      </label>
      <button type="submit" disabled={busy}>
        Preview
      </button>
    </form>
  )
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
    content = <PreviewForm />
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