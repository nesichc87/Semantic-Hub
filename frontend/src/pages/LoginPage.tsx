import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type CurrentUser } from '../auth-context'
import { useText } from '../language-context'
import type { Translate } from '../texts'

function errorMessage(status: number, t: Translate): string {
  if (status === 401) {
    return t('login.invalid')
  }
  if (status === 429) {
    return t('login.tooMany')
  }
  return t('login.failed', { status })
}

function LoginPage() {
  const { setUser } = useAuth()
  const { t } = useText()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      })
      if (response.ok) {
        setUser((await response.json()) as CurrentUser)
        navigate('/sources')
        return
      }
      setError(errorMessage(response.status, t))
    } catch {
      setError(t('login.unreachable'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <h2>{t('login.title')}</h2>
      <form onSubmit={submit}>
        <label>
          {t('login.username')}
          <input
            name="username"
            autoComplete="username"
            required
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </label>
        <label>
          {t('login.password')}
          <input
            type="password"
            name="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button type="submit" disabled={busy}>
          {t('login.submit')}
        </button>
      </form>
    </section>
  )
}

export default LoginPage