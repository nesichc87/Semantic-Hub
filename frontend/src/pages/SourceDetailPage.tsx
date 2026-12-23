import { useEffect, useId, useState } from 'react'
import { Link, useParams } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { duplicatesIn, failureText, unreachableText } from '../failures'
import { useText } from '../language-context'
import type { Translate } from '../texts'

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
  const { t } = useText()
  return (
    <>
      <dl>
        <dt>{t('source.type')}</dt>
        <dd className="code">{source.type}</dd>
        <dt>{t('source.prefixes')}</dt>
        <dd className="code">{source.prefixes.join(', ')}</dd>
        <dt>{t('source.status')}</dt>
        <dd>{source.status}</dd>
        {source.status_reason && (
          <>
            <dt>{t('source.statusReason')}</dt>
            <dd>{source.status_reason}</dd>
          </>
        )}
        <dt>{t('source.license')}</dt>
        <dd>{source.license ?? '–'}</dd>
        {source.proposed_by && (
          <>
            <dt>{t('source.proposedBy')}</dt>
            <dd>{source.proposed_by}</dd>
          </>
        )}
        <dt>{t('source.created')}</dt>
        <dd>{source.created_at}</dd>
        <dt>{t('source.updated')}</dt>
        <dd>{source.updated_at}</dd>
      </dl>
      <details>
        <summary>{t('source.configuration')}</summary>
        <pre>{JSON.stringify(source.config, null, 2)}</pre>
      </details>
      {source.loads && <LoadAttempts loads={source.loads} />}
    </>
  )
}

