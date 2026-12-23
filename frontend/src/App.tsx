import { Link, Route, Routes } from 'react-router'
import AuthProvider from './AuthProvider'
import LanguageProvider from './LanguageProvider'
import LanguageSwitch from './components/LanguageSwitch'
import UserStatus from './components/UserStatus'
import AddSourcePage from './pages/AddSourcePage'
import ContextPage from './pages/ContextPage'
import LoginPage from './pages/LoginPage'
import OverlapsPage from './pages/OverlapsPage'
import SearchPage from './pages/SearchPage'
import SeedSourcesPage from './pages/SeedSourcesPage'
import SettingsPage from './pages/SettingsPage'
import SourceDetailPage from './pages/SourceDetailPage'
import SourcesPage from './pages/SourcesPage'
import MainNav from './components/MainNav'

function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <header>
          <h1>
            <Link to="/">Semantic Hub</Link>
          </h1>
          <MainNav />
          <UserStatus />
          <LanguageSwitch />
        </header>
        <main>
          <Routes>
            <Route path="/" element={<SearchPage />} />
            <Route path="/sources" element={<SourcesPage />} />
            <Route path="/sources/new" element={<AddSourcePage />} />
            <Route path="/sources/context" element={<ContextPage />} />
            <Route path="/sources/:id" element={<SourceDetailPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/seed-sources" element={<SeedSourcesPage />} />
            <Route path="/overlaps" element={<OverlapsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </main>
      </AuthProvider>
    </LanguageProvider>
  )
}

export default App
