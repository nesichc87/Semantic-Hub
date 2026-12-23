import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { OverlapResult, type OverlapReport } from '../components/OverlapResult'
import { duplicatesIn, failureText, unreachableText } from '../failures'
import { useText } from '../language-context'
import type { TextKey } from '../texts'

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

/** Formats the preview accepts (PreviewRequest.format in the API); "detect" comes first in the form. */
const FORMATS: [string, string][] = [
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

/** The preview; `children` (e.g. the table settings) are shown between the examples and the facts. */
function PreviewResult({ preview, children }: { preview: Preview; children?: ReactNode }) {
  const { t } = useText()
  const warningsId = useId()
  const { config } = preview.entry
  return (
    <section>
      <h3>{t('add.previewTitle')}</h3>
      {preview.warnings.length > 0 && (
        <>
          <h4 id={warningsId}>{t('add.warnings')}</h4>
          <ul aria-labelledby={warningsId}>
            {preview.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </>
      )}
      <table className="overview">
        <caption>{t('add.overview')}</caption>
        <tbody>
          <tr>
            <th scope="row">{t('add.type')}</th>
            <td className="code">{preview.entry.type}</td>
          </tr>
          <tr>
            <th scope="row">{t('add.id')}</th>
            <td className="code">{text(config.id)}</td>
          </tr>
          <tr>
            <th scope="row">{t('add.prefix')}</th>
            <td className="code">{text(config.prefix)}</td>
          </tr>
          <tr>
            <th scope="row">{t('add.concepts')}</th>
            <td>{preview.concepts ?? '–'}</td>
          </tr>
          <tr>
            <th scope="row">{t('add.complete')}</th>
            <td>{preview.complete ? t('add.yes') : t('add.no')}</td>
          </tr>
        </tbody>
      </table>
      {preview.examples !== null && (
        <table>
          <caption>{t('add.examples')}</caption>
          <thead>
            <tr>
              <th>{t('add.semanticId')}</th>
              <th>{t('add.name')}</th>
              <th>{t('add.description')}</th>
              <th>{t('add.properties')}</th>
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
          <summary>{t('add.facts')}</summary>
          <pre>{JSON.stringify(preview.facts, null, 2)}</pre>
        </details>
      )}
      <details>
        <summary>{t('add.catalogEntry')}</summary>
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
const COLUMN_KEYS: [string, TextKey][] = [
  ['id', 'add.identifier'],
  ['name', 'add.name'],
  ['description', 'add.description'],
  ['equivalence', 'add.equivalence'],
]

/** Delimiters offered for csv tables; empty means the server detects it. */
const DELIMITERS: [string, TextKey][] = [
  ['', 'add.detect'],
  [',', 'add.comma'],
  [';', 'add.semicolon'],
  ['\t', 'add.tab'],
  ['|', 'add.pipe'],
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
  const { t } = useText()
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
      <h3 id={headingId}>{t('add.tableSettings')}</h3>
      {facts.sheets.length > 0 && (
        <label>
          {t('add.sheet')}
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
        {t('add.headerRow')}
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
          {t('add.delimiter')}
          <select
            name="delimiter"
            value={delimiter}
            onChange={(event) => setDelimiter(event.target.value)}
          >
            {DELIMITERS.map(([value, label]) => (
              <option key={label} value={value}>
                {t(label)}
              </option>
            ))}
          </select>
        </label>
      )}
      <table>
        <caption>{t('add.columnsInFile')}</caption>
        <thead>
          <tr>
            <th>{t('add.column')}</th>
            <th>{t('add.examples')}</th>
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
          {t(label)}
          <select
            name={key}
            required={key === 'id'}
            value={columns[key] ?? ''}
            onChange={(event) => setColumns({ ...columns, [key]: event.target.value })}
          >
            {key === 'id' ? (
              <option value="" disabled>
                {t('add.chooseColumn')}
              </option>
            ) : (
              <option value="">{t('add.none')}</option>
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
        {t('add.checkAgain')}
      </button>
    </form>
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
  const { t } = useText()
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
  // Admins can approve the source when saving it; then the license is required.
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [approve, setApprove] = useState(true)
  const approveNow = isAdmin && approve
  // Other sources with the same location, reported when approving; approving then needs a confirmation.
  const [duplicates, setDuplicates] = useState<string[] | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const unconfirmed = approveNow && duplicates !== null && !confirmed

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
        setError(await failureText(response, t('add.overlapAction'), [422], t('add.disabled'), t))
      }
    } catch {
      setError(unreachableText(t('add.overlapAction'), t))
    } finally {
      setChecking(false)
    }
  }

  /** Save the entry in the catalog; an empty license is left out, `approve` is sent only when set. */
  async function propose() {
    setSaving(true)
    setSaveError(null)
    const body: Record<string, unknown> = { ...preview.entry }
    if (license.trim()) {
      body.license = license.trim()
    }
    if (approveNow) {
      body.approve = true
      if (confirmed) {
        body.confirm_duplicate = true
      }
    }
    try {
      const response = await apiFetch('/api/sources', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const found = await duplicatesIn(response)
      if (response.ok) {
        setSaved((await response.json()) as SavedSource)
      } else if (found !== null) {
        setDuplicates(found)
      } else {
        setSaveError(await failureText(response, t('add.proposalAction'), [409, 422], t('add.disabled'), t))
      }
    } catch {
      setSaveError(unreachableText(t('add.proposalAction'), t))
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
      <h3 id={headingId}>{t('add.propose')}</h3>
      <button type="button" disabled={busy || checking} onClick={() => void checkOverlaps()}>
        {t('add.checkOverlaps')}
      </button>
      {checking && <p>{t('add.checking')}</p>}
      {error && <p role="alert">{error}</p>}
      {report && <OverlapResult report={report} sourceId={text(preview.entry.config.id)} />}
      <label>
        {t('add.license')}
        {/* Same length as LICENSE_MAX_LENGTH in the API. */}
        <input
          name="license"
          maxLength={200}
          value={license}
          aria-describedby={licenses.length > 0 ? hintId : undefined}
          onChange={(event) => setLicense(event.target.value)}
        />
      </label>
      {licenses.length > 0 && <p id={hintId}>{t('add.licensesInFile', { licenses: licenses.join(', ') })}</p>}
      {isAdmin && (
        <label>
          <input
            type="checkbox"
            name="approve"
            checked={approve}
            onChange={(event) => setApprove(event.target.checked)}
          />
          {t('add.approveNow')}
        </label>
      )}
      {approveNow && duplicates && (
        <>
          <div role="alert">
            <p>{t('duplicates.found')}</p>
            <ul>
              {duplicates.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </div>
          <label>
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => setConfirmed(event.target.checked)}
            />
            {t('duplicates.confirm')}
          </label>
        </>
      )}
      <button
        type="submit"
        disabled={busy || saving || saved !== null || (approveNow && !license.trim()) || unconfirmed}
      >
        {t('add.propose')}
      </button>
      {saveError && <p role="alert">{saveError}</p>}
      {saved && (
        <>
          <p role="status">{t('add.saved', { id: saved.id, status: saved.status })}</p>
          <p>
            <Link to="/sources">{t('add.sourcesLink')}</Link>
          </p>
        </>
      )}
    </form>
  )
}

/** A known format from the address, else automatic detection. */
function knownFormat(value: string | null) {
  return FORMATS.some(([known]) => known === value) ? (value as string) : ''
}

function PreviewForm() {
  const { t } = useText()
  // A location and format in the address (e.g. from the context page) fill the form.
  const [params] = useSearchParams()
  const [location, setLocation] = useState(() => params.get('location') ?? '')
  const [format, setFormat] = useState(() => knownFormat(params.get('format')))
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
        setError(await failureText(response, t('add.previewAction'), [422], t('add.disabled'), t))
      }
    } catch {
      setError(unreachableText(t('add.previewAction'), t))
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

  return (
    <>
      <form
        ref={form}
        className="wide"
        onSubmit={(event) => {
          event.preventDefault()
          const body = previewBody(location, format, sourceId, prefix)
          setSent(body)
          void preview(body)
        }}
      >
        <label>
          {t('add.location')}
          <input
            type="url"
            name="location"
            required
            value={location}
            onChange={(event) => setLocation(event.target.value)}
          />
        </label>
        <label>
          {t('add.format')}
          <select name="format" value={format} onChange={(event) => setFormat(event.target.value)}>
            <option value="">{t('add.detect')}</option>
            {FORMATS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('add.sourceId')}
          <input
            name="source_id"
            value={sourceId}
            onChange={(event) => setSourceId(event.target.value)}
          />
        </label>
        <label>
          {t('add.prefix')}
          <input name="prefix" value={prefix} onChange={(event) => setPrefix(event.target.value)} />
        </label>
        <button type="submit" disabled={busy}>
          {t('add.preview')}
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
  const { t } = useText()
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
        <Link to="/login">{t('add.loginLink')}</Link>
        {t('add.loginHint')}
      </p>
    )
  } else if (isAdmin || (access?.kind === 'loaded' && access.enabled)) {
    content = <PreviewForm />
  } else if (access?.kind === 'loaded') {
    content = <p>{t('add.disabled')}</p>
  } else if (access?.kind === 'error') {
    content = <p role="alert">{t('add.settingsError')}</p>
  } else if (user !== undefined) {
    content = <p>{t('common.loading')}</p>
  }

  return (
    <section>
      <h2>{t('add.title')}</h2>
      {content}
    </section>
  )
}

export default AddSourcePage
