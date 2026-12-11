import { Navigate, NavLink, Route, Routes } from 'react-router'
import AuthProvider from './AuthProvider'
import UserStatus from './components/UserStatus'
import LoginPage from './pages/LoginPage'
import SourcesPage from './pages/SourcesPage'

function App() {
  return (
    <AuthProvider>
      <header>
        <h1>Semantic Hub</h1>
        <nav>
          <NavLink to="/sources">Sources</NavLink>
        </nav>
        <UserStatus />
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/sources" replace />} />
          <Route path="/sources" element={<SourcesPage />} />
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </main>
    </AuthProvider>
  )
}

export default App
