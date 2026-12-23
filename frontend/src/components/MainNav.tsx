import { NavLink } from 'react-router'
import { useAuth } from '../auth-context'
import { useText } from '../language-context'

function MainNav() {
  const { user } = useAuth()
  const { t } = useText()
  return (
    <nav>
      <NavLink to="/" end>{t('nav.search')}</NavLink>
      <NavLink to="/sources" end>{t('nav.sources')}</NavLink>
      {user && <NavLink to="/sources/new">{t('nav.addSource')}</NavLink>}
      {user && <NavLink to="/sources/context">{t('nav.fromContext')}</NavLink>}
      {user?.role === 'admin' && <NavLink to="/seed-sources">{t('nav.seedSources')}</NavLink>}
      {user?.role === 'admin' && <NavLink to="/overlaps">{t('nav.overlaps')}</NavLink>}
      {user?.role === 'admin' && <NavLink to="/settings">{t('nav.settings')}</NavLink>}
    </nav>
  )
}

export default MainNav