function LoadAttempts({ loads }: { loads: LoadInfo[] }) {
  const { t } = useText()
  return (
    <>
      <h3>{t('source.loadAttempts')}</h3>
      {loads.length === 0 && <p>{t('source.noLoadAttempts')}</p>}
      {loads.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>{t('source.started')}</th>
              <th>{t('source.finished')}</th>
              <th>{t('source.outcome')}</th>
              <th>{t('source.message')}</th>
              <th>{t('source.fromCache')}</th>
            </tr>
          </thead>
          <tbody>
            {loads.map((load) => (
              <tr key={load.started_at}>
                <td>{load.started_at}</td>
                <td>{load.finished_at ?? '–'}</td>
                <td>{load.outcome ?? '–'}</td>
                <td>{load.message ?? '–'}</td>
                <td>{load.from_cache ? t('source.yes') : t('source.no')}</td>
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

/** Status values in which a source can be loaded again or disabled (shown under "Maintenance"). */
const RELOADABLE = ['active', 'error']
const DISABLEABLE = ['approved', 'active', 'error']

/** Status values in which a source can be deleted (DELETABLE_STATUSES in the API). */
const DELETABLE = ['disabled', 'rejected']

/** Why an action failed: the message, and the other sources with the same location if any. */
interface ActionFailure {
  text: string
  duplicates: string[] | null
}

/**
 * Send an admin action for a source: POST /api/sources/{id}/{action}. Returns null on
 * success, otherwise the failure message for `subject` in the language of `t`.
 */
async function sendAction(
  source: SourceDetails,
  action: string,
  subject: string,
  withDetail: number[],
  t: Translate,
  body?: Record<string, string | boolean>,
): Promise<ActionFailure | null> {
  try {
    const response = await apiFetch(`/api/sources/${encodeURIComponent(source.id)}/${action}`, {
      method: 'POST',
      ...(body && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    })
    if (response.ok) {
      return null
    }
    // Before failureText, which reads the answer itself.
    const duplicates = await duplicatesIn(response)
    return {
      text: await failureText(response, subject, withDetail, t('source.forbidden'), t),
      duplicates,
    }
  } catch {
    return { text: unreachableText(subject, t), duplicates: null }
  }
}

/** An admin action on a source that sends one text field, e.g. the license when approving. */
interface ActionProps {
  source: SourceDetails
  /** Last part of the path: POST /api/sources/{id}/{action}. */
  action: string
  /** Heading of the form and text of its button. */
  title: string
  /** Name of the field in the request body. */
  field: string
  label: string
  initial: string
  maxLength?: number
  /** Subject of the failure messages, e.g. "The approval". */
  subject: string
  /** Statuses whose answers carry a readable message in `detail`. */
  withDetail: number[]
  success: string
  onDone: (message: string) => void
  /** Ask for a confirmation when another source uses the same location (approving). */
  confirmsDuplicates?: boolean
}

function SourceAction(props: ActionProps) {
  const {
    source,
    action,
    title,
    field,
    label,
    initial,
    maxLength,
    subject,
    withDetail,
    success,
    onDone,
    confirmsDuplicates = false,
  } = props
  const { t } = useText()
  const headingId = useId()
  const [value, setValue] = useState(initial)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [duplicates, setDuplicates] = useState<string[] | null>(null)
  const [confirmed, setConfirmed] = useState(false)

  async function send() {
    setBusy(true)
    setError(null)
    const body = confirmed ? { [field]: value.trim(), confirm_duplicate: true } : { [field]: value.trim() }
    const failure = await sendAction(source, action, subject, withDetail, t, body)
    setBusy(false)
    if (failure === null) {
      onDone(success)
    } else if (confirmsDuplicates && failure.duplicates !== null) {
      setDuplicates(failure.duplicates)
    } else {
      setError(failure.text)
    }
  }

  return (
    <form
      className="wide"
      aria-labelledby={headingId}
      onSubmit={(event) => {
        event.preventDefault()
        void send()
      }}
    >
      <h3 id={headingId}>{title}</h3>
      <label>
        {label}
        <input
          name={field}
          required
          maxLength={maxLength}
          value={value}
          onChange={(event) => setValue(event.target.value)}
        />
      </label>
      {duplicates && (
        <div role="alert">
          <p>{t('duplicates.found')}</p>
          <ul>
            {duplicates.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </div>
      )}
      {duplicates && (
        <label>
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
          />
          {t('duplicates.confirm')}
        </label>
      )}
      <button type="submit" disabled={busy || !value.trim() || (duplicates !== null && !confirmed)}>
        {title}
      </button>
      {error && <p role="alert">{error}</p>}
    </form>
  )
}

/** An admin action on a source without input, shown as a button. */
interface ButtonProps {
  source: SourceDetails
  action: string
  title: string
  subject: string
  success: string
  onDone: (message: string) => void
}

function SourceButton({ source, action, title, subject, success, onDone }: ButtonProps) {
  const { t } = useText()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    setBusy(true)
    setError(null)
    const failure = await sendAction(source, action, subject, [404, 409, 503], t)
    setBusy(false)
    if (failure === null) {
      onDone(success)
    } else {
      setError(failure.text)
    }
  }

  return (
    <>
      <button type="button" disabled={busy} onClick={() => void send()}>
        {title}
      </button>
      {error && <p role="alert">{error}</p>}
    </>
  )
}

/** Reloading and disabling, offered only in the status values that allow them. */
function Maintenance({ source, onDone }: { source: SourceDetails; onDone: (message: string) => void }) {
  const { t } = useText()
  const reload = RELOADABLE.includes(source.status)
  const disable = DISABLEABLE.includes(source.status)
  if (!reload && !disable) {
    return null
  }
  return (
    <>
      <h3>{t('source.maintenance')}</h3>
      {reload && (
        <SourceButton
          source={source}
          action="reload"
          title={t('source.reload')}
          subject={t('source.reloading')}
          success={t('source.reloaded')}
          onDone={onDone}
        />
      )}
      {disable && (
        <SourceButton
          source={source}
          action="disable"
          title={t('source.disable')}
          subject={t('source.disabling')}
          success={t('source.disabled')}
          onDone={onDone}
        />
      )}
      {disable && <p>{t('source.deleteHint')}</p>}
    </>
  )
}

/** Deleting a source for good, with a question before the request is sent. */
function DeleteSource({ source, onDeleted }: { source: SourceDetails; onDeleted: () => void }) {
  const { t } = useText()
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`/api/sources/${encodeURIComponent(source.id)}`, { method: 'DELETE' })
      if (response.ok) {
        onDeleted()
        return
      }
      const subject = t('source.deleting')
      setError(await failureText(response, subject, [404, 409, 500, 503], t('source.forbidden'), t))
    } catch {
      setError(unreachableText(t('source.deleting'), t))
    }
    setBusy(false)
  }

  return (
    <section>
      <h3>{t('source.delete')}</h3>
      {asking ? (
        <>
          <p>{t('source.deleteAsk', { id: source.id })}</p>
          <button type="button" disabled={busy} onClick={() => void send()}>
            {t('source.deleteConfirm')}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setAsking(false)
              setError(null)
            }}
          >
            {t('source.deleteCancel')}
          </button>
        </>
      ) : (
        <button type="button" onClick={() => setAsking(true)}>
          {t('source.delete')}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}

function SourceDetailPage() {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const { t } = useText()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // Counts the changes by admins; each one loads the source again.
  const [version, setVersion] = useState(0)
  const [message, setMessage] = useState<string | null>(null)
  // The ID of the source that was deleted here; its details are not loaded again.
  const [deletedId, setDeletedId] = useState<string | null>(null)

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

  /** After a change by an admin: show the message and load the source again. */
  const changed = (text: string) => {
    setMessage(text)
    setVersion((count) => count + 1)
  }

  // A result loaded for another login status or source is outdated: show "loading".
  // After a change, the old result stays visible until the new one arrives.
  const state: DetailState =
    loaded !== null && loaded.user === user && loaded.id === id ? loaded.result : { kind: 'loading' }

  if (deletedId === id) {
    return (
      <section>
        <h2>{t('source.title', { id })}</h2>
        <p role="status">{t('source.deleted', { id })}</p>
        <p>
          <Link to="/sources">{t('source.toList')}</Link>
        </p>
      </section>
    )
  }

  return (
    <section>
      <h2>{t('source.title', { id })}</h2>
      {state.kind === 'loading' && <p>{t('common.loading')}</p>}
      {state.kind === 'missing' && <p>{t('source.notFound')}</p>}
      {state.kind === 'error' && <p role="alert">{t('source.error')}</p>}
      {state.kind === 'loaded' && (
        <>
          <SourceFields source={state.source} />
          {isAdmin && APPROVABLE.includes(state.source.status) && (
            <SourceAction
              source={state.source}
              action="approve"
              title={t('source.approve')}
              field="license"
              label={t('source.license')}
              initial={state.source.license ?? ''}
              // Same length as LICENSE_MAX_LENGTH in the API.
              maxLength={200}
              subject={t('source.approval')}
              withDetail={[404, 409, 422, 503]}
              success={t('source.approved')}
              onDone={changed}
              confirmsDuplicates
            />
          )}
          {isAdmin && state.source.status === 'proposed' && (
            <SourceAction
              source={state.source}
              action="reject"
              title={t('source.reject')}
              field="reason"
              label={t('source.reason')}
              initial=""
              subject={t('source.rejection')}
              withDetail={[404, 409, 422]}
              success={t('source.rejected')}
              onDone={changed}
            />
          )}
          {isAdmin && <Maintenance source={state.source} onDone={changed} />}
          {isAdmin && DELETABLE.includes(state.source.status) && (
            <DeleteSource source={state.source} onDeleted={() => setDeletedId(id)} />
          )}
        </>
      )}
      {message && <p role="status">{message}</p>}
    </section>
  )
}

export default SourceDetailPage
