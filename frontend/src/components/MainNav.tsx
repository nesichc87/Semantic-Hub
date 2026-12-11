import { NavLink } from 'react-router'
import { useAuth } from '../auth-context'

function MainNav() {
  const { user } = useAuth()
  return (
    <nav>
      <NavLink to="/sources">Sources</NavLink>
      {user?.role === 'admin' && <NavLink to="/seed-sources">Seed sources</NavLink>}
    </nav>
  )
}

export default MainNav