import { Link } from 'react-router'
import { useAuth } from '../auth-context'

function UserStatus() {
  const user = useAuth()
  if (user === undefined) {
    return null
  }
  if (user === null) {
    return <Link to="/login">Log in</Link>
  }
  return (
    <div>
      <span>{user.username}</span>
      <button type="button">Log out</button>
    </div>
  )
}

export default UserStatus