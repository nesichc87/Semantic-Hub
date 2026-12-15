import { useEffect, useState, type ReactNode } from 'react'
import { apiFetch } from '../api'
import { useAuth, type AuthState } from '../auth-context'
import { failureText, unreachableText } from '../failures'

/** The settings (GET and PATCH /api/settings). */
interface Settings {
  user_proposals_enabled: boolean
}

type SettingsResult = { kind: 'error' } | { kind: 'loaded'; settings: Settings }

type SettingsState = { kind: 'loading' } | SettingsResult

/** A result together with the login status it was loaded for. */
interface Loaded {
  user: AuthState
  result: SettingsResult
}

/** Feedback after saving; alerts are read out by screen readers. */
interface Message {
  alert: boolean
  text: string
}

/** Text when changing the settings is not allowed (403). */
const FORBIDDEN = 'Only admins can change the settings.'

/** The form; "Save" sends only when something differs from the stored settings. */
function SettingsForm({ settings }: { settings: Settings }) {
  const [stored, setStored] = useState(settings)
  const [proposals, setProposals] = useState(settings.user_proposals_enabled)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<Message | null>(null)
  const changed = proposals !== stored.user_proposals_enabled

  async function save() {
    setBusy(true)
    setMessage(null)
    try {
      const response = await apiFetch('/api/settings', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_proposals_enabled: proposals }),
      })
      if (response.ok) {
        const saved = (await response.json()) as Settings
        setStored(saved)
        setProposals(saved.user_proposals_enabled)
        setMessage({ alert: false, text: 'The settings were saved.' })
      } else {
        setMessage({ alert: true, text: await failureText(response, 'Saving the settings', [422], FORBIDDEN) })
      }
    } catch {
      setMessage({ alert: true, text: unreachableText('Saving the settings') })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
    >
      <label>
        <input
          type="checkbox"
          name="user_proposals_enabled"
          checked={proposals}
          onChange={(event) => setProposals(event.target.checked)}
        />
        Users may propose sources
      </label>
      <button type="submit" disabled={busy || !changed}>
        Save
      </button>
      {message && <p role={message.alert ? 'alert' : 'status'}>{message.text}</p>}
    </form>
  )
}

/** The settings of the hub (admins only). */
function SettingsPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [loaded, setLoaded] = useState<Loaded | null>(null)

  useEffect(() => {
    // Only admins may change the settings, so only they load them here.
    if (!isAdmin) {
      return
    }
    let active = true
    const done = (result: SettingsResult) => {
      if (active) {
        setLoaded({ user, result })
      }
    }
    apiFetch('/api/settings')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return (await response.json()) as Settings
      })
      .then(
        (settings) => done({ kind: 'loaded', settings }),
        () => done({ kind: 'error' }),
      )
    return () => {
      active = false
    }
  }, [isAdmin, user])

  // A result loaded for another login status is outdated: show "loading".
  const state: SettingsState =
    loaded !== null && loaded.user === user ? loaded.result : { kind: 'loading' }

  let content: ReactNode = null
  if (user !== undefined && !isAdmin) {
    content = <p>{FORBIDDEN}</p>
  } else if (isAdmin && state.kind === 'loading') {
    content = <p>Loading…</p>
  } else if (isAdmin && state.kind === 'error') {
    content = <p role="alert">The settings could not be loaded.</p>
  } else if (isAdmin && state.kind === 'loaded') {
    content = <SettingsForm settings={state.settings} />
  }

  return (
    <section>
      <h2>Settings</h2>
      {content}
    </section>
  )
}

export default SettingsPage
