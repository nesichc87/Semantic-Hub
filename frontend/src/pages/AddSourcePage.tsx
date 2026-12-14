import { useEffect, useId, useState, type ReactNode } from 'react'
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
 
/** One of the first concepts of a preview (PreviewResponse.examples in the API). */
interface Example {
  semantic_id: string
  name: string
  description: string | null
  properties: number
}
 
/** The answer of POST /api/sources/preview (PreviewResponse in the API). */
interface Preview {
  entry: { type: string; config: Record<string, unknown> }
  complete: boolean
  facts: Record<string, unknown> | null
  concepts: number | null
  examples: Example[] | null
  warnings: string[]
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

/** A config value as text; anything else than a string is shown as missing. */
function text(value: unknown): string {
  return typeof value === 'string' ? value : '–'
}

/** Text when proposing is not allowed (403 of the preview, the overlap check and the proposal). */
const DISABLED = 'Proposing sources is currently disabled.'

/**
 * Message for a failed answer. Answers with a status in `withDetail` carry a message for
 * users in `detail`; validation errors carry a list and fall back to the status.
 */
async function failureText(response: Response, action: string, withDetail: number[]): Promise<string> {
  if (response.status === 403) {
    return DISABLED
  }
  const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
  const detail = withDetail.includes(response.status) ? body?.detail : undefined
  return typeof detail === 'string'
    ? `${action} failed: ${detail}`
    : `${action} failed (status ${response.status}).`
}

/** Message when the server could not be reached. */
function unreachableText(action: string): string {
  return `${action} failed: the server could not be reached.`
}

/** The preview; `children` (e.g. the table settings) are shown between the examples and the facts. */
function PreviewResult({ preview, children }: { preview: Preview; children?: ReactNode }) {
  const warningsId = useId()
  const { config } = preview.entry
  return (
    <section>
      <h3>Preview</h3>
      {preview.warnings.length > 0 && (
        <>
          <h4 id={warningsId}>Warnings</h4>
          <ul aria-labelledby={warningsId}>
            {preview.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </>
      )}
      <table className="overview">
        <caption>Overview</caption>
        <tbody>
          <tr>
            <th scope="row">Type</th>
            <td className="code">{preview.entry.type}</td>
          </tr>
          <tr>
            <th scope="row">ID</th>
            <td className="code">{text(config.id)}</td>
          </tr>
          <tr>
            <th scope="row">Prefix</th>
            <td className="code">{text(config.prefix)}</td>
          </tr>
          <tr>
            <th scope="row">Concepts</th>
            <td>{preview.concepts ?? '–'}</td>
          </tr>
          <tr>
            <th scope="row">Complete</th>
            <td>{preview.complete ? 'Yes' : 'No'}</td>
          </tr>
        </tbody>
      </table>
      {preview.examples !== null && (
        <table>
          <caption>Examples</caption>
          <thead>
            <tr>
              <th>Semantic ID</th>
              <th>Name</th>
              <th>Description</th>
              <th>Properties</th>
            </tr>
          </thead>
          <tbody>
            {preview.examples.map((example) => (
              <tr key={example.semantic_id}>
                <td className="code">{example.semantic_id}</td>
                <td>{example.name}</td>
                <td>{example.description ?? '–'}</td>
                <td>{example.properties}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {children}
      {preview.facts !== null && (
        <details>
          <summary>Facts</summary>
          <pre>{JSON.stringify(preview.facts, null, 2)}</pre>
        </details>
      )}
      <details>
        <summary>Catalog entry</summary>
        <pre>{JSON.stringify(preview.entry, null, 2)}</pre>
      </details>
    </section>
  )
}

/** Facts of a table preview (describe_table in the API). */
interface TableFacts {
  sheets: string[]
  header_row: number
  columns: { name: string; examples: string[] }[]
}

/** Settings for analysing a table (TableHints in the API). */
interface TableHints {
  sheet?: string
  header_row: number
  delimiter?: string
  columns?: Record<string, string>
}

/** Keys of the column mapping and their labels (TableColumns in the API). */
const COLUMN_KEYS: [string, string][] = [
  ['id', 'Identifier'],
  ['name', 'Name'],
  ['description', 'Description'],
  ['equivalence', 'Equivalence'],
]

/** Delimiters offered for csv tables; empty means the server detects it. */
const DELIMITERS: [string, string][] = [
  ['', 'Detect automatically'],
  [',', 'Comma (,)'],
  [';', 'Semicolon (;)'],
  ['\t', 'Tab'],
  ['|', 'Pipe (|)'],
]

/** Longest example of a column that is shown in full. */
const EXAMPLE_LENGTH = 60

/** A header text on one line; header cells may contain line breaks. */
function oneLine(value: string): string {
  return value.replace(/\s+/g, ' ').trim()
}

/** Examples of a column, each shown once; long ones are shortened. */
function exampleText(examples: string[]): string {
  return [...new Set(examples)]
    .map((value) =>
      value.length > EXAMPLE_LENGTH ? `${value.slice(0, EXAMPLE_LENGTH).trimEnd()}…` : value,
    )
    .join(' · ')
}

/** Table settings for the preview; unset sheet and delimiter and unassigned columns are left out. */
function tableHints(
  sheet: string,
  headerRow: string,
  delimiter: string,
  columns: Record<string, string>,
): TableHints {
  const hints: TableHints = {
    header_row: Number(headerRow),
    columns: Object.fromEntries(Object.entries(columns).filter(([, column]) => column !== '')),
  }
  if (sheet) {
    hints.sheet = sheet
  }
  if (delimiter) {
    hints.delimiter = delimiter
  }
  return hints
}

function TableSettings({
  preview,
  busy,
  onCheck,
}: {
  preview: Preview
  busy: boolean
  onCheck: (table: TableHints) => void
}) {
  const headingId = useId()
  const facts = preview.facts as unknown as TableFacts
  const { config } = preview.entry
  const [sheet, setSheet] = useState(typeof config.sheet === 'string' ? config.sheet : '')
  const [headerRow, setHeaderRow] = useState(String(facts.header_row))
  const [delimiter, setDelimiter] = useState(
    typeof config.delimiter === 'string' ? config.delimiter : '',
  )
  const [columns, setColumns] = useState<Record<string, string>>(() => ({
    ...(config.columns as Record<string, string> | undefined),
  }))
  return (
    <form
      className="wide"
      aria-labelledby={headingId}
      onSubmit={(event) => {
        event.preventDefault()
        const hints = tableHints(sheet, headerRow, delimiter, columns)
        // Column names belong to one header row; after a change the server suggests them again.
        if (
          sheet !== (config.sheet ?? '') ||
          Number(headerRow) !== facts.header_row ||
          delimiter !== (config.delimiter ?? '')
        ) {
          delete hints.columns
        }
        onCheck(hints)
      }}
    >
      <h3 id={headingId}>Table settings</h3>
      {facts.sheets.length > 0 && (
        <label>
          Sheet
          <select name="sheet" value={sheet} onChange={(event) => setSheet(event.target.value)}>
            {facts.sheets.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
      )}
      <label>
        Header row
        <input
          type="number"
          name="header_row"
          min={1}
          required
          value={headerRow}
          onChange={(event) => setHeaderRow(event.target.value)}
        />
      </label>
      {config.format === 'csv' && (
        <label>
          Delimiter
          <select
            name="delimiter"
            value={delimiter}
            onChange={(event) => setDelimiter(event.target.value)}
          >
            {DELIMITERS.map(([value, label]) => (
              <option key={label} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      )}
      <table>
        <caption>Columns in the file</caption>
        <thead>
          <tr>
            <th>Column</th>
            <th>Examples</th>
          </tr>
        </thead>
        <tbody>
          {facts.columns.map((column) => (
            <tr key={column.name}>
              <td>{oneLine(column.name)}</td>
              <td>{exampleText(column.examples)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {COLUMN_KEYS.map(([key, label]) => (
        <label key={key}>
          {label}
          <select
            name={key}
            required={key === 'id'}
            value={columns[key] ?? ''}
            onChange={(event) => setColumns({ ...columns, [key]: event.target.value })}
          >
            {key === 'id' ? (
              <option value="" disabled>
                Choose a column
              </option>
            ) : (
              <option value="">— none —</option>
            )}
            {facts.columns.map((column) => (
              <option key={column.name} value={column.name}>
                {oneLine(column.name)}
              </option>
            ))}
          </select>
        </label>
      ))}
      <button type="submit" disabled={busy}>
        Check again
      </button>
    </form>
  )
}

/** A pair of concepts from two sources (ConfirmedPair in the API). */
interface OverlapPair {
  source_a: string
  a: string
  source_b: string
  b: string
}

/** The answer of POST /api/overlaps (OverlapReport in the API). */
interface OverlapReport {
  confirmed: OverlapPair[]
  external: { namespace: string; references: number }[]
  candidates: (OverlapPair & { name: string })[]
  skipped: { source: string; reason: string }[]
}

/** Most candidates that are listed; the others are only counted. */
const CANDIDATE_LIMIT = 20

/** A pair as [concept, other source, other concept], with the concept of `sourceId` first. */
function fromSource(pair: OverlapPair, sourceId: string): [string, string, string] {
  return pair.source_a === sourceId
    ? [pair.a, pair.source_b, pair.b]
    : [pair.b, pair.source_a, pair.a]
}

/** The overlap report; pairs show the concept of the new source first. */
function OverlapResult({ report, sourceId }: { report: OverlapReport; sourceId: string }) {
  const skippedId = useId()
  const { confirmed, external, candidates, skipped } = report
  const found = confirmed.length + external.length + candidates.length > 0
  return (
    <>
      {!found && <p>No overlaps found.</p>}
      {confirmed.length > 0 && (
        <table>
          <caption>Confirmed overlaps</caption>
          <thead>
            <tr>
              <th>Concept</th>
              <th>Other source</th>
              <th>Other concept</th>
            </tr>
          </thead>
          <tbody>
            {confirmed.map((pair) => {
              const [concept, other, otherConcept] = fromSource(pair, sourceId)
              return (
                <tr key={`${concept} ${other} ${otherConcept}`}>
                  <td className="code">{concept}</td>
                  <td className="code">{other}</td>
                  <td className="code">{otherConcept}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      {candidates.length > 0 && (
        <>
          <table>
            <caption>Candidates</caption>
            <thead>
              <tr>
                <th>Name</th>
                <th>Concept</th>
                <th>Other source</th>
                <th>Other concept</th>
              </tr>
            </thead>
            <tbody>
              {candidates.slice(0, CANDIDATE_LIMIT).map((pair) => {
                const [concept, other, otherConcept] = fromSource(pair, sourceId)
                return (
                  <tr key={`${concept} ${other} ${otherConcept}`}>
                    <td>{pair.name}</td>
                    <td className="code">{concept}</td>
                    <td className="code">{other}</td>
                    <td className="code">{otherConcept}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          {candidates.length > CANDIDATE_LIMIT && (
            <p>{`and ${candidates.length - CANDIDATE_LIMIT} more`}</p>
          )}
        </>
      )}
      {external.length > 0 && (
        <table>
          <caption>External namespaces</caption>
          <thead>
            <tr>
              <th>Namespace</th>
              <th>References</th>
            </tr>
          </thead>
          <tbody>
            {external.map((item) => (
              <tr key={item.namespace}>
                <td className="code">{item.namespace}</td>
                <td>{item.references}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {skipped.length > 0 && (
        <>
          <h4 id={skippedId}>Not compared</h4>
          <ul aria-labelledby={skippedId}>
            {skipped.map((item) => (
              <li key={item.source}>{`${item.source}: ${item.reason}`}</li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}

/** The answer of POST /api/sources (SourceDetails in the API, only what is shown). */
interface SavedSource {
  id: string
  status: string
}

/**
 * Proposing the previewed source; the overlap check is optional. While `busy`, a new
 * preview is on its way and the entry may change, so nothing can be checked or proposed.
 */
function ProposeSource({ preview, busy }: { preview: Preview; busy: boolean }) {
  const headingId = useId()
  const [checking, setChecking] = useState(false)
  const [report, setReport] = useState<OverlapReport | null>(null)
  const [license, setLicense] = useState('')
  const hintId = useId()
  // Licenses the file names itself; shown as a hint, never taken over.
  const named = preview.facts?.licenses_in_file
  const licenses = Array.isArray(named) ? named.filter((item): item is string => typeof item === 'string') : []
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState<SavedSource | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)

  async function checkOverlaps() {
    setChecking(true)
    setReport(null)
    setError(null)
    try {
      const response = await apiFetch('/api/overlaps', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ entry: preview.entry }),
      })
      if (response.ok) {
        setReport((await response.json()) as OverlapReport)
      } else {
        setError(await failureText(response, 'The overlap check', [422]))
      }
    } catch {
      setError(unreachableText('The overlap check'))
    } finally {
      setChecking(false)
    }
  }

  /** Save the entry in the catalog; an empty license is left out. */
  async function propose() {
    setSaving(true)
    setSaveError(null)
    const body: Record<string, unknown> = { ...preview.entry }
    if (license.trim()) {
      body.license = license.trim()
    }
    try {
      const response = await apiFetch('/api/sources', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (response.ok) {
        setSaved((await response.json()) as SavedSource)
      } else {
        setSaveError(await failureText(response, 'The proposal', [409, 422]))
      }
    } catch {
      setSaveError(unreachableText('The proposal'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form
      className="wide"
      aria-labelledby={headingId}
      onSubmit={(event) => {
        event.preventDefault()
        void propose()
      }}
    >
      <h3 id={headingId}>Propose source</h3>
      <button type="button" disabled={busy || checking} onClick={() => void checkOverlaps()}>
        Check overlaps
      </button>
      {checking && <p>Checking overlaps…</p>}
      {error && <p role="alert">{error}</p>}
      {report && <OverlapResult report={report} sourceId={text(preview.entry.config.id)} />}
      <label>
        License
        {/* Same length as LICENSE_MAX_LENGTH in the API. */}
        <input
          name="license"
          maxLength={200}
          value={license}
          aria-describedby={licenses.length > 0 ? hintId : undefined}
          onChange={(event) => setLicense(event.target.value)}
        />
      </label>
      {licenses.length > 0 && <p id={hintId}>{`Licenses named in the file: ${licenses.join(', ')}`}</p>}
      <button type="submit" disabled={busy || saving || saved !== null}>
        Propose source
      </button>
      {saveError && <p role="alert">{saveError}</p>}
      {saved && (
        <>
          <p role="status">{`The source ${saved.id} was saved with status ${saved.status}.`}</p>
          <p>
            <Link to="/sources">Sources</Link>
          </p>
        </>
      )}
    </form>
  )
}

function PreviewForm() {
  const [location, setLocation] = useState('')
  const [format, setFormat] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [prefix, setPrefix] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Preview | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Fields of the last preview from the form; checking again sends them with the table settings.
  const [sent, setSent] = useState<Record<string, string>>({})
  // Counts the answers so that the table settings start again from each new one.
  const [version, setVersion] = useState(0)

  /** Send a preview; with `keep`, the last result stays visible until a new one arrives. */
  async function preview(body: Record<string, unknown>, keep = false) {
    setBusy(true)
    if (!keep) {
      setResult(null)
    }
    setError(null)
    try {
      const response = await apiFetch('/api/sources/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (response.ok) {
        setResult((await response.json()) as Preview)
        setVersion((count) => count + 1)
      } else {
        setError(await failureText(response, 'The preview', [422]))
      }
    } catch {
      setError(unreachableText('The preview'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <form
        className="wide"
        onSubmit={(event) => {
          event.preventDefault()
          const body = previewBody(location, format, sourceId, prefix)
          setSent(body)
          void preview(body)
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
            {FORMATS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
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
      {error && <p role="alert">{error}</p>}
      {result && (
        <PreviewResult preview={result}>
          {result.entry.type === 'table' && result.facts !== null && (
            <TableSettings
              key={version}
              preview={result}
              busy={busy}
              onCheck={(table) => void preview({ ...sent, table }, true)}
            />
          )}
        </PreviewResult>
      )}
      {result?.complete && <ProposeSource key={version} preview={result} busy={busy} />}
    </>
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
    content = <p>{DISABLED}</p>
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
