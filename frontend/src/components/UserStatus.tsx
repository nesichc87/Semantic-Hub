import { Link } from 'react-router'
import { apiFetch } from '../api'
import { useAuth } from '../auth-context'

function UserStatus() {
  const { user, setUser } = useAuth()

  async function logout() {
    const response = await apiFetch('/api/auth/logout', { method: 'POST' })
    // 401: the session had already expired, so nobody is logged in either way.
    if (response.ok || response.status === 401) {
      setUser(null)
    }
  }

  if (user === undefined) {
    return null
  }
  if (user === null) {
    return <Link to="/login">Log in</Link>
  }
  return (
    <div>
      <span>{user.username}</span>
      <button type="button" onClick={logout}>
        Log out
      </button>
    </div>
  )
}

export default UserStatus