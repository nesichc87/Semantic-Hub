import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { apiFetch } from '../api'
import { useAuth, type CurrentUser } from '../auth-context'

function errorMessage(status: number): string {
  if (status === 401) {
    return 'Invalid username or password.'
  }
  if (status === 429) {
    return 'Too many failed login attempts. Please try again later.'
  }
  return `Login failed (status ${status}).`
}

function LoginPage() {
  const { setUser } = useAuth()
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
      setError(errorMessage(response.status))
    } catch {
      setError('The server could not be reached.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <h2>Log in</h2>
      <form onSubmit={submit}>
        <label>
          Username
          <input
            name="username"
            autoComplete="username"
            required
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </label>
        <label>
          Password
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
          Log in
        </button>
      </form>
    </section>
  )
}

export default LoginPage