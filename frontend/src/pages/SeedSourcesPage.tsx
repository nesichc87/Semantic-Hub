import { useEffect, useState, type ReactNode } from 'react'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { duplicatesIn, unreachableText } from '../failures'
import { useText } from '../language-context'

/** The fields of a seed source (SeedInfo in the API) the page shows. */
interface SeedSource {
  id: string
  description: string
  license: string
  in_catalog: boolean
}

type ListResult = { kind: 'error' } | { kind: 'loaded'; seeds: SeedSource[] }

type ListState = { kind: 'loading' } | ListResult

/** A result together with the login status it was loaded for. */
interface Loaded {
  user: AuthState
  result: ListResult
}

/** Feedback after an activation; alerts are read out by screen readers. */
interface Message {
  alert: boolean
  text: string
}

function SeedRow({
  seed,
  onActivate,
}: {
  seed: SeedSource
  /** Returns the other sources with the same location if the activation needs a confirmation. */
  onActivate: (id: string, confirmDuplicate: boolean) => Promise<string[] | null>
}) {
  const { t } = useText()
  const [accepted, setAccepted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [duplicates, setDuplicates] = useState<string[] | null>(null)
  const [confirmed, setConfirmed] = useState(false)

  async function activate() {
    setBusy(true)
    setDuplicates(await onActivate(seed.id, confirmed))
    setBusy(false)
  }

  return (
    <tr>
      <td className="code">{seed.id}</td>
      <td>{seed.description}</td>
      <td>{seed.license}</td>
      <td>
        {seed.in_catalog ? (
          t('seeds.inCatalog')
        ) : (
          <>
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
            <label>
              <input
                type="checkbox"
                checked={accepted}
                onChange={(event) => setAccepted(event.target.checked)}
              />
              {t('seeds.accept')}
            </label>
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
            <button
              type="button"
              disabled={!accepted || busy || (duplicates !== null && !confirmed)}
              onClick={activate}
            >
              {t('seeds.activate')}
            </button>
          </>
        )}
      </td>
    </tr>
  )
}

function SeedSourcesPage() {
  const { user } = useAuth()
  const { t } = useText()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [message, setMessage] = useState<Message | null>(null)

  useEffect(() => {
    // Only admins may read the seed list; the API answers 401/403 otherwise.
    if (!isAdmin) {
      return
    }
    let active = true
    const done = (result: ListResult) => {
      if (active) {
        setLoaded({ user, result })
      }
    }
    apiFetch('/api/seed-sources')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return (await response.json()) as SeedSource[]
      })
      .then(
        (seeds) => done({ kind: 'loaded', seeds }),
        () => done({ kind: 'error' }),
      )
    return () => {
      active = false
    }
  }, [isAdmin, user])

  // A result loaded for another login status is outdated: show "loading".
  const state: ListState =
    loaded !== null && loaded.user === user ? loaded.result : { kind: 'loading' }

  function markInCatalog(id: string) {
    setLoaded((current) =>
      current !== null && current.result.kind === 'loaded'
        ? {
            ...current,
            result: {
              kind: 'loaded',
              seeds: current.result.seeds.map((seed) =>
                seed.id === id ? { ...seed, in_catalog: true } : seed,
              ),
            },
          }
        : current,
    )
  }

  async function activate(id: string, confirmDuplicate: boolean): Promise<string[] | null> {
    setMessage(null)
    const action = t('seeds.action', { id })
    const body = confirmDuplicate
      ? { license_confirmed: true, confirm_duplicate: true }
      : { license_confirmed: true }
    try {
      const response = await apiFetch(`/api/seed-sources/${encodeURIComponent(id)}/activate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const duplicates = await duplicatesIn(response)
      if (duplicates !== null) {
        // The row shows the other sources and asks for a confirmation.
        return duplicates
      }
      if (response.ok) {
        markInCatalog(id)
        setMessage({ alert: false, text: t('seeds.activated', { id }) })
      } else if (response.status === 409) {
        markInCatalog(id)
        setMessage({ alert: true, text: t('seeds.alreadyInCatalog', { id }) })
      } else {
        setMessage({ alert: true, text: t('failure.status', { action, status: response.status }) })
      }
    } catch {
      setMessage({ alert: true, text: unreachableText(action, t) })
    }
    return null
  }

  let content: ReactNode = null
  if (user !== undefined && !isAdmin) {
    content = <p>{t('seeds.onlyAdmins')}</p>
  } else if (isAdmin && state.kind === 'loading') {
    content = <p>{t('common.loading')}</p>
  } else if (isAdmin && state.kind === 'error') {
    content = <p role="alert">{t('seeds.error')}</p>
  } else if (isAdmin && state.kind === 'loaded' && state.seeds.length === 0) {
    content = <p>{t('seeds.empty')}</p>
  } else if (isAdmin && state.kind === 'loaded') {
    content = (
      <table>
        <thead>
          <tr>
            <th>{t('seeds.headerId')}</th>
            <th>{t('seeds.headerDescription')}</th>
            <th>{t('seeds.headerLicense')}</th>
            <th>{t('seeds.headerStatus')}</th>
          </tr>
        </thead>
        <tbody>
          {state.seeds.map((seed) => (
            <SeedRow key={seed.id} seed={seed} onActivate={activate} />
          ))}
        </tbody>
      </table>
    )
  }

  return (
    <section>
      <h2>{t('seeds.title')}</h2>
      {message && <p role={message.alert ? 'alert' : 'status'}>{message.text}</p>}
      {content}
    </section>
  )
}

export default SeedSourcesPage
