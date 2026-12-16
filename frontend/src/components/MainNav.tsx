import { NavLink } from 'react-router'
import { useAuth } from '../auth-context'

function MainNav() {
  const { user } = useAuth()
  return (
    <nav>
      <NavLink to="/" end>Search</NavLink>
      <NavLink to="/sources" end>Sources</NavLink>
      {user && <NavLink to="/sources/new">Add source</NavLink>}
      {user?.role === 'admin' && <NavLink to="/seed-sources">Seed sources</NavLink>}
      {user?.role === 'admin' && <NavLink to="/overlaps">Overlaps</NavLink>}
      {user?.role === 'admin' && <NavLink to="/settings">Settings</NavLink>}
    </nav>
  )
}

export default MainNav